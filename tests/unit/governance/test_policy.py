"""The promotion policy: what advises, what blocks, and what is rejected at intake."""

from __future__ import annotations

import copy
from datetime import date

import pytest
import yaml
from pydantic import ValidationError

from delivery.contracts import GapReport, UseCaseIntake
from delivery.contracts.governance import Severity, Tier
from delivery.governance import evaluate as policy
from delivery.governance import policy as policy_module
from delivery.governance.tiers import sandbox_expiry

TODAY = date(2026, 12, 14)


def _facts(use_case: dict) -> dict:
    return use_case["governance"]["domain_facts"]


# Clearing the IRB facts, the way replacing the whole ethics block did before D4.
_ETHICS_RESET = dict.fromkeys(
    (
        "human_subjects_determined_by",
        "human_subjects_determined_on",
        "irb_protocol",
        "irb_determination",
        "reviewing_irb",
        "irb_expiry",
    )
)


def _report(use_case: dict, today: date = TODAY) -> GapReport:
    return policy.evaluate(use_case, today)


def _checks(report: GapReport, severity: Severity | None = None) -> list[str]:
    return [gap.check for gap in report.gaps if severity is None or gap.severity is severity]


def _blocking(report: GapReport) -> list[str]:
    return _checks(report, Severity.BLOCKS_PROMOTION)


def _advisory(report: GapReport) -> list[str]:
    return _checks(report, Severity.ADVISORY)


# --- the baseline ---------------------------------------------------------------


def test_fully_governed_use_case_has_no_gaps(governed_use_case):
    report = _report(governed_use_case)

    assert report.gaps == []
    assert report.ready_for_promotion is True
    assert report.tier is Tier.SANDBOX
    assert report.evaluated_on == TODAY


def test_bare_use_case_is_valid_and_only_advised(minimal_use_case):
    # Nothing blocks a prototype: an intake with no governance block still validates.
    intake = UseCaseIntake.model_validate(minimal_use_case)
    report = _report(minimal_use_case)

    assert intake.governance.tier is Tier.SANDBOX
    assert report.ready_for_promotion is False
    assert _blocking(report) == [
        "owner_named",
        "human_subjects_answered",
        "education_records_answered",
    ]


def test_no_keys_and_no_quality_rules_is_ready_with_two_advisory_gaps(governed_use_case):
    for column in governed_use_case["source_columns"]:
        column.pop("is_primary_key", None)
    governed_use_case["data_quality_rules"] = []

    report = _report(governed_use_case)

    assert report.ready_for_promotion is True
    assert _blocking(report) == []
    assert _advisory(report) == ["primary_keys_defined", "quality_rule_present"]
    assert "students, enrollments, survey_responses" in report.gaps[0].issue


# --- IRB ---------------------------------------------------------------------------


def test_human_subjects_data_without_a_determination_blocks(governed_use_case):
    _facts(governed_use_case).update(_ETHICS_RESET, human_subjects="yes")

    report = _report(governed_use_case)

    assert _blocking(report) == ["irb_determination_recorded"]
    assert "IRB" in report.blocking[0].guidance
    assert report.ready_for_promotion is False


def test_expired_irb_approval_blocks(governed_use_case):
    _facts(governed_use_case)["irb_expiry"] = "2026-11-30"

    report = _report(governed_use_case)

    assert _blocking(report) == ["irb_current"]
    assert report.blocking[0].issue == (
        "The IRB expiration date you recorded (2026-11-30) has passed."
    )
    assert "has to stop" in report.blocking[0].guidance


def test_irb_approval_expiring_today_is_still_current(governed_use_case):
    _facts(governed_use_case)["irb_expiry"] = TODAY.isoformat()

    assert _report(governed_use_case).ready_for_promotion is True


def test_approval_with_expiry_and_no_date_recorded_blocks(governed_use_case):
    del _facts(governed_use_case)["irb_expiry"]

    assert _blocking(_report(governed_use_case)) == ["irb_current"]


