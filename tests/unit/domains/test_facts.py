"""Domain facts: the pack declares them, the intake records them, the tree reads them."""

from __future__ import annotations

import copy
from datetime import date

import pytest
from pydantic import ValidationError

from delivery.contracts import UseCaseIntake
from delivery.contracts.governance import Governance
from delivery.domains import facts as facts_module
from delivery.domains.facts import FactError, load_facts, parse_facts
from delivery.governance import evaluate as policy
from delivery.governance import profile

TODAY = date(2026, 12, 14)
HEALTH = {"identifiable": "Yes", "leaves_university": "No", "health_adjacent": "Yes"}


def _schema(**changes) -> dict:
    data = {
        "version": 1,
        "facts": [
            {
                "id": "colour",
                "label": "Colour",
                "kind": "choice",
                "options": [{"value": "red", "label": "Red"}, {"value": "blue", "label": "Blue"}],
            },
            {"id": "note", "label": "Note", "kind": "text"},
            {"id": "since", "label": "Since", "kind": "date", "was": "ethics.since"},
        ],
    }
    data.update(changes)
    return data


# --- the schema -------------------------------------------------------------------------------


def test_the_education_pack_declares_its_facts_once():
    schema = load_facts("education")

    assert schema.version == 1
    assert "contains_education_records" in schema.by_id
    assert schema.by_id["irb_expiry"].kind == "date"
    assert schema.by_id["human_subjects"].default == "unsure"


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"kind": "colour"}, "Input should be 'choice', 'text' or 'date'"),
        ({"options": [{"value": "red", "label": "Red"}]}, "fewer than two options"),
        ({"default": "green"}, "a default that is not an option"),
        ({"id": "Colour"}, "String should match pattern"),
        ({"extra": 1}, "Extra inputs are not permitted"),
        ({"expiry": True}, "is choice and marked as an expiry"),
    ],
)
def test_a_bad_fact_is_named(change, message):
    data = _schema()
    data["facts"][0].update(change)

    with pytest.raises(FactError, match=message):
        parse_facts(data, "t/facts.yaml")


def test_a_text_fact_may_not_list_options_or_a_default():
    data = _schema()
    data["facts"][1]["options"] = [{"value": "a", "label": "A"}, {"value": "b", "label": "B"}]
    with pytest.raises(FactError, match="is text and lists options"):
        parse_facts(data, "t")

    data = _schema()
    data["facts"][1]["default"] = "x"
    with pytest.raises(FactError, match="is text and has a default"):
        parse_facts(data, "t")


def test_a_repeated_id_or_legacy_path_is_rejected():
    data = _schema()
    data["facts"].append(dict(data["facts"][1]))
    with pytest.raises(FactError, match="fact ids repeat: note"):
        parse_facts(data, "t")

    data = _schema()
    data["facts"][1]["was"] = "ethics.since"
    with pytest.raises(FactError, match="name the same `was` path"):
        parse_facts(data, "t")


def test_values_are_coerced_by_kind():
    schema = parse_facts(_schema(), "t")

    assert schema.coerce_all({"since": "2027-01-02", "note": "  hi ", "colour": "red"}, "f") == {
        "since": date(2027, 1, 2),
        "note": "hi",
        "colour": "red",
    }
    assert schema.coerce_all({"note": ""}, "f") == {"note": None}
    with pytest.raises(FactError, match="Colour: 'green' is not one of the options"):
        schema.coerce_all({"colour": "green"}, "f")
    with pytest.raises(FactError, match="Since: enter a date as YYYY-MM-DD"):
        schema.coerce_all({"since": "soon"}, "f")
    with pytest.raises(FactError, match="'size' is not a fact of this pack. The facts are: colour"):
        schema.coerce_all({"size": "L"}, "f")


def test_migrate_moves_legacy_paths_and_leaves_the_caller_alone():
    schema = parse_facts(_schema(), "t")
    raw = {"owner": {"name": "D"}, "ethics": {"since": "2020-01-01"}}
    before = copy.deepcopy(raw)

    moved = schema.migrate(raw)

    assert moved == {"owner": {"name": "D"}, "domain_facts": {"since": "2020-01-01"}}
    assert raw == before


# --- the intake -------------------------------------------------------------------------------


def test_facts_recorded_for_another_pack_are_refused():
    with pytest.raises(ValidationError, match="recorded for the 'finance' pack"):
        Governance.model_validate({"domain": "finance", "domain_facts": {"human_subjects": "yes"}})


def test_an_empty_block_records_the_pack_defaults_and_no_domain_until_a_fact_is_answered():
    governance = Governance.model_validate({})

    # The defaults are the answers the old contract carried as enum defaults.
    assert governance.domain_facts == {
        "contains_education_records": "unsure",
        "from_covered_component": "unsure",
        "human_subjects": "unsure",
    }
    assert governance.domain == "education"
    assert governance.fact("irb_expiry") is None


# --- the expiry projection ---------------------------------------------------------------------


def test_only_the_irb_date_is_an_expiry_fact_of_the_education_pack():
    assert [fact.id for fact in load_facts("education").expiry_facts()] == ["irb_expiry"]
    assert load_facts("legal").expiry_facts() == []
    assert load_facts("finance").expiry_facts() == []


def test_the_earliest_expiry_is_the_first_of_the_agreements_and_the_expiry_facts(
    governed_use_case,
):
    governance = Governance.model_validate(governed_use_case["governance"])
    assert governance.earliest_expiry() == date(2027, 8, 31)  # the agreement

    governance.agreements[0].expiry = date(2028, 1, 1)
    assert governance.earliest_expiry() == date(2027, 9, 30)  # now the IRB date

    governance.agreements = []
    del governance.domain_facts["irb_expiry"]
    assert governance.earliest_expiry() is None

    assert Governance.model_validate({}).earliest_expiry() is None


