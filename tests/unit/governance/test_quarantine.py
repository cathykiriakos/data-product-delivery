"""Quarantine: the record kept for a restricted column nobody has decided on."""

from __future__ import annotations

import copy
from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from delivery.contracts import UseCaseIntake
from delivery.contracts.quarantine import (
    NoticeKind,
    QuarantinePolicy,
    QuarantineStatus,
    Resolution,
)
from delivery.governance import quarantine
from delivery.governance.evaluate import load_policy

OPENED = date(2026, 12, 16)
RULES = quarantine.quarantine_policy()
PERIODS = {
    "acknowledge_within_days": RULES.acknowledge_within_days,
    "resolve_within_days": RULES.resolve_within_days,
}
ACK_DUE = OPENED + timedelta(days=RULES.acknowledge_within_days)
DUE = OPENED + timedelta(days=RULES.resolve_within_days)
OWNER = "Dr. Imani Okafor <iokafor@example.edu>"
BACKUP = "Lee Park <lpark@example.edu>"
STEWARD = "Data steward for the source data"
ENGINEERING = "Data engineering team"


@pytest.fixture
def use_case(student_use_case) -> dict:
    """The student use case with a government identifier and an owner-marked column."""
    use_case = copy.deepcopy(student_use_case)
    table = use_case["source_tables"][0]["table_name"]
    use_case["source_columns"] += [
        {"table_name": table, "column_name": "ssn", "data_type": "VARCHAR"},
        {
            "table_name": table,
            "column_name": "visa_notes",
            "data_type": "VARCHAR",
            "sensitivity": "RESTRICTED",
        },
    ]
    use_case["governance"] = {
        "owner": {"name": "Dr. Imani Okafor", "email": "iokafor@example.edu"},
        "backup_owner": {"name": "Lee Park", "email": "lpark@example.edu"},
        "requestor": {"name": "Sam Rivera", "role": "institutional_researcher"},
    }
    return use_case


def _intake(use_case: dict) -> UseCaseIntake:
    return UseCaseIntake.model_validate(use_case)


def _row(use_case: dict, name: str) -> dict:
    return next(row for row in use_case["source_columns"] if row["column_name"] == name)


def _by_column(items) -> dict:
    return {item.column_name: item for item in items}


def _kinds(item) -> list[NoticeKind]:
    return [notice.kind for notice in item.notices]


# --- opening -------------------------------------------------------------------------------


def _policy(**changes) -> dict:
    """The shipped policy with its quarantine section changed."""
    policy = copy.deepcopy(load_policy())
    policy["quarantine"].update(changes)
    return policy


# --- the escalation contract ---------------------------------------------------------------


def test_the_shipped_policy_is_a_valid_escalation_contract():
    assert (RULES.acknowledge_within_days, RULES.resolve_within_days) == (3, 14)
    assert set(RULES.roles) == {"owner", "backup", "data_steward", "engineering"}
    assert [step.name for step in RULES.escalation][0] == "opened"


def test_the_periods_default_to_three_and_fourteen_days_when_left_out():
    section = copy.deepcopy(load_policy()["quarantine"])
    del section["acknowledge_within_days"], section["resolve_within_days"]

    rules = QuarantinePolicy.model_validate(section)

    assert (rules.acknowledge_within_days, rules.resolve_within_days) == (3, 14)


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"acknowledge_within_days": 14}, "must be shorter than resolve_within_days"),
        (
            {"escalation": [{"name": "opened", "trigger": "OPENED", "notify": ["registrar"]}]},
            "roles that are not defined: registrar",
        ),
        (
            {"escalation": [{"name": "x", "trigger": "RESOLUTION_OVERDUE", "notify": ["owner"]}]},
            "must apply on the day a record opens",
        ),
        ({"roles": {"owner": {"label": "Nobody"}}}, "either from_intake or contacts"),
        ({"reminder_days": 2}, "Extra inputs are not permitted"),
    ],
)
def test_a_bad_edit_to_the_quarantine_section_is_refused(change, problem):
    with pytest.raises(ValidationError, match=problem):
        quarantine.quarantine_policy(_policy(**change))


