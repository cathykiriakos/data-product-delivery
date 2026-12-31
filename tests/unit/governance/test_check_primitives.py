"""Check primitives: a policy file declares most checks as data.

The behavior of every shipped check is pinned by ``test_policy.py``, which did
not change when the checks became primitives. This file covers the machinery:
each kind on its own, the paths, the conditions, and what fails at load.
"""

from __future__ import annotations

import copy
from datetime import date

import pytest

from delivery.contracts import UseCaseIntake
from delivery.contracts.governance import Governance
from delivery.governance import evaluate as policy
from delivery.governance import policy as policy_module
from delivery.governance.checks import KINDS, PYTHON_CHECKS, CheckError, compile_checks
from delivery.governance.checks.paths import (
    PathError,
    is_missing,
    plain,
    resolve,
    validate_path,
)
from delivery.governance.checks.primitives import build

TODAY = date(2026, 12, 14)


def _rule(check: dict, rule_id: str = "sample") -> dict:
    return {
        "id": rule_id,
        "group": "data_design",
        "severity": "advisory",
        "title": "Sample",
        "guidance": "Sample guidance.",
        "check": check,
    }


def _policy(*checks: dict) -> dict:
    return {"version": 99, "checks": [_rule(check, f"rule_{i}") for i, check in enumerate(checks)]}


def _issues(check: dict, use_case: dict, today: date = TODAY) -> list[str]:
    primitive = build(check)
    return primitive(UseCaseIntake.model_validate(use_case), today)


# --- the shipped policy ------------------------------------------------------------------


def test_thirteen_checks_are_primitives_and_five_still_need_python():
    rules = policy.load_policy()["checks"]

    assert sum("check" in rule for rule in rules) == 13
    assert sorted(PYTHON_CHECKS) == [
        "foreign_keys_documented",
        "human_subjects_answered",
        "irb_determination_recorded",
        "primary_keys_defined",
        "source_files_documented",
    ]


def test_every_kind_the_module_offers_is_used_by_a_shipped_policy(activate_pack):
    used: set[str] = set()
    for pack_id in ("education", "legal"):
        activate_pack(pack_id)
        rules = policy.load_policy()["checks"]
        used |= {rule["check"]["kind"] for rule in rules if "check" in rule}

    assert used == set(KINDS)


def test_every_python_check_says_why_it_is_python():
    for check in PYTHON_CHECKS.values():
        assert check.__doc__ and len(check.__doc__.strip()) > 20, check.__name__


# --- paths ----------------------------------------------------------------------------------


def test_validate_path_walks_optional_blocks_and_lists():
    assert validate_path(UseCaseIntake, "governance.requestor.access_end_date") is not None
    assert validate_path(UseCaseIntake, "governance.agreements[].expiry") is not None
    assert validate_path(UseCaseIntake, "governance.owner") is not None


@pytest.mark.parametrize(
    ("path", "fragment"),
    [
        ("governance.requestor.irb_expires", "has no field 'irb_expires'"),
        ("governance.domain_facts.irb_expires", "'irb_expires' is not a fact of this pack"),
        ("governance.domain_facts.irb_expiry[]", "is a fact, so .* does not apply"),
        ("governance.agreements.expiry", "read from a value with no named fields"),
        ("governance.owner[].name", "'owner' is not a list"),
        ("governance..owner", "not a dotted field path"),
        ("", "not a dotted field path"),
    ],
)
def test_a_wrong_path_names_what_is_wrong(path, fragment):
    with pytest.raises(PathError, match=fragment):
        validate_path(UseCaseIntake, path)


def test_resolve_gives_none_through_an_absent_optional_block(minimal_use_case):
    intake = UseCaseIntake.model_validate(minimal_use_case)

    assert resolve(intake, "governance.requestor.access_end_date") == [(None, None)]


def test_resolve_gives_one_pair_per_list_element(governed_use_case):
    governed_use_case["governance"]["agreements"].append({"reference": "B"})
    intake = UseCaseIntake.model_validate(governed_use_case)

    pairs = resolve(intake, "governance.agreements[].expiry")

    assert [item.reference for item, _ in pairs] == ["DUA-2026-014", "B"]
    assert [plain(value) for _, value in pairs] == ["2027-08-31", None]