def test_the_intake_schema_publishes_facts_as_an_open_mapping():
    schema = UseCaseIntake.model_json_schema()
    governance = schema["$defs"]["Governance"]["properties"]

    assert "ethics" not in governance and "contains_education_records" not in governance
    assert governance["domain_facts"]["type"] == "object"
    assert UseCaseIntake.contract_version == "3.0.0"


# --- the tree reads its answers from the facts ------------------------------------------------


def test_tree_answers_come_from_the_facts(governed_use_case):
    intake = UseCaseIntake.model_validate(governed_use_case)
    assert profile.tree_answers(intake) is None

    governed_use_case["governance"]["domain_facts"].update(HEALTH)
    intake = UseCaseIntake.model_validate(governed_use_case)
    assert profile.tree_answers(intake) == HEALTH


def test_a_report_on_an_intake_with_tree_answers_carries_the_outcome(governed_use_case):
    governed_use_case["governance"]["domain_facts"].update(HEALTH)

    report = policy.evaluate(governed_use_case, TODAY)

    assert report.risk_profile.outcome == "health_source"
    assert report.risk_profile.mask_default["HEALTH"] == "REMOVE"
    assert [a.answer for a in report.risk_profile.answers] == ["Yes", "No", "Yes"]


def test_an_unsure_tree_answer_in_the_facts_takes_the_cautious_branch(governed_use_case):
    governed_use_case["governance"]["domain_facts"].update(
        identifiable="Unsure", leaves_university="Unsure"
    )

    report = policy.evaluate(governed_use_case, TODAY)

    assert report.risk_profile.outcome == "external_sharing"


def test_a_partial_walk_is_recorded_as_incomplete(governed_use_case):
    governed_use_case["governance"]["domain_facts"]["identifiable"] = "Yes"

    report = policy.evaluate(governed_use_case, TODAY)

    assert report.risk_profile.complete is False
    assert report.risk_profile.outcome is None


def test_a_tree_question_the_pack_does_not_declare_fails_at_load(monkeypatch):
    schema = load_facts("education")
    trimmed = schema.model_copy(
        update={"facts": [f for f in schema.facts if f.id != "health_adjacent"]}
    )
    monkeypatch.setattr(facts_module, "load_facts", lambda pack_id=None: trimmed)
    monkeypatch.setattr(profile, "load_facts", lambda pack_id=None: trimmed)

    with pytest.raises(profile.ProfileError, match="node 'health_adjacent'.*declares no fact"):
        profile.validate_pack_profiles("education")


def _with_facts(monkeypatch, schema) -> None:
    monkeypatch.setattr(facts_module, "load_facts", lambda pack_id=None: schema)
    monkeypatch.setattr(profile, "load_facts", lambda pack_id=None: schema)


def _changed(schema, fact_id: str, **changes):
    facts = [f.model_copy(update=changes) if f.id == fact_id else f for f in schema.facts]
    return schema.model_copy(update={"facts": facts})


def test_a_fact_no_section_asks_and_no_tree_asks_fails_at_load(monkeypatch):
    _with_facts(monkeypatch, _changed(load_facts("education"), "irb_protocol", section=None))

    with pytest.raises(profile.ProfileError, match="fact 'irb_protocol': no section asks it"):
        profile.validate_pack_profiles("education")


def test_a_tree_question_may_not_also_sit_in_a_section(monkeypatch):
    _with_facts(monkeypatch, _changed(load_facts("education"), "identifiable", section="records"))

    with pytest.raises(profile.ProfileError, match="'identifiable'.*may not also be in a section"):
        profile.validate_pack_profiles("education")


# --- how the wizard asks them (D5) -------------------------------------------------------------


def test_the_education_pack_says_where_each_question_is_asked():
    schema = load_facts("education")

    assert [s.id for s in schema.sections] == ["funding", "requester", "records", "human_subjects"]
    assert [s.id for s in schema.sections_for("project")] == ["funding"]
    assert [s.id for s in schema.sections_for("people")] == ["requester"]
    assert [f.id for f in schema.facts_in("requester")] == ["requestor_role", "sponsoring_faculty"]
    assert [f.id for f in schema.unsectioned()] == [
        "identifiable",
        "leaves_university",
        "health_adjacent",
    ]
    assert "makes no determination under FERPA" in schema.intro


def test_a_fact_in_an_undeclared_section_is_refused():
    data = _schema(sections=[{"id": "colours", "title": "Colours"}])
    data["facts"][0]["section"] = "shapes"

    with pytest.raises(FactError, match="fact 'colour' names a section that is not declared"):
        parse_facts(data, "t/facts.yaml")


def test_section_ids_must_be_unique_and_placements_known():
    with pytest.raises(FactError, match="section ids repeat"):
        parse_facts(_schema(sections=[{"id": "a"}, {"id": "a"}]), "t/facts.yaml")
    with pytest.raises(FactError, match="Input should be 'project', 'people' or 'domain'"):
        parse_facts(_schema(sections=[{"id": "a", "placement": "sidebar"}]), "t/facts.yaml")


def test_a_custom_policy_still_reads_the_intake_tree_answers(governed_use_case):
    from delivery.governance.policy import load_policy

    governed_use_case["governance"]["domain_facts"].update(HEALTH)
    custom = copy.deepcopy(load_policy())

    report = policy.evaluate(governed_use_case, TODAY, custom)

    assert report.risk_profile.outcome == "health_source"
