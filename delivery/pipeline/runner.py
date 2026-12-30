"""The single delivery pipeline loop.

Every entrypoint calls this: the Streamlit viewer, the CLI and the demo runner.
``iter_pipeline`` yields progress events for callers that render them, and
``run_pipeline`` drains it for callers that only want the result.

The loop is deterministic. It makes no model call. The clock and the identifier
source are injected, so two runs with the same inputs return the same result.
"""

from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from delivery.artifacts.lineage import build_graph
from delivery.artifacts.writer import ArtifactError, write_artifacts
from delivery.contracts import AGENT_CONTRACTS, DeliveryState
from delivery.governance.classification import use_profile
from delivery.persistence.port import Repository, RunSnapshot
from delivery.pipeline.agents import DELIVERY_AGENTS
from delivery.pipeline.checks import soft_check
from delivery.pipeline.events import (
    AgentFailed,
    AgentFinished,
    AgentStarted,
    ArtifactsWritten,
    Event,
    PipelineFinished,
    PipelineStarted,
)
from delivery.pipeline.feedback import FeedbackLoop, MissCategory, MissSeverity
from delivery.pipeline.state import PipelineState
from delivery.pipeline.summary import safe_summary

logger = logging.getLogger(__name__)

Clock = Callable[[], datetime]
IdSource = Callable[[], str]


def _new_id() -> str:
    return str(uuid.uuid4())


class ContractViolation(Exception):
    """An agent returned output that does not satisfy its contract."""


def _contract_error(agent_name: str, error: ValidationError) -> str:
    """One line naming the agent and every failing field."""
    problems = "; ".join(
        f"{'.'.join(str(part) for part in issue['loc']) or '(root)'}: {issue['msg']}"
        for issue in error.errors()
    )
    return f"{agent_name} output failed its contract at {problems}"


@dataclass
class PipelineResult:
    state: PipelineState
    artifacts: dict[str, Any]
    feedback_summary: dict[str, Any]

    @property
    def status(self) -> str:
        return self.state.state.value

    @property
    def completed(self) -> bool:
        return self.state.state is DeliveryState.COMPLETED

    def to_dict(self) -> dict[str, Any]:
        """The result as plain data, with large outputs summarized."""
        state = self.state
        return {
            "workflow_id": state.workflow_id,
            "use_case_id": state.use_case_id,
            "status": self.status,
            "started_at": state.started_at,
            "completed_at": state.completed_at,
            "agent_outputs": {k: safe_summary(v) for k, v in state.agent_outputs.items()},
            "artifacts": self.artifacts,
            "errors": state.errors,
            "warnings": state.warnings,
            "feedback_summary": self.feedback_summary,
        }


def _resolve_profile(config: dict[str, Any], use_case_data: dict[str, Any]) -> Any:
    """The profile of this run: the configured appetite and the intake's tree answers.

    A use case the intake contract rejects still runs (the pipeline reads its
    rows loosely), under the appetite alone.
    """
    # Imported here, not at the top: the profile module reads the policy, whose
    # check primitives read the intake row helpers in this package, and this
    # package's __init__ imports the runner. A top-level import would cycle.
    from pydantic import ValidationError

    from delivery.contracts import UseCaseIntake
    from delivery.governance.profile import configured_appetite, profile_for, shipped_profile

    try:
        intake = UseCaseIntake.model_validate(use_case_data)
    except ValidationError:
        return shipped_profile(configured_appetite(config))
    return profile_for(intake, config=config)