@pytest.mark.parametrize("determination", ["exempt", "approved_no_continuing_review"])
def test_determination_without_an_expiry_passes(governed_use_case, determination):
    ethics = _facts(governed_use_case)
    ethics["irb_determination"] = determination
    del ethics["irb_expiry"]

    report = _report(governed_use_case)

    assert report.gaps == []


def test_exempt_determination_ignores_a_stale_date(governed_use_case):
    ethics = _facts(governed_use_case)
    ethics.update(irb_determination="exempt", irb_expiry="2020-01-01")

    assert _report(governed_use_case).ready_for_promotion is True


def test_unsure_human_subjects_answer_blocks_promotion_and_points_to_the_irb(governed_use_case):
    _facts(governed_use_case).update(_ETHICS_RESET, human_subjects="unsure")

    report = _report(governed_use_case)

    assert _blocking(report) == ["human_subjects_answered"]
    assert "ask the IRB office" in report.blocking[0].guidance


def test_no_human_subjects_needs_no_irb_record_once_someone_is_named(governed_use_case):
    _facts(governed_use_case).update(
        _ETHICS_RESET,
        human_subjects="no",
        human_subjects_determined_by="IRB office, J. Park",
        human_subjects_determined_on="2026-11-02",
    )

    assert _report(governed_use_case).gaps == []


def test_a_self_answered_no_for_data_about_people_blocks(governed_use_case):
    _facts(governed_use_case).update(_ETHICS_RESET, human_subjects="no")

    report = _report(governed_use_case)

    assert _blocking(report) == ["human_subjects_answered"]
    assert "did not record who told you so" in report.blocking[0].issue


def test_a_no_for_data_that_is_not_about_people_needs_no_name(minimal_use_case):
    minimal_use_case["governance"] = {"domain_facts": {"human_subjects": "no"}}

    assert "human_subjects_answered" not in _checks(_report(minimal_use_case))


def test_determination_without_a_number_blocks(governed_use_case):
    del _facts(governed_use_case)["irb_protocol"]

    report = _report(governed_use_case)

    assert _blocking(report) == ["irb_determination_recorded"]
    assert "without a protocol or determination number" in report.blocking[0].issue


def test_pending_irb_submission_blocks(governed_use_case):
    _facts(governed_use_case).update(irb_determination="pending")

    report = _report(governed_use_case)

    assert _blocking(report) == ["irb_determination_recorded"]
    assert "pending" in report.blocking[0].issue


def test_review_by_another_institution_needs_its_name(governed_use_case):
    ethics = _facts(governed_use_case)
    ethics.update(irb_determination="relied_on_external_irb")
    del ethics["irb_expiry"]

    assert _blocking(_report(governed_use_case)) == ["irb_determination_recorded"]

    ethics["reviewing_irb"] = "Northwestern University IRB"
    assert _report(governed_use_case).gaps == []


def test_yes_with_a_not_human_subjects_decision_is_a_contradiction(governed_use_case):
    ethics = _facts(governed_use_case)
    ethics.update(irb_determination="not_human_subjects_research")
    del ethics["irb_expiry"]

    report = _report(governed_use_case)

    assert _blocking(report) == ["irb_determination_recorded"]
    assert "Change one of them" in report.blocking[0].issue


# --- agreements ----------------------------------------------------------------------


def test_expired_data_use_agreement_blocks(governed_use_case):
    governed_use_case["governance"]["agreements"][0]["expiry"] = "2026-06-30"

    report = _report(governed_use_case)

    assert _blocking(report) == ["agreements_current"]
    assert "agreement 'DUA-2026-014' (2026-06-30) has passed" in report.blocking[0].issue


def test_each_expired_agreement_is_its_own_gap(governed_use_case):
    governed_use_case["governance"]["agreements"] = [
        {"reference": "A", "expiry": "2026-01-01"},
        {"reference": "B", "expiry": "2026-02-01"},
        {"reference": "C", "expiry": "2030-01-01"},
        {"reference": "D"},
    ]

    assert _blocking(_report(governed_use_case)) == ["agreements_current", "agreements_current"]


# --- ownership -----------------------------------------------------------------------


def test_missing_owner_blocks(governed_use_case):
    del governed_use_case["governance"]["owner"]

    assert _blocking(_report(governed_use_case)) == ["owner_named"]


