"""Risk profiles and decision trees: pack defaults, then appetite, then the tree, then floors."""

from __future__ import annotations

import copy
from datetime import date

import pytest

from delivery.contracts import RiskProfile, UseCaseIntake
from delivery.contracts.governance import Severity
from delivery.contracts.risk_profile import Overlay
from delivery.governance import classification, profile, tree
from delivery.governance import evaluate as policy_module
from delivery.governance.classification import MaskStrategy, flag_column, use_profile
from delivery.governance.policy import load_policy
from delivery.governance.quarantine import quarantine_policy
from delivery.governance.tiers import sandbox_expiry

TODAY = date(2026, 12, 14)
STANDARD = {"identifiable": "Yes", "leaves_university": "No", "health_adjacent": "No"}
EXTERNAL = {"identifiable": "Yes", "leaves_university": "Yes"}
HEALTH = {"identifiable": "Yes", "leaves_university": "No", "health_adjacent": "Yes"}


def _tree(**changes) -> dict:
    data = {
        "id": "t",
        "version": 1,
        "start": "a",
        "nodes": {
            "a": {
                "question": "A?",
                "options": [
                    {"answer": "Yes", "next": "b"},
                    {"answer": "No", "outcome": "low"},
                    {"answer": "Unsure", "next": "b", "cautious": True},
                ],
            },
            "b": {
                "question": "B?",
                "options": [
                    {"answer": "Yes", "outcome": "high"},
                    {"answer": "No", "outcome": "low"},
                ],
            },
        },
        "outcomes": {"low": {"label": "Low"}, "high": {"label": "High"}},
    }
    data.update(changes)
    return data


# --- the baseline: balanced with no answers is today's policy -------------------------------------


def test_balanced_with_no_answers_is_the_policy_file_exactly():
    policy = load_policy()
    resolved = profile.resolve_profile(appetite="balanced")

    assert resolved.check_severity == {
        rule["id"]: Severity(rule["severity"]) for rule in policy["checks"]
    }
    assert resolved.mask_default == {
        entry.code: entry.strategy.value for entry in classification.sensitivity_types()
    }
    clock = policy["quarantine"]
    assert resolved.quarantine.acknowledge_within_days == clock["acknowledge_within_days"]
    assert resolved.quarantine.resolve_within_days == clock["resolve_within_days"]
    assert resolved.sandbox_expiry_days == policy["sandbox_expiry_days"]
    assert all(resolved.keep_in_clear_allowed.values())
    assert resolved.tree_id is None and resolved.complete and resolved.label == "balanced"


def test_the_default_appetite_is_balanced(monkeypatch):
    monkeypatch.delenv(profile.APPETITE_VARIABLE, raising=False)

    assert profile.configured_appetite() == "balanced"
    config = {"governance": {"appetite": "conservative"}}
    assert profile.configured_appetite(config) == "conservative"
    monkeypatch.setenv(profile.APPETITE_VARIABLE, "exploratory")
    assert profile.configured_appetite(config) == "exploratory"


def test_an_unknown_appetite_is_refused(monkeypatch):
    with pytest.raises(profile.ProfileError, match="not one of"):
        profile.configured_appetite({"governance": {"appetite": "reckless"}})


def test_every_gap_report_carries_its_profile(governed_use_case):
    report = policy_module.evaluate(governed_use_case, TODAY)

    assert isinstance(report.risk_profile, RiskProfile)
    assert report.risk_profile.appetite == "balanced"
    assert report.risk_profile.policy_version == report.policy_version


# --- appetites ------------------------------------------------------------------------------------


def test_conservative_turns_every_check_into_a_blocker():
    resolved = profile.resolve_profile(appetite="conservative")

    assert set(resolved.check_severity.values()) == {Severity.BLOCKS_PROMOTION}
    restricted = [
        e.code for e in classification.sensitivity_types() if e.sensitivity.value == "RESTRICTED"
    ]
    assert all(resolved.mask_default[code] == "REMOVE" for code in restricted)
    balanced = profile.resolve_profile()
    assert resolved.quarantine.resolve_within_days < balanced.quarantine.resolve_within_days


