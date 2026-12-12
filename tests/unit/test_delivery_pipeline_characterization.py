"""Characterization tests for the seven-agent delivery pipeline.

These pin what the pipeline does today, with no API key, before any behavior
changes. They are the regression net for the refactor. When a later slice
changes behavior on purpose, update the snapshot in the same commit:

    UPDATE_SNAPSHOTS=1 python -m pytest tests/unit
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from multi_agent_delivery import MultiAgentDeliveryOrchestrator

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
    "test_suite.py",
    "delivery_summary.md",
    "sdlc_artifacts.md",
    "lineage_metadata.json",
}


@pytest.fixture(autouse=True)
def _offline(monkeypatch, in_tmp_cwd):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


def _run(use_case: dict, platform: str = "postgresql"):
    orchestrator = MultiAgentDeliveryOrchestrator(config={}, platform=platform, output_dir="out")
    results = orchestrator.execute(use_case["use_case_id"], use_case)
    return orchestrator, results


def _output_keys(orchestrator_context_outputs: dict) -> dict[str, list[str]]:
    return {agent: sorted(output) for agent, output in orchestrator_context_outputs.items()}


def _raw_outputs(use_case: dict) -> dict:
    """Run each agent in chain order and return the untruncated outputs."""
    from multi_agent_delivery import DELIVERY_AGENTS, DeliveryContext, DeliveryState

    orchestrator = MultiAgentDeliveryOrchestrator(
        config={}, platform="postgresql", output_dir="out"
    )
    context = DeliveryContext(
        workflow_id="characterization",
        use_case_id=use_case["use_case_id"],
        state=DeliveryState.INITIALIZED,
        use_case_data=use_case,
    )
    for agent_def in DELIVERY_AGENTS:
        name = agent_def["name"]
        context.agent_outputs[name] = orchestrator.agents[name].execute(context, {})
    return context.agent_outputs


@pytest.mark.parametrize("platform", ["postgresql", "databricks"])
def test_full_use_case_completes_with_seven_agents(full_use_case, platform):
    _, results = _run(full_use_case, platform)

    assert results["status"] == "COMPLETED"
    assert results["errors"] == []
    assert list(results["agent_outputs"]) == AGENT_ORDER
    assert {f["filename"] for f in results["artifacts"]["files"]} == ARTIFACT_NAMES


def test_minimal_use_case_completes(minimal_use_case):
    _, results = _run(minimal_use_case)

    assert results["status"] == "COMPLETED"
    assert results["errors"] == []
    assert list(results["agent_outputs"]) == AGENT_ORDER


def test_no_model_client_without_api_key(full_use_case):
    orchestrator, _ = _run(full_use_case)

    assert orchestrator.claude is None


def test_cost_is_never_tracked(full_use_case):
    # Known gap: total_cost is declared and reported, never incremented.
    _, results = _run(full_use_case)

    assert results["total_cost"] == 0.0


def test_agent_output_shape_is_stable_between_runs(full_use_case):
    first = _output_keys(_raw_outputs(full_use_case))
    second = _output_keys(_raw_outputs(full_use_case))

    assert first == second


def test_agent_output_keys_match_snapshot(full_use_case, minimal_use_case):
    actual = {
        "full": _output_keys(_raw_outputs(full_use_case)),
        "minimal": _output_keys(_raw_outputs(minimal_use_case)),
    }

    if os.environ.get("UPDATE_SNAPSHOTS"):
        SNAPSHOT.write_text(json.dumps(actual, indent=2) + "\n", encoding="utf-8")

    expected = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    assert actual == expected
