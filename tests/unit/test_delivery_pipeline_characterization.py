"""Characterization tests for the seven-agent delivery pipeline.

These pin what the pipeline produces. They were written against the old
orchestrator before any behavior changed, and the snapshot has not changed
since, which is the evidence that moving the agents into ``delivery`` kept their
output the same. When a later slice changes output on purpose, update the
snapshot in the same commit:

    UPDATE_SNAPSHOTS=1 python -m pytest tests/unit
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from delivery.pipeline import run_pipeline

SNAPSHOT = Path(__file__).parent / "snapshots" / "agent_output_keys.json"

AGENT_ORDER = [
    "assessment_discovery",
    "data_architect",
    "data_modeling",
    "senior_data_engineering",
    "quality_engineering",
    "bsa",
    "review_summary",
]

ARTIFACT_NAMES = {
    "ddl_complete.sql",
    "dq_assertions.sql",
    "dq_assertions.json",
    "delivery_summary.md",
    "sdlc_artifacts.md",
    "graph.json",
    "run_record.json",
    "validation_report.json",
}


@pytest.fixture(autouse=True)
def _in_tmp(in_tmp_cwd):
    """The feedback loop and artifacts write relative to the working directory."""


def _run(use_case: dict, platform: str = "postgresql"):
    return run_pipeline(use_case["use_case_id"], use_case, platform=platform, output_dir="out")


def _output_keys(outputs: dict) -> dict[str, list[str]]:
    return {agent: sorted(output) for agent, output in outputs.items()}


@pytest.mark.parametrize("platform", ["postgresql", "databricks"])
def test_full_use_case_completes_with_seven_agents(full_use_case, platform):
    result = _run(full_use_case, platform)

    assert result.status == "COMPLETED"
    assert result.state.errors == []
    assert list(result.state.agent_outputs) == AGENT_ORDER
    assert {f["filename"] for f in result.artifacts["files"]} == ARTIFACT_NAMES


def test_minimal_use_case_completes(minimal_use_case):
    result = _run(minimal_use_case)

    assert result.status == "COMPLETED"
    assert result.state.errors == []
    assert list(result.state.agent_outputs) == AGENT_ORDER


def test_agent_output_shape_is_stable_between_runs(full_use_case):
    first = _output_keys(_run(full_use_case).state.agent_outputs)
    second = _output_keys(_run(full_use_case).state.agent_outputs)

    assert first == second


def test_agent_output_keys_match_snapshot(full_use_case, minimal_use_case):
    actual = {
        "full": _output_keys(_run(full_use_case).state.agent_outputs),
        "minimal": _output_keys(_run(minimal_use_case).state.agent_outputs),
    }

    if os.environ.get("UPDATE_SNAPSHOTS"):
        SNAPSHOT.write_text(json.dumps(actual, indent=2) + "\n", encoding="utf-8")

    expected = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    assert actual == expected
