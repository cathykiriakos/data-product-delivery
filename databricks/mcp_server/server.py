"""An MCP server over the shared package, for a Databricks SQL warehouse.

Every tool calls the same services the web app and the CLI call. There is no
SQL here. The repository comes from the environment:

    DEPLOYMENT_MODE=databricks
    DATABRICKS_HOST, DATABRICKS_HTTP_PATH, DATABRICKS_TOKEN, DELIVERY_CATALOG

    python databricks/mcp_server/server.py

Needs the ``mcp`` and ``databricks-sql-connector`` packages (requirements-dev.txt).
"""

from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from delivery.governance.evaluate import evaluate  # noqa: E402
from delivery.persistence import Repository, open_repository  # noqa: E402
from delivery.pipeline.events import PipelineFinished  # noqa: E402
from delivery.services import quarantine as quarantine_service  # noqa: E402
from delivery.services.runs import run_stored, runs_of  # noqa: E402

mcp = FastMCP("data-product-delivery")


def repository() -> Repository:
    env = {**os.environ, "DEPLOYMENT_MODE": os.environ.get("DEPLOYMENT_MODE", "databricks")}
    found = open_repository(env=env)
    if found is None:
        raise RuntimeError(
            "No repository is configured. Set DATABRICKS_HOST, DATABRICKS_HTTP_PATH, "
            "DATABRICKS_TOKEN and DELIVERY_CATALOG."
        )
    return found


@mcp.tool()
def health_check() -> dict[str, Any]:
    """Confirm the repository answers, and report the catalog and schema version."""
    repo = repository()
    return {
        "repository": type(repo).__name__,
        "catalog": getattr(repo, "catalog", None),
        "schema": repo.manifest.schema,
        "manifest_version": repo.manifest.version,
        "use_cases": len(repo.list_use_cases()),
    }


@mcp.tool()
def list_use_cases() -> list[dict[str, Any]]:
    """Stored use cases, most recently updated first."""
    return [summary.__dict__ for summary in repository().list_use_cases()]


@mcp.tool()
def get_use_case(use_case_id: str) -> dict[str, Any]:
    """A stored intake with its governance gap report as of today."""
    repo = repository()
    intake = repo.load_use_case(use_case_id)
    report = evaluate(intake, date.today())
    return {"intake": intake.model_dump(mode="json"), "gap_report": report.model_dump(mode="json")}


@mcp.tool()
def list_quarantine(use_case_id: str | None = None) -> list[dict[str, Any]]:
    """Open and closed quarantine records, for one use case or all of them."""
    items = repository().list_quarantine(use_case_id)
    return [item.model_dump(mode="json") for item in items]


@mcp.tool()
def run_delivery_pipeline(use_case_id: str, output_dir: str = "output") -> dict[str, Any]:
    """Run the seven agents on a stored use case and record the run."""
    repo = repository()
    catalog = getattr(repo, "catalog", "")
    config = {"database": {"catalog": catalog}} if catalog else {}
    result = None
    for event in run_stored(repo, use_case_id, "databricks", output_dir, config):
        if isinstance(event, PipelineFinished):
            result = event.result
    assert result is not None
    return {
        "status": result.status,
        "run_id": result.state.workflow_id,
        "errors": list(result.state.errors),
        "artifacts": {name: str(path) for name, path in result.artifacts.items()},
    }


@mcp.tool()
def list_runs(use_case_id: str) -> list[dict[str, Any]]:
    """Recorded runs of a use case, most recent first, with their artifacts."""
    return [
        {
            "run_id": run.run_id,
            "status": run.status,
            "platform": run.platform,
            "started_at": run.started_at,
            "completed_at": run.completed_at,
            "errors": list(run.errors),
            "artifacts": [{"name": n, "path": p, "size_bytes": s} for n, p, s in run.artifacts],
        }
        for run in runs_of(repository(), use_case_id)
    ]


@mcp.tool()
def outstanding_quarantine(use_case_id: str | None = None) -> list[dict[str, Any]]:
    """The aging view: open quarantine records with how overdue each one is."""
    rows = quarantine_service.outstanding(repository(), date.today(), use_case_id=use_case_id)
    return [row.model_dump(mode="json") for row in rows]


if __name__ == "__main__":
    mcp.run()
