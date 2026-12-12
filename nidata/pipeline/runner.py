"""The single delivery pipeline loop.

Every entrypoint calls this: the Streamlit viewer, the CLI and the demo runner.
``iter_pipeline`` yields progress events for callers that render them, and
``run_pipeline`` drains it for callers that only want the result.

The loop is deterministic. It makes no model call. The clock and the identifier
source are injected, so two runs with the same inputs return the same result.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from pydantic import ValidationError

from nidata.artifacts.formatter import ArtifactFormatter
from nidata.contracts import AGENT_CONTRACTS, DeliveryState
from nidata.pipeline.agents import DELIVERY_AGENTS
from nidata.pipeline.checks import soft_check
from nidata.pipeline.events import (
    AgentFailed,
    AgentFinished,
    AgentStarted,
    ArtifactsWritten,
    Event,
    PipelineFinished,
    PipelineStarted,
)
from nidata.pipeline.feedback import FeedbackLoop, MissCategory, MissSeverity
from nidata.pipeline.state import PipelineState
from nidata.pipeline.summary import safe_summary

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


def iter_pipeline(
    use_case_id: str,
    use_case_data: dict[str, Any],
    *,
    platform: str = "databricks",
    output_dir: str = "output",
    config: dict[str, Any] | None = None,
    bi_metadata: dict[str, Any] | None = None,
    clock: Clock = datetime.now,
    new_id: IdSource = _new_id,
    feedback: FeedbackLoop | None = None,
) -> Iterator[Event]:
    """Run the seven agents in order, yielding an event at each step.

    The last event is always ``PipelineFinished`` and carries the result.
    """
    config = config or {}
    feedback = feedback or FeedbackLoop(config, platform=platform, clock=clock, new_id=new_id)
    formatter = ArtifactFormatter(output_base_dir=output_dir, platform=platform, clock=clock)

    feedback.load_from_file(use_case_id)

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
        manifest = _write_artifacts(formatter, state)
        if not state.errors:
            state.state = DeliveryState.COMPLETED
            yield ArtifactsWritten(manifest)
        else:
            state.state = DeliveryState.FAILED

    state.completed_at = clock().isoformat()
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


def _write_artifacts(formatter: ArtifactFormatter, state: PipelineState) -> dict[str, Any]:
    """Format every artifact from the validated agent outputs."""
    use_case_id = state.use_case_id
    outputs = state.agent_outputs
    manifest: dict[str, Any] = {"files": []}

    try:
        formatter.format_ddl(
            use_case_id=use_case_id,
            architecture_output=outputs["data_architect"],
            modeling_output=outputs["data_modeling"],
            engineering_output=outputs["senior_data_engineering"],
        )
        manifest["ddl_script"] = f"output/{use_case_id}/sql/ddl_complete.sql"

        formatter.format_test_suite(
            use_case_id=use_case_id,
            quality_output=outputs["quality_engineering"],
            engineering_output=outputs["senior_data_engineering"],
        )
        manifest["test_suite"] = f"output/{use_case_id}/tests/test_suite.py"

        formatter.format_executive_summary(use_case_id=use_case_id, agent_outputs=outputs)
        manifest["executive_summary"] = f"output/{use_case_id}/delivery_summary.md"

        formatter.format_sdlc_artifacts(use_case_id=use_case_id, bsa_output=outputs["bsa"])
        manifest["sdlc_artifacts"] = f"output/{use_case_id}/sdlc_artifacts.md"

        formatter.format_lineage_metadata(
            use_case_id=use_case_id,
            engineering_output=outputs["senior_data_engineering"],
        )
        manifest["lineage_metadata"] = f"output/{use_case_id}/metadata/lineage_metadata.json"

        manifest["files"] = formatter.generated_files
    except Exception as error:  # reported on the result, like an agent failure
        logger.error("Artifact generation failed: %s", error)
        state.errors.append(f"Artifact generation: {error}")

    return manifest