def test_the_periods_come_from_the_policy(use_case):
    policy = _policy(acknowledge_within_days=1, resolve_within_days=5)

    ssn = _by_column(quarantine.reconcile(_intake(use_case), [], OPENED, policy))["ssn"]

    assert (ssn.acknowledge_by, ssn.resolve_by) == (
        OPENED + timedelta(days=1),
        OPENED + timedelta(days=5),
    )


def test_the_tree_decides_who_is_told_at_each_step(use_case):
    policy = _policy(
        roles={
            "owner": {"label": "Responsible person", "from_intake": "owner"},
            "privacy": {
                "label": "Privacy office",
                "contacts": [{"name": "Privacy office", "email": "privacy@example.edu"}],
            },
        },
        escalation=[
            {"name": "opened", "trigger": "OPENED", "notify": ["owner"]},
            {"name": "aging", "trigger": "OPENED", "days_past": 10, "notify": ["privacy"]},
        ],
    )
    intake = _intake(use_case)
    items = quarantine.reconcile(intake, [], OPENED, policy)

    assert quarantine.reconcile(intake, items, OPENED + timedelta(days=9), policy) == items
    items = quarantine.reconcile(intake, items, OPENED + timedelta(days=10), policy)
    ssn = _by_column(items)["ssn"]

    assert [(n.step, n.recipients) for n in ssn.notices] == [
        ("opened", [OWNER]),
        ("aging", ["Privacy office <privacy@example.edu>"]),
    ]
    assert "has been quarantined for 10 days" in ssn.notices[-1].message


def test_the_last_step_of_the_shipped_tree_applies_a_week_after_the_decision_date(use_case):
    intake = _intake(use_case)
    items = quarantine.reconcile(intake, [], OPENED)
    items = quarantine.reconcile(intake, items, DUE + timedelta(days=8))

    steps = [notice.step for notice in _by_column(items)["ssn"].notices]

    assert steps == [
        "opened",
        "acknowledgement_overdue",
        "decision_overdue",
        "decision_overdue_one_week",
    ]


def test_a_restricted_column_with_no_decision_gets_a_record_with_both_dates(use_case):
    items = quarantine.reconcile(_intake(use_case), [], OPENED)

    assert [item.column_name for item in items] == ["ssn", "visa_notes"]
    ssn = _by_column(items)["ssn"]
    table = use_case["source_tables"][0]["table_name"].lower()
    assert ssn.item_id == f"{use_case['use_case_id']}:{table}.ssn"
    assert (ssn.status, ssn.sensitivity_type) == (QuarantineStatus.OPEN, "GOVERNMENT_ID")
    assert (ssn.opened_on, ssn.acknowledge_by, ssn.resolve_by) == (OPENED, ACK_DUE, DUE)
    assert ssn.reason == "A government identifier with no recorded decision."
    assert _by_column(items)["visa_notes"].reason == "Marked restricted, with no recorded decision."


def test_a_column_masked_by_default_is_not_quarantined(use_case):
    # student_id and the grades are flagged from their names and masked, not left out.
    items = quarantine.reconcile(_intake(use_case), [], OPENED)

    assert not {"student_id", "cumulative_gpa"} & set(_by_column(items))


def test_opening_a_record_addresses_a_notice_to_the_responsible_person(use_case):
    (notice,) = _by_column(quarantine.reconcile(_intake(use_case), [], OPENED))["ssn"].notices

    assert (notice.kind, notice.sent_on) == (NoticeKind.OPENED, OPENED)
    assert notice.step == "opened"
    assert notice.recipients == [OWNER, ENGINEERING]  # engineering is told from day one
    assert ACK_DUE.isoformat() in notice.message and DUE.isoformat() in notice.message