@pytest.mark.parametrize(
    "owner",
    [
        {"name": "IR Office", "email": "ir-office@example.edu"},
        {"name": "Data Team", "email": "data.team@example.edu"},
        {"name": "Retention Lab", "email": "lab@example.edu", "is_group": True},
    ],
)
def test_group_mailbox_as_owner_blocks(governed_use_case, owner):
    governed_use_case["governance"]["owner"] = owner

    report = _report(governed_use_case)

    assert _blocking(report) == ["owner_named"]
    assert "not one person" in report.blocking[0].issue


def test_a_person_whose_address_contains_a_group_word_is_still_a_person(governed_use_case):
    # "datta" and "officer" hold the words "data" and "office" inside a longer name.
    governed_use_case["governance"]["owner"] = {"name": "R. Datta", "email": "rdatta@example.edu"}
    assert _report(governed_use_case).gaps == []

    governed_use_case["governance"]["owner"] = {"name": "J. Officer", "email": "j.officer@x.edu"}
    assert _report(governed_use_case).gaps == []


# --- sensitive columns ---------------------------------------------------------------


def _column(use_case: dict, name: str) -> dict:
    return next(c for c in use_case["source_columns"] if c["column_name"] == name)


def test_owner_marked_restricted_column_without_a_decision_blocks(governed_use_case):
    governed_use_case["source_columns"].append(
        {"table_name": "students", "column_name": "advising_notes", "sensitivity": "RESTRICTED"}
    )

    report = _report(governed_use_case)

    assert _blocking(report) == ["restricted_columns_decided"]
    assert report.blocking[0].issue == (
        "students.advising_notes looks restricted and has no recorded decision. "
        "Until then it is left out of the design."
    )


def test_owner_marked_restricted_column_with_a_strategy_passes(governed_use_case):
    governed_use_case["source_columns"].append(
        {
            "table_name": "students",
            "column_name": "advising_notes",
            "sensitivity": "RESTRICTED",
            "masking_strategy": "REDACT",
        }
    )

    assert _report(governed_use_case).gaps == []


def test_a_default_masking_nobody_chose_blocks_promotion(governed_use_case):
    # The name suggests an education record. The default redaction protects
    # the artifact, and it is not a decision.
    del _column(governed_use_case, "cumulative_gpa")["masking_strategy"]

    report = _report(governed_use_case)

    assert _blocking(report) == ["restricted_columns_decided"]
    assert "masked by default" in report.blocking[0].issue


def test_keeping_a_restricted_column_needs_a_name_and_a_reason(governed_use_case):
    gpa = _column(governed_use_case, "cumulative_gpa")
    gpa["masking_strategy"] = "KEEP"

    report = _report(governed_use_case)
    assert _blocking(report) == ["restricted_columns_decided"]
    assert "needs a name and a reason" in report.blocking[0].issue

    gpa.update(decision_by="Registrar, A. Novak", decision_reason="The outcome under study")
    assert _report(governed_use_case).gaps == []


def test_a_government_id_cannot_be_hashed_or_shortened(governed_use_case):
    governed_use_case["source_columns"].append(
        {"table_name": "students", "column_name": "ssn", "masking_strategy": "LAST4"}
    )

    report = _report(governed_use_case)

    assert _blocking(report) == ["restricted_columns_decided"]
    assert "cannot be hashed or shortened" in report.blocking[0].issue
    assert "left out of the design" in report.blocking[0].issue


def test_an_incomplete_decision_on_a_confidential_column_is_advisory(governed_use_case):
    _column(governed_use_case, "email")["masking_strategy"] = "KEEP"

    report = _report(governed_use_case)

    assert _advisory(report) == ["column_decisions_complete"]
    assert report.ready_for_promotion is True


# --- education records and health sources ----------------------------------------------


def test_unsure_about_education_records_blocks_promotion(governed_use_case):
    _facts(governed_use_case)["contains_education_records"] = "unsure"

    report = _report(governed_use_case)

    assert _blocking(report) == ["education_records_answered"]
    assert "FERPA" in report.blocking[0].guidance