def test_exploratory_loosens_within_the_floors():
    resolved = profile.resolve_profile(appetite="exploratory")

    assert resolved.check_severity["deidentification_confirmed"] is Severity.ADVISORY
    assert resolved.check_severity["restricted_columns_decided"] is Severity.BLOCKS_PROMOTION
    assert resolved.sandbox_expiry_days == 180
    assert resolved.mask_default["GOVERNMENT_ID"] == "REMOVE"


def test_appetite_changes_what_blocks_in_a_report(governed_use_case):
    del governed_use_case["governance"]["classification"]

    balanced = policy_module.evaluate(governed_use_case, TODAY, appetite="balanced")
    conservative = policy_module.evaluate(governed_use_case, TODAY, appetite="conservative")

    assert balanced.ready_for_promotion is True
    assert conservative.ready_for_promotion is False
    assert [g.check for g in conservative.blocking] == ["classification_recorded"]


def test_balanced_must_be_an_empty_overlay(monkeypatch):
    appetites = copy.deepcopy(profile.load_appetites())
    appetites["balanced"] = Overlay(sandbox_expiry_days=10)
    data = {name: overlay.model_dump() for name, overlay in appetites.items()}
    monkeypatch.setattr(profile, "read_pack_yaml", lambda name, pack_id=None: data)

    with pytest.raises(profile.ProfileError, match="balanced must be empty"):
        profile.load_appetites()


# --- the tree -------------------------------------------------------------------------------------


def test_the_education_tree_loads_and_every_outcome_resolves_under_every_appetite():
    tried = profile.validate_pack_profiles("education")

    assert sorted(tried) == ["aggregate_only", "external_sharing", "health_source", "standard"]


def test_answers_reach_an_outcome_and_are_recorded():
    resolved = profile.resolve_profile(appetite="balanced", answers=EXTERNAL)

    assert resolved.complete and resolved.outcome == "external_sharing"
    assert [(a.node, a.answer) for a in resolved.answers] == [
        ("identifiable", "Yes"),
        ("leaves_university", "Yes"),
    ]
    assert resolved.tree_id == "project_risk" and resolved.tree_version == 1
    assert resolved.label == "balanced, Identifiable data or results leaving the university"


def test_an_outcome_tightens_the_profile():
    resolved = profile.resolve_profile(appetite="balanced", answers=EXTERNAL)

    assert resolved.check_severity["classification_recorded"] is Severity.BLOCKS_PROMOTION
    assert resolved.mask_default["EMAIL"] == "REDACT"  # the pack default is HASH
    assert resolved.sandbox_expiry_days == 60


def test_the_stricter_value_wins_between_appetite_and_outcome():
    # Exploratory makes deidentification advisory and the Sandbox 180 days; the
    # health outcome shortens the quarantine clock and removes health columns.
    resolved = profile.resolve_profile(appetite="exploratory", answers=HEALTH)

    assert resolved.sandbox_expiry_days == 180  # the outcome does not set it
    assert resolved.quarantine.resolve_within_days == 7  # outcome 7 beats appetite 21
    assert resolved.mask_default["HEALTH"] == "REMOVE"
    assert resolved.keep_in_clear_allowed["HEALTH"] is False

    # And an outcome can never loosen: conservative already removes HEALTH,
    # and the standard outcome's advisory-to-blocking is a no-op on top of it.
    strict = profile.resolve_profile(appetite="conservative", answers=STANDARD)
    assert set(strict.check_severity.values()) == {Severity.BLOCKS_PROMOTION}


def test_unsure_takes_the_cautious_branch():
    answers = {"identifiable": "unsure", "leaves_university": "Unsure"}
    resolved = profile.resolve_profile(answers=answers)

    assert resolved.outcome == "external_sharing"
    assert [a.answer for a in resolved.answers] == ["Unsure", "Unsure"]