def test_with_nobody_responsible_named_the_notice_goes_to_the_requester(use_case):
    del use_case["governance"]["owner"], use_case["governance"]["backup_owner"]

    (notice,) = _by_column(quarantine.reconcile(_intake(use_case), [], OPENED))["ssn"].notices

    assert notice.recipients == ["Sam Rivera", ENGINEERING]


def test_a_rejected_decision_keeps_the_column_quarantined_and_says_why(use_case):
    _row(use_case, "ssn")["masking_strategy"] = "HASH"

    ssn = _by_column(quarantine.reconcile(_intake(use_case), [], OPENED))["ssn"]

    assert ssn.reason.startswith("A government identifier cannot be hashed or shortened.")


def test_reconciling_again_on_the_same_day_changes_nothing(use_case):
    intake = _intake(use_case)
    items = quarantine.reconcile(intake, [], OPENED)

    assert quarantine.reconcile(intake, items, OPENED) == items
    assert quarantine.reconcile(intake, items, ACK_DUE) == items  # the last day is not late


# --- acknowledgement and the two dates -----------------------------------------------------


def test_a_named_person_acknowledges_an_open_record(use_case):
    ssn = _by_column(quarantine.reconcile(_intake(use_case), [], OPENED))["ssn"]

    seen = quarantine.acknowledge(ssn, "  Dr. Imani Okafor ", OPENED + timedelta(days=1))

    assert seen.status is QuarantineStatus.ACKNOWLEDGED
    assert (seen.acknowledged_by, seen.acknowledged_on) == (
        "Dr. Imani Okafor",
        OPENED + timedelta(days=1),
    )
    assert seen.is_open  # acknowledged is not resolved: the column stays out


def test_acknowledgement_needs_a_name_and_an_open_record(use_case):
    ssn = _by_column(quarantine.reconcile(_intake(use_case), [], OPENED))["ssn"]

    with pytest.raises(ValueError, match="needs a name"):
        quarantine.acknowledge(ssn, "  ", OPENED)
    seen = quarantine.acknowledge(ssn, "Lee Park", OPENED)
    with pytest.raises(ValueError, match="is acknowledged, not open"):
        quarantine.acknowledge(seen, "Lee Park", OPENED)


def test_a_missed_acknowledgement_sends_one_notice_to_the_backup_contact_too(use_case):
    intake = _intake(use_case)
    items = quarantine.reconcile(intake, [], OPENED)
    late = ACK_DUE + timedelta(days=1)

    items = quarantine.reconcile(intake, items, late)
    again = quarantine.reconcile(intake, items, late + timedelta(days=1))

    ssn = _by_column(items)["ssn"]
    assert _kinds(ssn) == [NoticeKind.OPENED, NoticeKind.ACKNOWLEDGEMENT_OVERDUE]
    assert ssn.notices[-1].recipients == [OWNER, BACKUP, STEWARD]
    assert again == items  # sent once
    assert quarantine.overdue(ssn, late) == f"Acknowledgement was due on {ACK_DUE.isoformat()}."


def test_an_acknowledged_record_is_not_reminded_to_acknowledge(use_case):
    intake = _intake(use_case)
    items = [
        quarantine.acknowledge(item, "Lee Park", OPENED)
        for item in quarantine.reconcile(intake, [], OPENED)
    ]

    items = quarantine.reconcile(intake, items, ACK_DUE + timedelta(days=2))

    assert _kinds(items[0]) == [NoticeKind.OPENED]
    assert quarantine.overdue(items[0], ACK_DUE + timedelta(days=2)) == ""


def test_a_missed_decision_date_sends_one_notice_and_the_column_stays_quarantined(use_case):
    intake = _intake(use_case)
    items = [
        quarantine.acknowledge(item, "Lee Park", OPENED)
        for item in quarantine.reconcile(intake, [], OPENED)
    ]
    late = DUE + timedelta(days=1)

    items = quarantine.reconcile(intake, items, late)

    ssn = _by_column(items)["ssn"]
    assert _kinds(ssn) == [NoticeKind.OPENED, NoticeKind.RESOLUTION_OVERDUE]
    assert ssn.status is QuarantineStatus.ACKNOWLEDGED and ssn.is_open
    assert "stays out of the design" in ssn.notices[-1].message
    assert quarantine.overdue(ssn, late) == f"A decision was due on {DUE.isoformat()}."
    assert quarantine.reconcile(intake, items, late + timedelta(days=5)) == items