def test_plain_and_missing():
    assert plain(Governance().tier) == "sandbox"
    assert plain(date(2026, 1, 2)) == "2026-01-02"
    assert is_missing(None) and is_missing("  ") and is_missing([]) and is_missing({})
    assert not is_missing(0) and not is_missing(False) and not is_missing("x")


# --- each kind --------------------------------------------------------------------------------


def test_fact_answered_says_missing_or_unsure(governed_use_case):
    check = {
        "kind": "fact_answered",
        "path": "governance.domain_facts.from_covered_component",
        "missing": "nothing recorded",
        "unsure": "marked unsure",
    }
    facts = governed_use_case["governance"]["domain_facts"]
    facts["from_covered_component"] = "unsure"
    assert _issues(check, governed_use_case) == ["marked unsure"]

    facts["from_covered_component"] = "yes"
    assert _issues(check, governed_use_case) == []

    del governed_use_case["governance"]["classification"]
    check = {"kind": "fact_answered", "path": "governance.classification", "missing": "none"}
    assert _issues(check, governed_use_case) == ["none"]


def test_fact_answered_needs_something_to_say():
    with pytest.raises(Exception, match="needs `missing`, `unsure` or both"):
        build({"kind": "fact_answered", "path": "governance.classification"})


def test_fact_answered_with_basis_reports_each_missing_requirement(governed_use_case):
    check = {
        "kind": "fact_answered_with_basis",
        "path": "governance.domain_facts.contains_education_records",
        "unsure": "unsure",
        "requires": [
            {"path": "governance.domain_facts.education_records_basis", "missing": "no basis"},
            {
                "path": "governance.domain_facts.education_records_confirmed_by",
                "missing": "nobody",
            },
        ],
    }
    governance = governed_use_case["governance"]["domain_facts"]
    del governance["education_records_basis"]
    del governance["education_records_confirmed_by"]
    assert _issues(check, governed_use_case) == ["no basis", "nobody"]

    governance["contains_education_records"] = "no"
    assert _issues(check, governed_use_case) == []

    governance["contains_education_records"] = "unsure"
    assert _issues(check, governed_use_case) == ["unsure"]


def test_fact_one_of_says_otherwise_only_for_a_recorded_answer_outside_the_set(
    governed_use_case,
):
    check = {
        "kind": "fact_one_of",
        "path": "governance.domain_facts.contains_education_records",
        "in": ["no"],
        "otherwise": "recorded as {value_label}",
    }
    facts = governed_use_case["governance"]["domain_facts"]
    facts["contains_education_records"] = "yes"
    assert _issues(check, governed_use_case) == ["recorded as yes"]

    facts["contains_education_records"] = "no"
    assert _issues(check, governed_use_case) == []

    facts["contains_education_records"] = "unsure"  # fact_answered's business, not this one's
    assert _issues(check, governed_use_case) == []

    del facts["contains_education_records"]
    assert _issues(check, governed_use_case) == []


def test_fact_one_of_rejects_an_answer_the_fact_can_never_hold():
    with pytest.raises(Exception, match="can never hold"):
        build(
            {
                "kind": "fact_one_of",
                "path": "governance.domain_facts.contains_education_records",
                "in": ["maybe"],
                "otherwise": "x",
            }
        )


def test_date_not_passed_over_a_list_offers_the_item(governed_use_case):
    check = {
        "kind": "date_not_passed",
        "path": "governance.agreements[].expiry",
        "passed": "{item.reference} ended {date}",
    }
    governed_use_case["governance"]["agreements"] = [
        {"reference": "A", "expiry": "2026-01-01"},
        {"reference": "B"},
        {"reference": "C", "expiry": TODAY.isoformat()},
    ]

    assert _issues(check, governed_use_case) == ["A ended 2026-01-01"]


def test_date_not_passed_rejects_a_field_that_is_not_a_date():
    with pytest.raises(Exception, match="is not a date field"):
        build({"kind": "date_not_passed", "path": "governance.owner", "passed": "x"})