def test_incomplete_answers_apply_no_outcome():
    resolved = profile.resolve_profile(appetite="balanced", answers={"identifiable": "Yes"})

    assert resolved.complete is False
    assert resolved.outcome is None
    assert resolved.check_severity == profile.resolve_profile(appetite="balanced").check_severity


def test_an_answer_that_is_not_an_option_is_refused():
    with pytest.raises(tree.TreeError, match="is not an answer to 'identifiable'"):
        profile.resolve_profile(answers={"identifiable": "Maybe"})


def test_a_tree_with_a_cycle_fails_at_load():
    data = _tree()
    data["nodes"]["b"]["options"][1] = {"answer": "No", "next": "a"}
    data["outcomes"].pop("low")
    data["nodes"]["a"]["options"][1] = {"answer": "No", "next": "b"}

    with pytest.raises(tree.TreeError, match="the tree loops: a -> b -> a"):
        tree.parse_tree(data, "t.yaml")


def test_a_tree_with_an_unreachable_node_fails_at_load():
    data = _tree()
    data["nodes"]["c"] = {
        "question": "C?",
        "options": [{"answer": "Yes", "outcome": "low"}, {"answer": "No", "outcome": "high"}],
    }

    with pytest.raises(tree.TreeError, match="no path reaches node\\(s\\): c"):
        tree.parse_tree(data, "t.yaml")


@pytest.mark.parametrize(
    ("change", "fragment"),
    [
        ({"start": "zzz"}, "start node 'zzz' is not in"),
        (
            {"outcomes": {"low": {"label": "Low"}, "high": {"label": "High"}, "x": {"label": "X"}}},
            "no option leads to outcome",
        ),
    ],
)
def test_a_tree_that_strands_a_person_fails_at_load(change, fragment):
    with pytest.raises(tree.TreeError, match=fragment):
        tree.parse_tree(_tree(**change), "t.yaml")


def test_an_option_must_lead_somewhere_and_only_one_place():
    data = _tree()
    data["nodes"]["b"]["options"][0] = {"answer": "Yes"}
    with pytest.raises(tree.TreeError, match="exactly one of `next` or `outcome`"):
        tree.parse_tree(data, "t.yaml")

    data["nodes"]["b"]["options"][0] = {"answer": "Yes", "next": "a", "outcome": "high"}
    with pytest.raises(tree.TreeError, match="exactly one of `next` or `outcome`"):
        tree.parse_tree(data, "t.yaml")


def test_a_walk_reports_the_pending_node():
    parsed = tree.parse_tree(_tree(), "t.yaml")

    walked = tree.walk(parsed, {"a": "Yes"})

    assert walked.pending == "b" and walked.outcome is None and not walked.complete


# --- floors ---------------------------------------------------------------------------------------


def _profile_with_outcome(overlay: dict) -> RiskProfile:
    data = _tree()
    data["outcomes"]["high"]["overlay"] = overlay
    parsed = tree.parse_tree(data, "t.yaml")
    monkey_tree = parsed

    original = profile._tree_for
    profile._tree_for = lambda pack_id, tree_id: monkey_tree  # type: ignore[assignment]
    try:
        return profile.resolve_profile(answers={"a": "Yes", "b": "Yes"})
    finally:
        profile._tree_for = original  # type: ignore[assignment]


def test_an_overlay_that_hashes_a_government_id_fails_naming_the_outcome():
    message = "outcome high of tree t: mask_default for GOVERNMENT_ID"
    with pytest.raises(profile.ProfileError, match=message):
        _profile_with_outcome({"mask_default": {"GOVERNMENT_ID": "HASH"}})


def test_an_overlay_cannot_make_keep_a_default():
    with pytest.raises(profile.ProfileError, match="KEEP cannot be a default"):
        _profile_with_outcome({"mask_default": {"EMAIL": "KEEP"}})