# --- resolution ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("decision", "resolution"),
    [
        ({"masking_strategy": "REDACT"}, Resolution.MASKED),
        ({"masking_strategy": "REMOVE"}, Resolution.LEFT_OUT),
        ({"masking_strategy": "KEEP"}, Resolution.KEPT_IN_CLEAR),
        ({"sensitivity": "NOT_SENSITIVE"}, Resolution.NOT_SENSITIVE),
    ],
)
def test_a_recorded_decision_resolves_the_record_and_says_what_was_decided(
    use_case, decision, resolution
):
    items = quarantine.reconcile(_intake(use_case), [], OPENED)
    _row(use_case, "ssn").update(
        decision, decision_by="Registrar, A. Novak", decision_reason="Needed to match records"
    )
    day = OPENED + timedelta(days=4)

    ssn = _by_column(quarantine.reconcile(_intake(use_case), items, day))["ssn"]

    assert (ssn.status, ssn.resolution) == (QuarantineStatus.RESOLVED, resolution)
    assert (ssn.resolved_by, ssn.resolved_on) == ("Registrar, A. Novak", day)
    assert ssn.resolution_note.endswith("Reason: Needed to match records")
    assert _kinds(ssn)[-1] is NoticeKind.RESOLVED
    assert not ssn.is_open and quarantine.overdue(ssn, DUE + timedelta(days=30)) == ""


def test_a_column_taken_out_of_the_intake_resolves_its_record(use_case):
    items = quarantine.reconcile(_intake(use_case), [], OPENED)
    use_case["source_columns"].remove(_row(use_case, "visa_notes"))

    notes = _by_column(quarantine.reconcile(_intake(use_case), items, OPENED))["visa_notes"]

    assert notes.resolution is Resolution.REMOVED_FROM_SOURCE
    assert notes.resolution_note == "the column is no longer in the intake."


def test_taking_the_restricted_mark_off_resolves_the_record(use_case):
    items = quarantine.reconcile(_intake(use_case), [], OPENED)
    del _row(use_case, "visa_notes")["sensitivity"]

    notes = _by_column(quarantine.reconcile(_intake(use_case), items, OPENED))["visa_notes"]

    assert notes.resolution is Resolution.NOT_SENSITIVE
    assert notes.resolution_note == "the restricted mark was taken off."


def test_clearing_a_decision_opens_the_record_again_with_new_dates(use_case):
    items = quarantine.reconcile(_intake(use_case), [], OPENED)
    decision = {"masking_strategy": "REDACT"}
    _row(use_case, "ssn").update(decision)
    items = quarantine.reconcile(_intake(use_case), items, OPENED + timedelta(days=2))
    del _row(use_case, "ssn")["masking_strategy"]
    later = OPENED + timedelta(days=40)

    ssn = _by_column(quarantine.reconcile(_intake(use_case), items, later))["ssn"]

    assert (ssn.status, ssn.opened_on) == (QuarantineStatus.OPEN, later)
    assert ssn.resolve_by == later + timedelta(days=PERIODS["resolve_within_days"])
    assert (ssn.resolution, ssn.resolved_by, ssn.acknowledged_by) == (None, "", "")
    # The history is kept.
    assert _kinds(ssn) == [NoticeKind.OPENED, NoticeKind.RESOLVED, NoticeKind.OPENED]


def test_a_resolved_record_is_left_alone(use_case):
    items = quarantine.reconcile(_intake(use_case), [], OPENED)
    _row(use_case, "ssn")["masking_strategy"] = "REDACT"
    _row(use_case, "visa_notes")["masking_strategy"] = "REDACT"
    items = quarantine.reconcile(_intake(use_case), items, OPENED)

    assert quarantine.reconcile(_intake(use_case), items, DUE + timedelta(days=90)) == items