def test_unsure_about_education_records_blocks_whatever_the_columns_are_called(minimal_use_case):
    assert "education_records_answered" in _blocking(_report(minimal_use_case))


def test_education_records_need_a_basis_and_who_confirmed_it(governed_use_case):
    del _facts(governed_use_case)["education_records_basis"]
    del _facts(governed_use_case)["education_records_confirmed_by"]

    report = _report(governed_use_case)

    assert _blocking(report) == ["education_records_answered", "education_records_answered"]


def test_no_education_records_with_matching_column_names_is_advised(governed_use_case):
    _facts(governed_use_case)["contains_education_records"] = "no"

    report = _report(governed_use_case)

    assert _advisory(report) == ["education_record_names_checked"]
    assert "students.cumulative_gpa" in report.gaps[0].issue
    assert report.ready_for_promotion is True


def test_unsure_about_a_health_source_is_advisory(governed_use_case):
    _facts(governed_use_case)["from_covered_component"] = "unsure"

    report = _report(governed_use_case)

    assert _advisory(report) == ["health_source_answered"]
    assert "HIPAA" in report.gaps[0].guidance


@pytest.mark.parametrize("level", ["deidentified", "limited_data_set"])
def test_a_self_declared_deidentification_level_blocks(governed_use_case, level):
    governance = governed_use_case["governance"]
    governance["deidentification_level"] = level

    assert _blocking(_report(governed_use_case)) == ["deidentification_confirmed"]

    governance["deidentification_determined_by"] = "Privacy office, R. Mehta"
    assert _report(governed_use_case).gaps == []


def test_missing_classification_is_advisory(governed_use_case):
    del governed_use_case["governance"]["classification"]

    assert _advisory(_report(governed_use_case)) == ["classification_recorded"]


# --- intake rejections ---------------------------------------------------------------


def test_student_fellow_without_a_sponsor_blocks_promotion(governed_use_case):
    """Before D4 the contract refused the intake. Now the prototype proceeds and promotion waits."""
    del _facts(governed_use_case)["sponsoring_faculty"]

    report = _report(governed_use_case)

    assert _blocking(report) == ["fellow_names_sponsor"]
    [gap] = report.gaps
    assert gap.issue.startswith("The requester is a student fellow and no sponsoring faculty")


def test_unknown_requestor_role_is_rejected_at_intake(governed_use_case):
    _facts(governed_use_case)["requestor_role"] = "approver"

    with pytest.raises(ValidationError) as error:
        UseCaseIntake.model_validate(governed_use_case)

    assert "Your role: 'approver' is not one of the options" in str(error.value)


def test_an_unknown_fact_is_rejected_at_intake(governed_use_case):
    _facts(governed_use_case)["approver"] = "someone"

    with pytest.raises(ValidationError, match="'approver' is not a fact of this pack"):
        UseCaseIntake.model_validate(governed_use_case)


def test_pi_needs_no_sponsor(governed_use_case):
    governed_use_case["governance"]["requestor"] = {"name": "Dana Reyes"}
    _facts(governed_use_case).update(requestor_role="pi", sponsoring_faculty=None)

    assert _report(governed_use_case).gaps == []


def test_an_intake_written_before_d4_loads_with_its_facts_moved(governed_use_case):
    governance = governed_use_case["governance"]
    facts = governance.pop("domain_facts")
    governance.pop("domain")
    governance["requestor"].update(role=facts["requestor_role"], sponsoring_faculty="Prof. X")
    governance.update(
        contains_education_records="yes",
        education_records_basis="studies_exception",
        education_records_confirmed_by="Office of the Registrar",
        from_covered_component="no",
        ethics={
            "human_subjects": "yes",
            "irb_protocol": "IRB24-0917",
            "irb_determination": "approved_with_expiry",
            "irb_expiry": "2027-09-30",
        },
    )

    intake = UseCaseIntake.model_validate(governed_use_case)

    assert intake.governance.domain == "education"
    assert intake.governance.fact("sponsoring_faculty") == "Prof. X"
    assert intake.governance.fact("irb_expiry") == date(2027, 9, 30)
    assert intake.governance.requestor.name == "Mina Okafor"
    assert _report(governed_use_case).gaps == []
    assert governance["ethics"]["irb_protocol"] == "IRB24-0917"  # the caller's data is untouched