def test_an_appetite_cannot_make_the_floor_check_advisory(monkeypatch):
    appetites = {name: o.model_dump() for name, o in profile.load_appetites().items()}
    appetites["exploratory"]["check_severity"]["restricted_columns_decided"] = "advisory"
    monkeypatch.setattr(profile, "read_pack_yaml", lambda name, pack_id=None: appetites)

    with pytest.raises(profile.ProfileError, match="restricted_columns_decided must keep blocking"):
        profile.resolve_profile(appetite="exploratory")


def test_an_overlay_naming_an_unknown_check_or_type_fails():
    with pytest.raises(profile.ProfileError, match="'no_such_check' is not a check"):
        _profile_with_outcome({"check_severity": {"no_such_check": "advisory"}})
    with pytest.raises(profile.ProfileError, match="'PASSPORT' is not a sensitivity type"):
        _profile_with_outcome({"mask_default": {"PASSPORT": "REMOVE"}})


# --- the profile reaches the column decisions and the clocks --------------------------------------


def test_flag_column_takes_its_default_masking_from_the_profile():
    column = {"table_name": "students", "column_name": "email"}
    external = profile.resolve_profile(answers=EXTERNAL)

    assert flag_column(column).strategy is MaskStrategy.HASH
    assert flag_column(column, external).strategy is MaskStrategy.REDACT
    with use_profile(external):
        assert flag_column(column).strategy is MaskStrategy.REDACT
    assert flag_column(column).strategy is MaskStrategy.HASH


def test_a_profile_can_forbid_keeping_a_type_in_clear():
    column = {
        "table_name": "visits",
        "column_name": "diagnosis_code",
        "masking_strategy": "KEEP",
        "decision_by": "Dr. Okafor",
        "decision_reason": "The outcome under study",
    }
    health = profile.resolve_profile(answers=HEALTH)

    assert flag_column(column).decided is True
    flag = flag_column(column, health)
    assert flag.decided is False
    assert flag.strategy is MaskStrategy.REMOVE
    assert "not allowed under the current risk profile" in flag.problem


def test_the_quarantine_clock_and_the_sandbox_life_follow_the_profile():
    conservative = profile.resolve_profile(appetite="conservative")

    rules = quarantine_policy(profile=conservative)
    assert (rules.acknowledge_within_days, rules.resolve_within_days) == (1, 7)
    assert rules.escalation == quarantine_policy().escalation
    assert sandbox_expiry(date(2026, 12, 1), conservative) == date(2027, 1, 30)
    with use_profile(conservative):
        assert sandbox_expiry(date(2026, 12, 1)) == date(2027, 1, 30)
    assert sandbox_expiry(date(2026, 12, 1)) == date(2027, 3, 1)


def test_a_profile_makes_a_restricted_default_without_a_decision_a_quarantine(governed_use_case):
    # Under the health outcome a HEALTH column with no decision is removed, not redacted.
    governed_use_case["source_columns"].append(
        {"table_name": "students", "column_name": "diagnosis_code"}
    )
    intake = UseCaseIntake.model_validate(governed_use_case)
    health = profile.resolve_profile(answers=HEALTH)

    report = policy_module.evaluate(intake, TODAY, profile=health)

    [gap] = [g for g in report.gaps if g.check == "restricted_columns_decided"]
    assert "left out of the design" in gap.issue
    assert report.risk_profile.outcome == "health_source"


# --- review fixes: the profile reaches every path -----------------------------------------


def test_the_configured_profile_reads_the_config_when_the_variable_is_unset(monkeypatch):
    monkeypatch.delenv(profile.APPETITE_VARIABLE, raising=False)

    resolved = profile.configured_profile({"governance": {"appetite": "exploratory"}})

    assert resolved.appetite == "exploratory"
    assert profile.configured_profile({}).appetite == "balanced"


