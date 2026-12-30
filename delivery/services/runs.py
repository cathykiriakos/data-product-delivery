"""Run the delivery pipeline for a stored use case."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from datetime import date
from typing import Any

from delivery.governance.profile import configured_appetite
from delivery.persistence.port import Repository, RunSnapshot
from delivery.pipeline import iter_pipeline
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
    the run completes, records resolved since the last run are marked as
    applied in it.
    """
    stored = repository.load_use_case(use_case_id)
    quarantine.sync(repository, stored, today or date.today(), configured_appetite(config))
    for event in iter_pipeline(
        use_case_id,
        stored.model_dump(mode="json"),
        platform=platform,
        output_dir=output_dir,
        config=dict(config or {}),
        repository=repository,
    ):
        if isinstance(event, PipelineFinished) and event.result.completed:
            quarantine.mark_applied(repository, use_case_id, event.result.state.workflow_id)
        yield event


def runs_of(repository: Repository | None, use_case_id: str) -> list[RunSnapshot]:
    """Recorded runs of a use case, most recent first."""
    return repository.list_runs(use_case_id) if repository is not None else []