def test_person_named_uses_the_condition_label(governed_use_case):
    check = {
        "kind": "person_named",
        "path": "governance.deidentification_determined_by",
        "when": {"path": "governance.deidentification_level", "in": ["deidentified"]},
        "missing": "recorded as {condition_label}, nobody named",
    }
    governed_use_case["governance"]["deidentification_level"] = "deidentified"
    assert _issues(check, governed_use_case) == ["recorded as deidentified, nobody named"]

    governed_use_case["governance"]["deidentification_level"] = "coded"
    assert _issues(check, governed_use_case) == []


def test_named_individual_not_group_offers_the_person(governed_use_case):
    check = {
        "kind": "named_individual_not_group",
        "path": "governance.owner",
        "missing": "nobody",
        "group": "{value.name} is a group",
    }
    governed_use_case["governance"]["owner"] = {"name": "IR Office", "email": "ir-office@x.edu"}
    assert _issues(check, governed_use_case) == ["IR Office is a group"]

    del governed_use_case["governance"]["owner"]
    assert _issues(check, governed_use_case) == ["nobody"]


def test_named_individual_not_group_needs_a_person_field():
    with pytest.raises(Exception, match="is not a person field"):
        build(
            {
                "kind": "named_individual_not_group",
                "path": "governance.classification",
                "missing": "x",
                "group": "y",
            }
        )


def test_column_decisions_complete_scopes(governed_use_case):
    restricted = {
        "kind": "column_decisions_complete",
        "scope": "restricted",
        "message": "{table}.{column}: {action}{problem_note}",
        "action_labels": {"REMOVE": "removed", "default": "masked"},
    }
    other = {"kind": "column_decisions_complete", "scope": "not_restricted", "message": "{column}"}
    columns = governed_use_case["source_columns"]
    gpa = next(c for c in columns if c["column_name"] == "cumulative_gpa")
    del gpa["masking_strategy"]
    columns.append({"table_name": "students", "column_name": "ssn"})
    next(c for c in columns if c["column_name"] == "email")["masking_strategy"] = "KEEP"

    assert _issues(restricted, governed_use_case) == [
        "students.cumulative_gpa: masked",
        "students.ssn: removed",
    ]
    assert _issues(other, governed_use_case) == ["email"]


def test_columns_consistent_with_fact_lists_at_most_five(governed_use_case):
    check = {
        "kind": "columns_consistent_with_fact",
        "when": {"path": "governance.domain_facts.contains_education_records", "equals": "no"},
        "codes": ["EDUCATION_RECORD", "STUDENT_ID"],
        "message": "{count}: {columns}",
    }
    governed_use_case["governance"]["domain_facts"]["contains_education_records"] = "no"
    for i in range(6):
        governed_use_case["source_columns"].append(
            {"table_name": "students", "column_name": f"gpa_term_{i}"}
        )

    [issue] = _issues(check, governed_use_case)

    assert issue.endswith(" and others")
    assert issue.count(",") == 4


def test_list_nonempty(governed_use_case):
    check = {"kind": "list_nonempty", "path": "data_quality_rules", "missing": "no rules"}
    assert _issues(check, governed_use_case) == []

    governed_use_case["data_quality_rules"] = []
    assert _issues(check, governed_use_case) == ["no rules"]

    with pytest.raises(Exception, match="is not a list field"):
        build({"kind": "list_nonempty", "path": "governance.owner", "missing": "x"})


# --- conditions ------------------------------------------------------------------------------


def test_when_needs_exactly_one_comparison():
    base = {"kind": "fact_answered", "path": "governance.classification", "missing": "x"}
    with pytest.raises(Exception, match="exactly one of `equals` or `in`"):
        build({**base, "when": {"path": "governance.tier"}})
    with pytest.raises(Exception, match="exactly one of `equals` or `in`"):
        build({**base, "when": {"path": "governance.tier", "equals": "a", "in": ["a"]}})


def test_when_path_is_validated_too():
    base = {"kind": "fact_answered", "path": "governance.classification", "missing": "x"}
    with pytest.raises(Exception, match="has no field 'tire'"):
        build({**base, "when": {"path": "governance.tire", "equals": "sandbox"}})


# --- what fails at load -----------------------------------------------------------------------