def test_fellow_without_an_access_end_date_is_advisory(governed_use_case):
    del governed_use_case["governance"]["requestor"]["access_end_date"]

    assert _advisory(_report(governed_use_case)) == ["fellow_access_end_date"]


def test_unknown_governance_field_is_rejected(governed_use_case):
    governed_use_case["governance"]["approver"] = "someone"

    with pytest.raises(ValidationError):
        UseCaseIntake.model_validate(governed_use_case)


# --- the policy file -----------------------------------------------------------------


def test_every_policy_check_is_a_primitive_or_a_registered_python_check():
    rules = policy.load_policy()["checks"]
    listed = [rule["id"] for rule in rules]
    in_python = {rule["id"] for rule in rules if "check" not in rule}

    assert len(listed) == len(set(listed))
    assert len(policy.compile_checks(policy.load_policy())) == len(listed)
    # No Python check is dead, and no rule without a `check` block lacks one.
    assert in_python == set(policy.PYTHON_CHECKS)


def test_policy_blocks_only_the_agreed_checks():
    blocking = {
        rule["id"]
        for rule in policy.load_policy()["checks"]
        if rule["severity"] == "blocks_promotion"
    }

    assert blocking == {
        "owner_named",
        "human_subjects_answered",
        "irb_determination_recorded",
        "irb_current",
        "agreements_current",
        "education_records_answered",
        "restricted_columns_decided",
        "deidentification_confirmed",
        "fellow_names_sponsor",
    }


def test_design_checks_are_grouped_apart_from_ethics_and_privacy(minimal_use_case):
    groups = {gap.check: gap.group.value for gap in _report(minimal_use_case).gaps}

    assert groups["primary_keys_defined"] == "data_design"
    assert groups["quality_rule_present"] == "data_design"
    assert groups["owner_named"] == "ethics_and_privacy"


def test_guidance_never_says_the_platform_cleared_or_approved_anything():
    text = yaml.safe_dump(policy.load_policy()).lower()

    for phrase in ("cleared", "shareable", "compliant", "certified"):
        assert phrase not in text


def test_policy_has_no_approver_or_sign_off_check():
    text = yaml.safe_dump(policy.load_policy()).lower()

    for word in ("approver", "sign-off", "signoff", "override", "committee"):
        assert word not in text


def test_severity_comes_from_the_policy_not_the_code(governed_use_case):
    del governed_use_case["governance"]["classification"]
    stricter = copy.deepcopy(policy.load_policy())
    for rule in stricter["checks"]:
        if rule["id"] == "classification_recorded":
            rule["severity"] = "blocks_promotion"

    report = policy.evaluate(governed_use_case, TODAY, stricter)

    assert _blocking(report) == ["classification_recorded"]
    assert report.ready_for_promotion is False


def test_every_gap_carries_guidance(minimal_use_case):
    report = _report(minimal_use_case)

    assert report.gaps
    assert all(gap.guidance and gap.title and gap.issue for gap in report.gaps)


def test_report_round_trips_through_its_contract(minimal_use_case):
    report = _report(minimal_use_case)

    assert GapReport.model_validate_json(report.model_dump_json()) == report


def test_sandbox_expires_ninety_days_after_submission():
    assert sandbox_expiry(date(2026, 12, 1)) == date(2027, 3, 1)


def test_a_policy_file_named_in_the_environment_replaces_the_shipped_one(tmp_path, monkeypatch):
    changed = copy.deepcopy(policy.load_policy())
    changed["quarantine"]["resolve_within_days"] = 30
    path = tmp_path / "policy.yaml"
    path.write_text(yaml.safe_dump(changed), encoding="utf-8")
    monkeypatch.setenv(policy.POLICY_FILE_VARIABLE, str(path))

    loaded = policy_module._policy_of.__wrapped__("education")

    assert loaded["quarantine"]["resolve_within_days"] == 30
    assert loaded["checks"] == policy.load_policy()["checks"]
