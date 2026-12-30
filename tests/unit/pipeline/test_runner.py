"""The single pipeline loop: events, contract enforcement, failure handling."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from delivery.contracts import DeliveryState
from delivery.pipeline import DELIVERY_AGENTS, iter_pipeline, run_pipeline
from delivery.pipeline import runner as runner_module
from delivery.pipeline.agents import AgentSpec
from delivery.pipeline.events import (
    AgentFailed,
    AgentFinished,
    AgentStarted,
    ArtifactsWritten,
    PipelineFinished,
    PipelineStarted,
)
from delivery.pipeline.prompts import load_prompt, prompt_files

AGENT_NAMES = [spec.name for spec in DELIVERY_AGENTS]


@pytest.fixture(autouse=True)
def _in_tmp(in_tmp_cwd):
    """The feedback loop and artifacts write relative to the working directory."""


def _events(use_case: dict, **options):
    return list(iter_pipeline(use_case["use_case_id"], use_case, output_dir="out", **options))


def _replace_agent(monkeypatch, name: str, agent_class: type) -> None:
    """Swap one agent in the chain for a test double."""
    specs = tuple(
        AgentSpec(s.name, s.display, s.state_on_complete, s.prompt_file, agent_class)
        if s.name == name
        else s
        for s in DELIVERY_AGENTS
    )
    monkeypatch.setattr(runner_module, "DELIVERY_AGENTS", specs)


# --- events -------------------------------------------------------------------


def test_one_start_and_one_finish_event_per_agent_in_chain_order(minimal_use_case):
    events = _events(minimal_use_case)

    assert [e.name for e in events if isinstance(e, AgentStarted)] == AGENT_NAMES
    assert [e.name for e in events if isinstance(e, AgentFinished)] == AGENT_NAMES
    assert [e.index for e in events if isinstance(e, AgentStarted)] == list(range(1, 8))


def test_each_agent_finishes_before_the_next_starts(minimal_use_case):
    agent_events = [
        (type(e).__name__, e.name)
        for e in _events(minimal_use_case)
        if isinstance(e, AgentStarted | AgentFinished)
    ]

    expected = [
        (kind, name) for name in AGENT_NAMES for kind in ("AgentStarted", "AgentFinished")
    ]
    assert agent_events == expected


def test_stream_opens_and_closes_with_pipeline_events(minimal_use_case):
    events = _events(minimal_use_case)

    assert isinstance(events[0], PipelineStarted)
    assert events[0].total_agents == 7
    assert isinstance(events[-2], ArtifactsWritten)
    assert isinstance(events[-1], PipelineFinished)
    assert events[-1].result.completed


def test_run_pipeline_returns_the_final_result(minimal_use_case):
    result = run_pipeline(minimal_use_case["use_case_id"], minimal_use_case, output_dir="out")

    assert result.state.state is DeliveryState.COMPLETED
    assert result.to_dict()["status"] == "COMPLETED"


# --- contract enforcement -------------------------------------------------------


def test_invalid_agent_output_stops_the_run_and_names_agent_and_field(
    minimal_use_case, monkeypatch
):
    class ModelingWithoutFacts:
        def execute(self, context, config):
            return {"conceptual_model": {"entities": [], "relationships": []}, "dimensions": []}

    _replace_agent(monkeypatch, "data_modeling", ModelingWithoutFacts)

    events = _events(minimal_use_case)
    result = events[-1].result

    assert result.status == "FAILED"
    failure = next(e for e in events if isinstance(e, AgentFailed))
    assert failure.name == "data_modeling"
    assert "data_modeling output failed its contract" in failure.error
    assert "facts: Field required" in failure.error
    assert "grain_definitions: Field required" in failure.error


def test_agents_after_a_failure_do_not_run(minimal_use_case, monkeypatch):
    class Broken:
        def execute(self, context, config):
            return {}

    _replace_agent(monkeypatch, "data_modeling", Broken)

    events = _events(minimal_use_case)

    started = [e.name for e in events if isinstance(e, AgentStarted)]
    assert started == ["assessment_discovery", "data_architect", "data_modeling"]
    assert list(events[-1].result.state.agent_outputs) == ["assessment_discovery", "data_architect"]


def test_unknown_field_in_agent_output_stops_the_run(minimal_use_case, monkeypatch):
    real = next(s for s in DELIVERY_AGENTS if s.name == "bsa").factory

    class BsaWithExtra:
        def execute(self, context, config):
            return {**real().execute(context, config), "narrative": "unvalidated text"}

    _replace_agent(monkeypatch, "bsa", BsaWithExtra)

    result = _events(minimal_use_case)[-1].result

    assert result.status == "FAILED"
    assert "narrative: Extra inputs are not permitted" in result.state.errors[0]


def test_agent_exception_fails_the_run_without_raising(minimal_use_case, monkeypatch):
    class Explodes:
        def execute(self, context, config):
            raise RuntimeError("source system unreachable")

    _replace_agent(monkeypatch, "data_architect", Explodes)

    result = _events(minimal_use_case)[-1].result

    assert result.status == "FAILED"
    assert result.state.errors == ["Data Architect Agent: source system unreachable"]
    assert result.artifacts == {}


def test_failed_run_writes_no_artifacts(minimal_use_case, monkeypatch):
    class Broken:
        def execute(self, context, config):
            return {}

    _replace_agent(monkeypatch, "assessment_discovery", Broken)

    events = _events(minimal_use_case)

    assert not any(isinstance(e, ArtifactsWritten) for e in events)
    assert not Path("out").exists()


def test_contract_failure_is_recorded_in_the_feedback_log(minimal_use_case, monkeypatch):
    class Broken:
        def execute(self, context, config):
            return {}

    _replace_agent(monkeypatch, "data_modeling", Broken)

    result = _events(minimal_use_case)[-1].result

    assert result.feedback_summary["total_misses"] == 1
    assert result.feedback_summary["by_agent"] == {"data_modeling": 1}
    log = Path("output/_feedback_loop") / f"misses_{minimal_use_case['use_case_id']}.jsonl"
    record = json.loads(log.read_text(encoding="utf-8").splitlines()[0])
    assert record["severity"] == "CRITICAL"
    assert "failed its contract" in record["description"]


# --- soft checks ------------------------------------------------------------------


def test_thin_but_valid_output_warns_and_continues(minimal_use_case, monkeypatch):
    real = next(s for s in DELIVERY_AGENTS if s.name == "bsa").factory

    class BsaWithoutEpics:
        def execute(self, context, config):
            return {**real().execute(context, config), "epics": []}

    _replace_agent(monkeypatch, "bsa", BsaWithoutEpics)

    events = _events(minimal_use_case)
    result = events[-1].result

    assert result.completed
    finished = next(e for e in events if isinstance(e, AgentFinished) and e.name == "bsa")
    assert finished.warnings == ("[bsa] bsa.epics: []",)
    assert result.state.warnings == ["[bsa] bsa.epics: []"]
    assert result.feedback_summary["by_severity"] == {"HIGH": 1}


# --- no model call ----------------------------------------------------------------


def test_the_run_record_carries_the_resolved_risk_profile(minimal_use_case):
    events = _events(minimal_use_case, config={"governance": {"appetite": "exploratory"}})

    (written,) = [e for e in events if isinstance(e, ArtifactsWritten)]
    record = json.loads(Path(written.manifest["run_record"]).read_text(encoding="utf-8"))
    profile = record["risk_profile"]
    assert record["contract_versions"]["run_record"] == "1.1.0"
    assert profile["appetite"] == "exploratory"
    assert profile["pack"] == "education"
    assert profile["tree_id"] is None and profile["answers"] == []  # no tree answers recorded


def test_tree_answers_in_the_intake_set_the_run_profile(minimal_use_case):
    minimal_use_case["governance"] = {
        "domain_facts": {"identifiable": "Yes", "leaves_university": "Yes"}
    }

    events = _events(minimal_use_case)

    (written,) = [e for e in events if isinstance(e, ArtifactsWritten)]
    record = json.loads(Path(written.manifest["run_record"]).read_text(encoding="utf-8"))
    profile = record["risk_profile"]
    assert profile["tree_id"] == "project_risk"
    assert profile["outcome"] == "external_sharing"
    assert profile["mask_default"]["STUDENT_ID"] == "REDACT"
    assert profile["sandbox_expiry_days"] == 60
    assert profile["mask_default"]["GOVERNMENT_ID"] == "REMOVE"


def test_api_key_does_not_change_the_output(minimal_use_case, monkeypatch):
    without_key = _events(minimal_use_case)[-1].result.state.agent_outputs

    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    with_key = _events(minimal_use_case)[-1].result.state.agent_outputs

    assert with_key == without_key


def test_runner_does_not_import_a_model_client():
    source = Path(runner_module.__file__).read_text(encoding="utf-8")

    assert "anthropic" not in source


# --- prompts ----------------------------------------------------------------------


@pytest.mark.parametrize("spec", DELIVERY_AGENTS, ids=lambda spec: spec.name)
def test_each_agent_prompt_loads_from_the_package(spec):
    assert load_prompt(spec.prompt_file).strip()


def test_no_prompt_file_is_orphaned():
    assert prompt_files() == sorted(spec.prompt_file for spec in DELIVERY_AGENTS)


def test_missing_prompt_raises():
    with pytest.raises(FileNotFoundError):
        load_prompt("does_not_exist.txt")