def iter_pipeline(
    use_case_id: str,
    use_case_data: dict[str, Any],
    *,
    platform: str = "postgres",
    output_dir: str = "output",
    config: dict[str, Any] | None = None,
    bi_metadata: dict[str, Any] | None = None,
    clock: Clock = datetime.now,
    new_id: IdSource = _new_id,
    feedback: FeedbackLoop | None = None,
    repository: Repository | None = None,
) -> Iterator[Event]:
    """Run the seven agents in order, yielding an event at each step.

    The last event is always ``PipelineFinished`` and carries the result.

    With a ``repository``, feedback is stored there instead of in files, and
    the run is recorded when it ends, whether it completed or failed.
    """
    config = config or {}
    feedback = feedback or FeedbackLoop(
        config, platform=platform, clock=clock, new_id=new_id, store=repository
    )

    feedback.load(use_case_id)
    # The profile every column decision and artifact in this run is held to.
    profile = _resolve_profile(config, use_case_data)

    state = PipelineState(
        workflow_id=new_id(),
        use_case_id=use_case_id,
        state=DeliveryState.INITIALIZED,
        use_case_data=use_case_data,
        bi_metadata=bi_metadata or {},
        started_at=clock().isoformat(),
    )
    logger.info("Delivery pipeline %s for use case %s", state.workflow_id, use_case_id)
    yield PipelineStarted(state.workflow_id, use_case_id, len(DELIVERY_AGENTS))

    for index, spec in enumerate(DELIVERY_AGENTS, 1):
        yield AgentStarted(spec.name, spec.display, index)
        try:
            with use_profile(profile):
                raw = spec.factory().execute(state, config)
            try:
                validated = AGENT_CONTRACTS[spec.name].model_validate(raw)
            except ValidationError as error:
                raise ContractViolation(_contract_error(spec.name, error)) from error
        except Exception as error:  # an agent failure ends the run, it does not crash the caller
            message = str(error)
            logger.error("%s failed: %s", spec.display, message)
            state.errors.append(f"{spec.display}: {message}")
            state.state = DeliveryState.FAILED
            feedback.record_miss(
                workflow_id=state.workflow_id,
                use_case_id=use_case_id,
                agent_name=spec.name,
                category=MissCategory.VALIDATION_FAILURE.value,
                severity=MissSeverity.CRITICAL.value,
                description=f"Agent execution failed: {message}",
                expected_outcome="Successful execution",
                actual_outcome=f"Exception: {message}",
            )
            yield AgentFailed(spec.name, spec.display, index, message)
            break

        output = validated.model_dump(by_alias=True)
        state.agent_outputs[spec.name] = output
        state.state = spec.state_on_complete

        warnings = []
        for issue in soft_check(spec.name, output):
            feedback.record_validation_failure(
                workflow_id=state.workflow_id,
                use_case_id=use_case_id,
                agent_name=spec.name,
                validation_rule=issue["rule"],
                expected=issue["expected"],
                actual=issue["actual"],
            )
            warnings.append(f"[{spec.name}] {issue['rule']}: {issue['actual']}")
        state.warnings.extend(warnings)
        yield AgentFinished(spec.name, spec.display, index, tuple(warnings))

    manifest: dict[str, Any] = {}
    if state.state is not DeliveryState.FAILED:
        catalog = (config.get("database") or {}).get("catalog") or "delivery_dev"
        try:
            with use_profile(profile):
                manifest = write_artifacts(
                    state,
                    platform=platform,
                    output_dir=output_dir,
                    clock=clock,
                    catalog=catalog,
                    risk_profile=profile,
                )
        except ArtifactError as error:
            logger.error("%s", error)
            state.errors.append(str(error))
            state.state = DeliveryState.FAILED
            for check in error.failed:
                feedback.record_validation_failure(
                    workflow_id=state.workflow_id,
                    use_case_id=use_case_id,
                    agent_name="artifacts",
                    validation_rule=check.name,
                    expected="check passes",
                    actual=check.detail[:200],
                )
        else:
            state.state = DeliveryState.COMPLETED
            yield ArtifactsWritten(manifest)

    state.completed_at = clock().isoformat()
    if repository is not None:
        repository.save_run(snapshot_run(state, platform, manifest))
    yield PipelineFinished(
        PipelineResult(
            state=state,
            artifacts=manifest,
            feedback_summary=feedback.get_miss_summary(use_case_id),
        )
    )


def run_pipeline(use_case_id: str, use_case_data: dict[str, Any], **options: Any) -> PipelineResult:
    """Run the pipeline to the end and return its result."""
    result: PipelineResult | None = None
    for event in iter_pipeline(use_case_id, use_case_data, **options):
        if isinstance(event, PipelineFinished):
            result = event.result
    assert result is not None, "iter_pipeline always ends with PipelineFinished"
    return result


def snapshot_run(state: PipelineState, platform: str, manifest: dict[str, Any]) -> RunSnapshot:
    """What a repository keeps about a run, as plain values."""
    run_record = None
    record_path = manifest.get("run_record")
    if record_path:
        run_record = json.loads(Path(record_path).read_text(encoding="utf-8"))

    flags: list[dict[str, Any]] = []
    nodes: tuple[str, ...] = ()
    edges: tuple[tuple[str, str], ...] = ()
    engineering = state.agent_outputs.get("senior_data_engineering")
    if engineering:
        flags = [
            {key: str(value) for key, value in flag.items()}
            for flag in engineering["sensitive_columns"]
        ]
        flags.sort(key=lambda flag: (flag["table_name"], flag["column_name"]))
        graph = build_graph(state.use_case_id, engineering)
        nodes, edges = tuple(sorted(graph.nodes)), tuple(sorted(graph.edges))

    return RunSnapshot(
        run_id=state.workflow_id,
        use_case_id=state.use_case_id,
        platform=platform,
        status=state.state.value,
        started_at=state.started_at,
        completed_at=state.completed_at,
        errors=tuple(state.errors),
        run_record=run_record,
        artifacts=tuple(
            sorted(
                (file["filename"], Path(file["path"]).as_posix(), Path(file["path"]).stat().st_size)
                for file in manifest.get("files", [])
            )
        ),
        sensitive_columns=tuple(flags),
        lineage_nodes=nodes,
        lineage_edges=edges,
    )