# --- the aging view and the nudge ------------------------------------------------------------


def test_the_aging_row_says_how_old_a_record_is_and_who_it_waits_on(use_case):
    intake = _intake(use_case)
    late = ACK_DUE + timedelta(days=2)
    ssn = _by_column(quarantine.reconcile(intake, quarantine.reconcile(intake, [], OPENED), late))[
        "ssn"
    ]

    row = quarantine.outstanding(ssn, intake, late)

    assert (row.observed_on, row.days_open) == (OPENED, RULES.acknowledge_within_days + 2)
    assert (row.waiting_for, row.waiting_on, row.days_overdue) == (
        "ACKNOWLEDGEMENT",
        "Dr. Imani Okafor",
        2,
    )
    assert (row.escalation_step, row.escalated_to) == (
        "acknowledgement_overdue",
        [OWNER, BACKUP, STEWARD],
    )
    assert (row.last_notice_on, row.nudges, row.next_nudge_on) == (late, 0, late)


def test_an_acknowledged_record_waits_on_the_person_who_acknowledged_it(use_case):
    intake = _intake(use_case)
    ssn = _by_column(quarantine.reconcile(intake, [], OPENED))["ssn"]
    seen = quarantine.acknowledge(ssn, "Lee Park", OPENED)

    row = quarantine.outstanding(seen, intake, ACK_DUE + timedelta(days=5))

    assert (row.waiting_for, row.waiting_on, row.days_overdue) == ("DECISION", "Lee Park", 0)
    assert quarantine.outstanding(seen, intake, DUE + timedelta(days=3)).days_overdue == 3


def test_a_nudge_is_recorded_against_whoever_the_record_waits_on(use_case):
    intake = _intake(use_case)
    ssn = _by_column(quarantine.reconcile(intake, [], OPENED))["ssn"]
    day = OPENED + timedelta(days=2)

    nudged = quarantine.nudge(ssn, intake, " Sam Rivera ", day)

    notice = nudged.notices[-1]
    assert (notice.kind, notice.sent_by, notice.sent_on) == (NoticeKind.NUDGE, "Sam Rivera", day)
    assert notice.recipients == ["Dr. Imani Okafor", OWNER, ENGINEERING]
    assert "asking Dr. Imani Okafor for an acknowledgement on" in notice.message
    assert "quarantined for 2 days" in notice.message
    row = quarantine.outstanding(nudged, intake, day)
    assert (row.nudges, row.last_nudged_on) == (1, day)
    assert row.next_nudge_on == day + timedelta(days=RULES.nudge_wait_days)
    # A nudge is not an escalation step: reconciling does not repeat or drop it.
    assert quarantine.reconcile(intake, [nudged], day)[0] == nudged


def test_a_nudge_needs_a_name_an_open_record_and_the_wait_between_nudges(use_case):
    intake = _intake(use_case)
    ssn = _by_column(quarantine.reconcile(intake, [], OPENED))["ssn"]

    with pytest.raises(ValueError, match="needs the name"):
        quarantine.nudge(ssn, intake, " ", OPENED)
    nudged = quarantine.nudge(ssn, intake, "Sam Rivera", OPENED)
    with pytest.raises(ValueError, match="The next nudge can go on"):
        quarantine.nudge(nudged, intake, "Sam Rivera", OPENED)
    next_day = quarantine.nudge(nudged, intake, "Sam Rivera", OPENED + timedelta(days=1))
    assert len(next_day.notices) == 3

    _row(use_case, "ssn")["masking_strategy"] = "REDACT"
    (closed,) = quarantine.reconcile(_intake(use_case), [ssn], OPENED)[:1]
    with pytest.raises(ValueError, match="is resolved"):
        quarantine.nudge(closed, intake, "Sam Rivera", OPENED)
