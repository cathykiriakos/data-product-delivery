"""Run the delivery pipeline for a stored use case."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

from nidata.persistence.port import Repository, RunSnapshot
from nidata.pipeline import iter_pipeline
from nidata.pipeline.events import Event


def run_stored(
    repository: Repository,
    use_case_id: str,
    platform: str,
    output_dir: str,
    config: Mapping[str, Any] | None = None,
) -> Iterator[Event]:
    """Run the pipeline on the stored intake, yielding each event as it happens.

    The run is recorded in the repository. Raises ``UseCaseNotFound`` before
    the first event when there is no such use case: the pipeline never runs on
    a made-up intake.
    """
    intake = repository.load_use_case(use_case_id).model_dump(mode="json")
    yield from iter_pipeline(
        use_case_id,
        intake,
        platform=platform,
        output_dir=output_dir,
        config=dict(config or {}),
        repository=repository,
    )


def runs_of(repository: Repository | None, use_case_id: str) -> list[RunSnapshot]:
    """Recorded runs of a use case, most recent first."""
    return repository.list_runs(use_case_id) if repository is not None else []
