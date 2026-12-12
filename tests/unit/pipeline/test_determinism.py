"""Two runs with the same inputs, clock and identifier source are equal."""

from __future__ import annotations

import itertools
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from nidata.pipeline import run_pipeline
from nidata.pipeline.feedback import FeedbackLoop


@pytest.fixture(autouse=True)
def _in_tmp(in_tmp_cwd):
    """The feedback loop and artifacts write relative to the working directory."""


def _fixed_clock():
    """A clock that starts at a fixed instant and advances one second per call."""
    ticks = itertools.count()
    start = datetime(2026, 1, 15, 9, 0, 0)
    return lambda: start + timedelta(seconds=next(ticks))


def _fixed_ids():
    counter = itertools.count(1)
    return lambda: f"00000000-0000-0000-0000-{next(counter):012d}"


def _run(use_case: dict, output_dir: str, platform: str = "postgresql"):
    return run_pipeline(
        use_case["use_case_id"],
        use_case,
        platform=platform,
        output_dir=output_dir,
        clock=_fixed_clock(),
        new_id=_fixed_ids(),
    )


def _artifact_bytes(root: str) -> dict[str, bytes]:
    base = Path(root)
    files = sorted(p for p in base.rglob("*") if p.is_file())
    return {p.relative_to(base).as_posix(): p.read_bytes() for p in files}


def test_results_are_equal_excluding_the_feedback_summary(full_use_case):
    first = _run(full_use_case, "run_a").to_dict()
    second = _run(full_use_case, "run_b").to_dict()

    for result in (first, second):
        result.pop("feedback_summary")
        # the manifest lists each file by path, and the two runs wrote to different folders
        result["artifacts"]["files"] = [f["filename"] for f in result["artifacts"]["files"]]

    assert first == second


def test_workflow_id_and_timestamps_come_from_the_injected_sources(minimal_use_case):
    result = _run(minimal_use_case, "out")

    assert result.state.workflow_id == "00000000-0000-0000-0000-000000000001"
    assert result.state.started_at == "2026-01-15T09:00:00"
    assert result.state.completed_at > result.state.started_at


@pytest.mark.parametrize("platform", ["postgresql", "databricks"])
def test_artifacts_are_byte_identical_between_runs(full_use_case, platform):
    _run(full_use_case, "run_a", platform)
    _run(full_use_case, "run_b", platform)

    first, second = _artifact_bytes("run_a"), _artifact_bytes("run_b")
    assert len(first) == 5
    assert first == second


def test_minimal_intake_runs_end_to_end_without_a_validation_stop(minimal_use_case):
    result = _run(minimal_use_case, "out")

    assert result.completed
    assert result.state.errors == []
    assert len(result.state.agent_outputs) == 7


def test_feedback_loop_uses_the_injected_clock_and_ids(tmp_path):
    feedback = FeedbackLoop(
        {}, clock=_fixed_clock(), new_id=_fixed_ids(), storage_dir=str(tmp_path / "fb")
    )

    record = feedback.record_user_feedback("w1", "UC-1", "bsa", "Stories are too coarse")

    assert record.miss_id == "MISS_000000000001"
    assert record.created_at == "2026-01-15T09:00:00"
