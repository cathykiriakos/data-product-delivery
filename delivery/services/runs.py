"""Run the delivery pipeline for a stored use case."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from datetime import date
from typing import Any

from delivery.governance.profile import configured_appetite
from delivery.persistence.port import Repository, RunSnapshot
from delivery.pipeline import PipelineResult, iter_pipeline
from delivery.pipeline.events import Event, PipelineFinished
from delivery.services import quarantine


def run_stored(
    repository: Repository,
    use_case_id: str,
    platform: str,
    output_dir: str,
    config: Mapping[str, Any] | None = None,
    today: date | None = None,
) -> Iterator[Event]:
    """Run the pipeline on the stored intake, yielding each event as it happens.

    The run is recorded in the repository. Raises ``UseCaseNotFound`` before
    the first event when there is no such use case: the pipeline never runs on
    a made-up intake.

    A restricted column with no decision does not stop the run. It is left out
    of the design, and its quarantine record is opened or reminded first. When
    the run completes, records whose decision the run's intake held are marked
    as applied in it.

    On Unity Catalog the generated SQL names the catalog the use case was read
    from, whatever the configuration file says.
    """
    stored = repository.load_use_case(use_case_id)
    appetite = configured_appetite(config)
    quarantine.sync(repository, stored, today or date.today(), appetite)
    for event in iter_pipeline(
        use_case_id,
        stored.model_dump(mode="json"),
        platform=platform,
        output_dir=output_dir,
        config=with_repository_catalog(config, repository),
        repository=repository,
    ):
        if isinstance(event, PipelineFinished) and event.result.completed:
            quarantine.mark_applied(repository, stored, event.result.state.workflow_id, appetite)
        yield event


def with_repository_catalog(
    config: Mapping[str, Any] | None, repository: Repository
) -> dict[str, Any]:
    """``config`` with ``database.catalog`` set to the repository's catalog, if it has one."""
    config = dict(config or {})
    catalog = str(getattr(repository, "catalog", "") or "").strip()
    if catalog:
        config["database"] = {**(config.get("database") or {}), "catalog": catalog}
    return config


def run_stored_to_end(
    repository: Repository,
    use_case_id: str,
    platform: str,
    output_dir: str,
    config: Mapping[str, Any] | None = None,
    today: date | None = None,
) -> PipelineResult:
    """``run_stored`` for a caller that needs only the result, such as the CLI."""
    result = None
    for event in run_stored(repository, use_case_id, platform, output_dir, config, today):
        if isinstance(event, PipelineFinished):
            result = event.result
    if result is None:  # iter_pipeline always ends with PipelineFinished
        raise RuntimeError(f"The run of {use_case_id} ended without a result.")
    return result


def runs_of(repository: Repository | None, use_case_id: str) -> list[RunSnapshot]:
    """Recorded runs of a use case, most recent first."""
    return repository.list_runs(use_case_id) if repository is not None else []