def test_an_unknown_kind_fails_at_load_with_the_rule_named():
    with pytest.raises(CheckError, match="check 'rule_0': unknown check kind 'fact_present'"):
        compile_checks(_policy({"kind": "fact_present", "path": "governance.owner"}))


def test_an_unknown_key_fails_at_load():
    with pytest.raises(CheckError, match="Extra inputs are not permitted"):
        compile_checks(
            _policy(
                {
                    "kind": "list_nonempty",
                    "path": "data_quality_rules",
                    "missing": "x",
                    "severity": "advisory",
                }
            )
        )


def test_an_unknown_field_path_fails_at_load():
    with pytest.raises(CheckError, match="Governance has no field 'owners'"):
        compile_checks(
            _policy(
                {
                    "kind": "named_individual_not_group",
                    "path": "governance.owners",
                    "missing": "x",
                    "group": "y",
                }
            )
        )


def test_a_rule_with_no_check_block_and_no_python_check_fails_at_load():
    rule = _rule({}, "nobody_wrote_this")
    del rule["check"]

    with pytest.raises(CheckError, match="no `check` block and no Python check"):
        compile_checks({"version": 1, "checks": [rule]})


def test_a_duplicate_id_fails_at_load():
    shipped = copy.deepcopy(policy.load_policy())
    shipped["checks"].append(copy.deepcopy(shipped["checks"][0]))

    with pytest.raises(CheckError, match="listed twice"):
        compile_checks(shipped)


def test_a_bad_policy_file_fails_when_loaded_not_when_evaluated(tmp_path, monkeypatch):
    import yaml

    broken = copy.deepcopy(policy.load_policy())
    broken["checks"][0]["check"] = {"kind": "no_such_kind"}
    path = tmp_path / "policy.yaml"
    path.write_text(yaml.safe_dump(broken), encoding="utf-8")
    monkeypatch.setenv(policy.POLICY_FILE_VARIABLE, str(path))

    with pytest.raises(CheckError, match="no_such_kind"):
        policy_module._policy_of.__wrapped__("education")


# --- a pack can change wording without Python ----------------------------------------------------


def test_wording_comes_from_the_policy_file(governed_use_case):
    reworded = copy.deepcopy(policy.load_policy())
    for rule in reworded["checks"]:
        if rule["id"] == "classification_recorded":
            rule["check"]["missing"] = "Please record the classification level."
    del governed_use_case["governance"]["classification"]

    report = policy.evaluate(governed_use_case, TODAY, reworded)

    assert [gap.issue for gap in report.gaps] == ["Please record the classification level."]


# --- values the field can never hold --------------------------------------------------------------


def test_a_when_value_the_field_cannot_hold_fails_at_load():
    with pytest.raises(Exception, match="can never hold. Allowed: approved_with_expiry"):
        build(
            {
                "kind": "date_not_passed",
                "path": "governance.domain_facts.irb_expiry",
                "when": {
                    "path": "governance.domain_facts.irb_determination",
                    "equals": "approved_with_expry",
                },
                "passed": "x",
            }
        )


def test_a_code_the_pack_does_not_define_fails_at_load():
    with pytest.raises(Exception, match="not sensitivity types of the active pack"):
        build(
            {
                "kind": "columns_consistent_with_fact",
                "codes": ["EDUCATION_RECOR"],
                "message": "x",
            }
        )


def test_a_kind_that_is_not_text_is_a_check_error_naming_the_rule():
    with pytest.raises(CheckError, match="check 'rule_0': unknown check kind \\['fact_answered'"):
        compile_checks(_policy({"kind": ["fact_answered"]}))


def test_the_shipped_checks_are_compiled_once():
    from delivery.governance.policy import shipped_checks

    assert shipped_checks() is shipped_checks()


def test_a_condition_may_compare_an_optional_field_with_null():
    """An unanswered classification is a state a pack may want to check for."""
    block = {
        "kind": "list_nonempty",
        "path": "governance.agreements",
        "when": {"path": "governance.classification", "in": [None]},
        "missing": "Agreements are missing.",
    }

    build(block).check_contract(UseCaseIntake)  # does not raise
