"""The promotion policy: what advises, what blocks, and what is rejected at intake."""

from __future__ import annotations

import copy
from datetime import date

import pytest
import yaml
from pydantic import ValidationError

from nidata.contracts import GapReport, UseCaseIntake
from nidata.contracts.governance import Severity, Tier
from nidata.governance import evaluate as policy
from nidata.governance.tiers import sandbox_expiry

TODAY = date(2026, 12, 14)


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
    assert _blocking(report) == ["owner_named", "human_subjects_answered"]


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
    governed_use_case["governance"]["ethics"] = {"human_subjects": "yes"}

    report = _report(governed_use_case)

    assert _blocking(report) == ["irb_determination_recorded"]
    assert "IRB" in report.blocking[0].guidance
    assert report.ready_for_promotion is False


def test_expired_irb_approval_blocks(governed_use_case):
    governed_use_case["governance"]["ethics"]["irb_expiry"] = "2026-11-30"

    report = _report(governed_use_case)

    assert _blocking(report) == ["irb_current"]
    assert report.blocking[0].issue == "The IRB approval expired on 2026-11-30."


def test_irb_approval_expiring_today_is_still_current(governed_use_case):
    governed_use_case["governance"]["ethics"]["irb_expiry"] = TODAY.isoformat()

    assert _report(governed_use_case).ready_for_promotion is True


def test_approval_with_expiry_and_no_date_recorded_blocks(governed_use_case):
    del governed_use_case["governance"]["ethics"]["irb_expiry"]

    assert _blocking(_report(governed_use_case)) == ["irb_current"]


@pytest.mark.parametrize(
    "determination", ["exempt", "approved_no_continuing_review", "not_human_subjects_research"]
)
def test_determination_without_an_expiry_passes(governed_use_case, determination):
    ethics = governed_use_case["governance"]["ethics"]
    ethics["irb_determination"] = determination
    del ethics["irb_expiry"]

    report = _report(governed_use_case)

    assert report.gaps == []


def test_exempt_determination_ignores_a_stale_date(governed_use_case):
    ethics = governed_use_case["governance"]["ethics"]
    ethics.update(irb_determination="exempt", irb_expiry="2020-01-01")

    assert _report(governed_use_case).ready_for_promotion is True


def test_unsure_human_subjects_answer_blocks_promotion_and_points_to_the_irb(governed_use_case):
    governed_use_case["governance"]["ethics"] = {"human_subjects": "unsure"}

    report = _report(governed_use_case)

    assert _blocking(report) == ["human_subjects_answered"]
    assert "ask the IRB office" in report.blocking[0].guidance


def test_no_human_subjects_needs_no_irb_record(governed_use_case):
    governed_use_case["governance"]["ethics"] = {"human_subjects": "no"}

    assert _report(governed_use_case).gaps == []


def test_determination_without_a_protocol_number_is_advisory(governed_use_case):
    del governed_use_case["governance"]["ethics"]["irb_protocol"]

    report = _report(governed_use_case)

    assert _advisory(report) == ["irb_protocol_recorded"]
    assert report.ready_for_promotion is True


# --- agreements ----------------------------------------------------------------------


def test_expired_data_use_agreement_blocks(governed_use_case):
    governed_use_case["governance"]["agreements"][0]["expiry"] = "2026-06-30"

    report = _report(governed_use_case)

    assert _blocking(report) == ["agreements_current"]
    assert "'DUA-2026-014' expired on 2026-06-30" in report.blocking[0].issue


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


def test_owner_marked_restricted_column_without_a_strategy_blocks(governed_use_case):
    governed_use_case["source_columns"].append(
        {"table_name": "students", "column_name": "advising_notes", "sensitivity": "RESTRICTED"}
    )

    report = _report(governed_use_case)

    assert _blocking(report) == ["restricted_columns_masked"]
    assert report.blocking[0].issue == (
        "students.advising_notes is restricted and has no masking strategy."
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


def test_turning_masking_off_on_a_restricted_column_blocks(governed_use_case):
    gpa = next(
        c for c in governed_use_case["source_columns"] if c["column_name"] == "cumulative_gpa"
    )
    gpa["masking_strategy"] = "NONE"

    assert _blocking(_report(governed_use_case)) == ["restricted_columns_masked"]


def test_unanswered_education_records_question_is_advisory_and_names_columns(governed_use_case):
    governed_use_case["governance"]["contains_education_records"] = "unsure"

    report = _report(governed_use_case)

    assert _advisory(report) == ["education_records_confirmed"]
    assert "students.cumulative_gpa" in report.gaps[0].issue
    assert "FERPA" in report.gaps[0].guidance
    assert report.ready_for_promotion is True


def test_education_records_question_is_not_raised_without_suggestive_columns(minimal_use_case):
    assert "education_records_confirmed" not in _checks(_report(minimal_use_case))


def test_missing_classification_is_advisory(governed_use_case):
    del governed_use_case["governance"]["classification"]

    assert _advisory(_report(governed_use_case)) == ["classification_recorded"]


# --- intake rejections ---------------------------------------------------------------


def test_student_fellow_without_a_sponsor_is_rejected_at_intake(governed_use_case):
    del governed_use_case["governance"]["requestor"]["sponsoring_faculty"]

    with pytest.raises(ValidationError) as error:
        policy.evaluate(governed_use_case, TODAY)

    assert "must name a sponsoring faculty member" in str(error.value)


def test_unknown_requestor_role_is_rejected_at_intake(governed_use_case):
    governed_use_case["governance"]["requestor"]["role"] = "approver"

    with pytest.raises(ValidationError) as error:
        UseCaseIntake.model_validate(governed_use_case)

    assert error.value.errors()[0]["loc"] == ("governance", "requestor", "role")


def test_pi_needs_no_sponsor(governed_use_case):
    governed_use_case["governance"]["requestor"] = {"name": "Dana Reyes", "role": "pi"}

    assert _report(governed_use_case).gaps == []


def test_fellow_without_an_access_end_date_is_advisory(governed_use_case):
    del governed_use_case["governance"]["requestor"]["access_end_date"]

    assert _advisory(_report(governed_use_case)) == ["fellow_access_end_date"]


def test_unknown_governance_field_is_rejected(governed_use_case):
    governed_use_case["governance"]["approver"] = "someone"

    with pytest.raises(ValidationError):
        UseCaseIntake.model_validate(governed_use_case)


# --- the policy file -----------------------------------------------------------------


def test_every_policy_check_is_implemented_and_every_implementation_is_listed():
    listed = [rule["id"] for rule in policy.load_policy()["checks"]]

    assert sorted(listed) == sorted(policy.CHECKS)
    assert len(listed) == len(set(listed))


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
        "restricted_columns_masked",
    }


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
