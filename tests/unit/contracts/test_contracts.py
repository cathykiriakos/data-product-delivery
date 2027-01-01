"""The contracts accept what the agents produce today and reject what they should."""

from __future__ import annotations

import copy

import pytest
from pydantic import ValidationError

from delivery.contracts import (
    AGENT_CONTRACTS,
    PUBLISHED,
    DeliveryContext,
    DeliveryState,
    RunRecord,
    UseCaseIntake,
)
from delivery.pipeline import DELIVERY_AGENTS
from delivery.pipeline.state import PipelineState

AGENT_NAMES = list(AGENT_CONTRACTS)


def _raw_outputs(use_case: dict) -> dict[str, dict]:
    """Each agent's output exactly as it returns it, before the runner validates it."""
    state = PipelineState(
        workflow_id="contracts",
        use_case_id=use_case["use_case_id"],
        state=DeliveryState.INITIALIZED,
        use_case_data=use_case,
    )
    for spec in DELIVERY_AGENTS:
        state.agent_outputs[spec.name] = spec.factory().execute(state, {})
    return state.agent_outputs


@pytest.fixture
def full_outputs(full_use_case):
    return _raw_outputs(full_use_case)


@pytest.fixture
def minimal_outputs(minimal_use_case):
    return _raw_outputs(minimal_use_case)


def test_contract_registry_matches_the_agent_chain():
    assert AGENT_NAMES == [spec.name for spec in DELIVERY_AGENTS]


@pytest.mark.parametrize("agent", AGENT_NAMES)
def test_full_fixture_output_satisfies_contract(agent, full_outputs):
    AGENT_CONTRACTS[agent].model_validate(full_outputs[agent])


@pytest.mark.parametrize("agent", AGENT_NAMES)
def test_minimal_fixture_output_satisfies_contract(agent, minimal_outputs):
    AGENT_CONTRACTS[agent].model_validate(minimal_outputs[agent])


@pytest.mark.parametrize("agent", AGENT_NAMES)
def test_contract_round_trips_agent_output(agent, full_outputs):
    model = AGENT_CONTRACTS[agent].model_validate(full_outputs[agent])

    assert model.model_dump(by_alias=True) == full_outputs[agent]


def test_missing_required_field_names_the_field(full_outputs):
    broken = copy.deepcopy(full_outputs["data_modeling"])
    del broken["facts"]

    with pytest.raises(ValidationError) as error:
        AGENT_CONTRACTS["data_modeling"].model_validate(broken)

    assert error.value.errors()[0]["loc"] == ("facts",)


def test_nested_missing_field_names_its_path(full_outputs):
    broken = copy.deepcopy(full_outputs["data_modeling"])
    del broken["facts"][0]["columns"][0]["type"]

    with pytest.raises(ValidationError) as error:
        AGENT_CONTRACTS["data_modeling"].model_validate(broken)

    assert error.value.errors()[0]["loc"] == ("facts", 0, "columns", 0, "type")


@pytest.mark.parametrize("agent", AGENT_NAMES)
def test_every_field_of_an_agent_output_is_required(agent):
    fields = AGENT_CONTRACTS[agent].model_fields
    optional = [name for name, field in fields.items() if not field.is_required()]

    assert optional == [], "a sparse intake gives empty lists, not missing keys"


def test_an_engineering_output_without_file_lineage_is_rejected(full_outputs):
    broken = copy.deepcopy(full_outputs["senior_data_engineering"])
    del broken["file_origins"]

    with pytest.raises(ValidationError) as error:
        AGENT_CONTRACTS["senior_data_engineering"].model_validate(broken)

    assert error.value.errors()[0]["loc"] == ("file_origins",)


def test_unknown_field_is_rejected(full_outputs):
    extended = {**full_outputs["bsa"], "narrative": "added by a model"}

    with pytest.raises(ValidationError) as error:
        AGENT_CONTRACTS["bsa"].model_validate(extended)

    assert error.value.errors()[0]["type"] == "extra_forbidden"


def test_wrong_type_is_rejected(full_outputs):
    broken = {**full_outputs["assessment_discovery"], "completeness_score": "high"}

    with pytest.raises(ValidationError):
        AGENT_CONTRACTS["assessment_discovery"].model_validate(broken)


def test_intake_accepts_both_fixtures(full_use_case, minimal_use_case):
    full = UseCaseIntake.model_validate(full_use_case)
    minimal = UseCaseIntake.model_validate(minimal_use_case)

    assert len(full.source_tables) == len(full_use_case["source_tables"])
    assert minimal.data_quality_rules == []


def test_intake_requires_an_identifier(minimal_use_case):
    with pytest.raises(ValidationError) as error:
        UseCaseIntake.model_validate({**minimal_use_case, "use_case_id": ""})

    assert error.value.errors()[0]["loc"] == ("use_case_id",)


def test_delivery_context_holds_typed_outputs(minimal_use_case, minimal_outputs):
    context = DeliveryContext(
        workflow_id="w1",
        use_case_id=minimal_use_case["use_case_id"],
        use_case=minimal_use_case,
        agent_outputs={"assessment_discovery": minimal_outputs["assessment_discovery"]},
    )

    assert context.state is DeliveryState.INITIALIZED
    assert context.agent_outputs.assessment_discovery.source_tables_count == 1
    assert context.agent_outputs.data_architect is None


def test_run_record_defaults_to_no_model():
    record = RunRecord(
        run_id="r1",
        use_case_id="UC-1",
        started_at="2026-12-12T00:00:00",
        completed_at="2026-12-12T00:00:01",
        platform="postgres",
        code_commit="unknown",
        contract_versions={"use_case_intake": "1.0.0"},
        input_hash="0" * 64,
    )

    assert record.model_id is None
    assert record.input_tokens == 0
    assert record.cost_usd == 0.0


def test_every_published_contract_has_a_version():
    for name, model in PUBLISHED.items():
        assert model.json_schema()["x-contract-version"] == model.contract_version, name