def test_reconcile_holds_column_decisions_to_the_supplied_profile(governed_use_case):
    from delivery.governance.quarantine import reconcile

    governed_use_case["source_columns"].append(
        {"table_name": "students", "column_name": "diagnosis_code"}
    )
    intake = UseCaseIntake.model_validate(governed_use_case)
    health = profile.resolve_profile(answers=HEALTH)

    opened = [item for item in reconcile(intake, [], TODAY, profile=health) if item.is_open]
    assert "students.diagnosis_code" in {item.label for item in opened}

    # And without the profile the same column is only redacted, so no record opens for it.
    labels = {item.label for item in reconcile(intake, [], TODAY) if item.is_open}
    assert "students.diagnosis_code" not in labels


def test_a_bad_outcome_fails_the_first_resolve_even_when_no_project_selects_it():
    data = _tree()
    data["outcomes"]["high"]["overlay"] = {"mask_default": {"EMAIL": "KEEP"}}
    bad_tree = tree.parse_tree(data, "t.yaml")
    original = profile._tree_for
    profile._tree_for = lambda pack_id, tree_id: bad_tree  # type: ignore[assignment]
    profile._pack_validated.cache_clear()
    try:
        with pytest.raises(profile.ProfileError, match="outcome high of tree t: KEEP"):
            profile.resolve_profile(appetite="balanced")  # no answers: the tree is not walked
    finally:
        profile._tree_for = original  # type: ignore[assignment]
        profile._pack_validated.cache_clear()


# --- explaining a profile (D5) -----------------------------------------------------------------


def _changes(resolved: RiskProfile) -> dict[str, tuple[str, str]]:
    return {c.setting: (c.default, c.applied) for c in profile.explain_profile(resolved).changes}


def test_the_balanced_profile_with_no_answers_changes_nothing():
    about = profile.explain_profile(profile.resolve_profile(appetite="balanced"))

    assert (about.pack_label, about.pack_version, about.appetite) == ("Education", 3, "balanced")
    assert about.changes == [] and about.path == [] and about.complete
    assert about.outcome_label == ""


def test_an_outcome_is_explained_as_the_path_and_what_it_changed():
    resolved = profile.resolve_profile(appetite="balanced", answers=EXTERNAL)
    about = profile.explain_profile(resolved)

    assert about.outcome_label == "Identifiable data or results leaving the university"
    assert [(a.node, a.answer) for a in about.path] == [
        ("identifiable", "Yes"),
        ("leaves_university", "Yes"),
    ]
    assert about.path[0].question.startswith("Can a person in this data be identified")
    changes = _changes(resolved)
    assert changes["Days a Sandbox project lives"] == ("90", "60")
    assert changes["Record the data classification level"] == (
        "worth doing",
        "needed before promotion",
    )
    assert changes["Default for an undecided email address column"] == (
        "one-way hashed",
        "replaced with a fixed marker",
    )
    assert about.pending_question is None


def test_an_appetite_change_is_explained_against_the_pack_defaults():
    changes = _changes(profile.resolve_profile(appetite="conservative"))

    assert changes["Days to acknowledge a quarantined column"] == ("3", "1")
    assert changes["Days to decide on a quarantined column"] == ("14", "7")
    assert changes["A likely education record column may be kept in clear"] == ("yes", "no")
    assert changes["Default for an undecided likely education record column"] == (
        "replaced with a fixed marker",
        "left out of the design",
    )
    assert "Record a decision for each restricted column" not in changes  # already a blocker


def test_the_path_shows_the_label_the_person_picked_not_the_stored_value():
    resolved = profile.resolve_profile(
        appetite="balanced", answers={"identifiable": "Yes", "leaves_university": "Unsure"}
    )

    about = profile.explain_profile(resolved)

    assert [(a.answer, a.value) for a in about.path] == [("Yes", "Yes"), ("Not sure yet", "Unsure")]
    assert about.outcome_label == "Identifiable data or results leaving the university"


def test_an_incomplete_walk_names_the_next_question():
    about = profile.explain_profile(
        profile.resolve_profile(appetite="balanced", answers={"identifiable": "Yes"})
    )

    assert about.complete is False
    assert about.pending_question.startswith("Will the data, or results that could identify")
    assert [a.answer for a in about.path] == ["Yes"]
    assert about.changes == []
