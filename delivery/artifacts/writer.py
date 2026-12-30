"""Render every artifact, check it, then write it.

The order matters. Everything is rendered in memory and checked first. Only
when every check passes are the files written. A failed check writes the
validation report alone and raises, so a use case folder never holds SQL that
did not pass.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from delivery.artifacts import assertions as dq
from delivery.artifacts import ddl, lineage, spec, validate
from delivery.artifacts.dialect import Target
from delivery.artifacts.run_record import build_run_record, render_run_record
from delivery.contracts import RiskProfile
from delivery.pipeline.state import PipelineState

# manifest key -> path inside the use case folder
ARTIFACTS = {
    "ddl_script": "sql/ddl_complete.sql",
    "dq_assertions": "tests/dq_assertions.sql",
    "dq_assertion_index": "tests/dq_assertions.json",
    "executive_summary": "delivery_summary.md",
    "sdlc_artifacts": "sdlc_artifacts.md",
    "lineage_graph": "graph.json",
    "run_record": "run_record.json",
    "validation_report": "validation_report.json",
}


class ArtifactError(Exception):
    """One or more artifacts failed validation. Nothing but the report was written."""

    def __init__(self, failed: list[validate.Check]):
        self.failed = failed
        details = "; ".join(f"{check.name}: {check.detail}" for check in failed)
        super().__init__(f"artifact validation failed: {details}")


def _write(root: Path, relative: str, content: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")  # same bytes on every OS
    return path


def _report(use_case_id: str, target: Target, checks: list[validate.Check]) -> str:
    document = {
        "use_case_id": use_case_id,
        "dialect": target.dialect.value,
        "passed": all(check.passed for check in checks),
        "checks": [check.to_dict() for check in checks],
    }
    return json.dumps(document, indent=2) + "\n"


def write_artifacts(
    state: PipelineState,
    *,
    platform: str,
    output_dir: str,
    clock: Callable[[], datetime] = datetime.now,
    catalog: str = "delivery_dev",
    risk_profile: RiskProfile | None = None,
) -> dict[str, Any]:
    """Write the artifact set for a finished run and return its manifest.

    Raises ``ArtifactError`` when any check fails.
    """
    use_case_id = state.use_case_id
    outputs = state.agent_outputs
    architect = outputs["data_architect"]
    modeling = outputs["data_modeling"]
    engineering = outputs["senior_data_engineering"]
    target = Target.for_platform(platform, catalog)

    statements = ddl.render_statements(target, architect, modeling, engineering)
    assertions = dq.build_assertions(target, outputs["quality_engineering"], architect, modeling)
    graph = lineage.build_graph(use_case_id, engineering)
    graph_json = lineage.to_graph_json(graph)
    summary = spec.render_delivery_summary(use_case_id, target, outputs, graph, assertions)
    run_record = render_run_record(
        build_run_record(
            run_id=state.workflow_id,
            use_case_id=use_case_id,
            use_case_data=state.use_case_data,
            platform=platform,
            started_at=state.started_at,
            completed_at=clock().isoformat(),
            risk_profile=risk_profile,
        )
    )

    checks = [
        validate.check_ddl_parses(statements, target),
        validate.check_ddl_dialect(statements, target),
        validate.check_masking(statements, engineering, target),
        validate.check_assertions_parse(assertions, target),
        validate.check_lineage(graph, graph_json, spec.mermaid_block(summary)),
        validate.check_disclaimer(summary),
        validate.check_run_record(run_record),
    ]
    report = _report(use_case_id, target, checks)
    root = Path(output_dir) / use_case_id

    failed = [check for check in checks if not check.passed]
    if failed:
        _write(root, ARTIFACTS["validation_report"], report)
        raise ArtifactError(failed)

    rendered = {
        "ddl_script": ddl.render_script(
            target, use_case_id, architect["use_case_name"], statements
        ),
        "dq_assertions": dq.render_script(target, use_case_id, assertions),
        "dq_assertion_index": json.dumps([a.to_dict() for a in assertions], indent=2) + "\n",
        "executive_summary": summary,
        "sdlc_artifacts": spec.render_sdlc_artifacts(use_case_id, outputs["bsa"]),
        "lineage_graph": graph_json,
        "run_record": run_record,
        "validation_report": report,
    }

    manifest: dict[str, Any] = {"files": []}
    for key, relative in ARTIFACTS.items():
        path = _write(root, relative, rendered[key])
        manifest[key] = path.as_posix()
        manifest["files"].append(
            {"filename": path.name, "path": str(path), "type": path.suffix}
        )
    return manifest
