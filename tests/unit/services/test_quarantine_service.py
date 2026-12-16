"""Quarantine through the services: submit, run, acknowledge, decide, run again."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from nidata.contracts.quarantine import NoticeKind, QuarantineStatus, Resolution
from nidata.persistence import InMemoryRepository, UseCaseNotFound
from nidata.services import intake as service
from nidata.services import quarantine, runs

TODAY = date(2026, 12, 16)


@pytest.fixture(autouse=True)
def _in_tmp(in_tmp_cwd):
    """Artifacts are written relative to the working directory."""


@pytest.fixture
def repository() -> InMemoryRepository:
    return InMemoryRepository()


@pytest.fixture
def draft() -> dict:
    draft = service.new_draft(datetime(2026, 12, 16, 9, 0, 0))
    draft["use_case_name"] = "Student retention study"
    service.add_source_table(
        draft,
        "registrar",
        "students",
        "student_id, varchar, key\nssn\ncumulative_gpa, decimal(3,2)\nentry_term",
    )
    return draft


def _run(repository, use_case_id, tmp_path, today=TODAY):
    events = list(
        runs.run_stored(repository, use_case_id, "postgresql", str(tmp_path), today=today)
    )
    result = events[-1].result
    assert result.completed, result.state.errors
    return result


def _ddl(tmp_path, use_case_id) -> str:
    return (tmp_path / use_case_id / "sql" / "ddl_complete.sql").read_text(encoding="utf-8")


# --- the run continues ---------------------------------------------------------------------


def test_submitting_opens_a_record_and_does_not_stop_the_submission(repository, draft):
    submission = service.submit(repository, draft, TODAY)

    (item,) = submission.quarantine
    assert (item.label, item.status) == ("students.ssn", QuarantineStatus.OPEN)
    assert repository.list_quarantine(draft["use_case_id"]) == [item]


def test_the_run_completes_without_the_column_and_the_record_stays_open(
    repository, draft, tmp_path
):
    service.submit(repository, draft, TODAY)

    _run(repository, draft["use_case_id"], tmp_path)

    ddl = _ddl(tmp_path, draft["use_case_id"])
    assert "ssn" not in ddl and "entry_term" in ddl
    (item,) = repository.list_quarantine(draft["use_case_id"])
    assert item.is_open and item.applied_in_run == ""


def test_a_run_opens_the_record_for_a_column_added_after_submission(repository, draft, tmp_path):
    del draft["source_columns"][1]  # no ssn at submission
    assert service.submit(repository, draft, TODAY).quarantine == []
    service.update_source_columns(draft, "students", "student_id, varchar, key\npassport_number")
    service.save_draft(repository, draft)

    _run(repository, draft["use_case_id"], tmp_path, TODAY + timedelta(days=1))

    (item,) = repository.list_quarantine(draft["use_case_id"])
    assert (item.label, item.opened_on) == ("students.passport_number", TODAY + timedelta(days=1))
    assert "passport_number" not in _ddl(tmp_path, draft["use_case_id"])


def test_running_a_use_case_that_is_not_stored_opens_nothing(repository, tmp_path):
    with pytest.raises(UseCaseNotFound):
        list(runs.run_stored(repository, "UC-NONE", "postgresql", str(tmp_path), today=TODAY))

    assert repository.list_quarantine() == []


# --- acknowledgement -------------------------------------------------------------------------


def test_acknowledging_is_stored_with_the_name_and_the_day(repository, draft):
    (item,) = service.submit(repository, draft, TODAY).quarantine

    quarantine.acknowledge(repository, item.use_case_id, item.item_id, "Dr. Okafor", TODAY)

    (stored,) = repository.list_quarantine(item.use_case_id)
    assert (stored.status, stored.acknowledged_by, stored.acknowledged_on) == (
        QuarantineStatus.ACKNOWLEDGED,
        "Dr. Okafor",
        TODAY,
    )


def test_acknowledging_a_record_that_does_not_exist_says_so(repository, draft):
    service.submit(repository, draft, TODAY)

    with pytest.raises(quarantine.QuarantineItemNotFound, match="UC-X:students.ssn"):
        quarantine.acknowledge(repository, draft["use_case_id"], "UC-X:students.ssn", "A", TODAY)


# --- reminders ---------------------------------------------------------------------------------


def test_refresh_adds_the_notices_that_have_come_due_and_lists_open_records_first(
    repository, draft
):
    (item,) = service.submit(repository, draft, TODAY).quarantine
    other = service.new_draft(datetime(2026, 12, 16, 10, 0, 0))
    other["use_case_name"] = "Another study"
    service.add_source_table(other, "hr", "staff", "employee_id, varchar, key\nssn")
    (settled,) = service.submit(repository, other, TODAY).quarantine
    service.resolve_quarantined(
        repository, settled.use_case_id, settled.item_id, "REMOVE", "A. Novak", "Not needed", TODAY
    )

    items = quarantine.refresh(repository, item.resolve_by + timedelta(days=1))

    assert [i.item_id for i in items] == [item.item_id, settled.item_id]
    assert [n.kind for n in items[0].notices] == [
        NoticeKind.OPENED,
        NoticeKind.ACKNOWLEDGEMENT_OVERDUE,
        NoticeKind.RESOLUTION_OVERDUE,
    ]
    assert items == quarantine.refresh(repository, item.resolve_by + timedelta(days=2))


def test_refresh_with_no_storage_is_empty():
    assert quarantine.refresh(None, TODAY) == []


# --- the decision, and the loop back into the run --------------------------------------------


def test_a_decision_is_written_to_the_intake_and_resolves_the_record(repository, draft):
    (item,) = service.submit(repository, draft, TODAY).quarantine
    day = TODAY + timedelta(days=3)

    resolved = service.resolve_quarantined(
        repository,
        item.use_case_id,
        item.item_id,
        "REDACT",
        "Registrar, A. Novak",
        "Not needed for the study",
        day,
    )

    assert (resolved.status, resolved.resolution) == (QuarantineStatus.RESOLVED, Resolution.MASKED)
    assert (resolved.resolved_by, resolved.resolved_on) == ("Registrar, A. Novak", day)
    stored = service.load_draft(repository, item.use_case_id)
    ssn = next(row for row in stored["source_columns"] if row["column_name"] == "ssn")
    assert (ssn["masking_strategy"], ssn["decision_by"]) == ("REDACT", "Registrar, A. Novak")
    assert stored["governance"]["submitted_on"] == TODAY.isoformat()  # the Sandbox clock is kept


@pytest.mark.parametrize(
    ("decision", "decided_by", "reason", "message"),
    [
        ("REDACT", "", "Not needed", "needs a name and a reason"),
        ("REDACT", "A. Novak", " ", "needs a name and a reason"),
        ("", "A. Novak", "Not needed", "needs a name and a reason"),
        ("HASH", "A. Novak", "Joins", "cannot be hashed or shortened"),
    ],
)
def test_a_decision_that_does_not_settle_the_column_is_refused_and_nothing_is_saved(
    repository, draft, decision, decided_by, reason, message
):
    (item,) = service.submit(repository, draft, TODAY).quarantine

    with pytest.raises(service.DecisionRejected, match=message):
        service.resolve_quarantined(
            repository, item.use_case_id, item.item_id, decision, decided_by, reason, TODAY
        )

    assert repository.list_quarantine(item.use_case_id) == [item]
    stored = service.load_draft(repository, item.use_case_id)
    ssn = next(row for row in stored["source_columns"] if row["column_name"] == "ssn")
    assert "masking_strategy" not in ssn


def test_the_next_run_applies_the_decision_and_the_record_names_that_run(
    repository, draft, tmp_path
):
    (item,) = service.submit(repository, draft, TODAY).quarantine
    _run(repository, item.use_case_id, tmp_path)
    assert "ssn" not in _ddl(tmp_path, item.use_case_id)
    service.resolve_quarantined(
        repository, item.use_case_id, item.item_id, "REDACT", "A. Novak", "Checked", TODAY
    )

    second = _run(repository, item.use_case_id, tmp_path, TODAY + timedelta(days=1))
    third = _run(repository, item.use_case_id, tmp_path, TODAY + timedelta(days=2))

    assert "ssn" in _ddl(tmp_path, item.use_case_id)  # back in the design, masked
    (stored,) = repository.list_quarantine(item.use_case_id)
    assert stored.applied_in_run == second.state.workflow_id != third.state.workflow_id


def test_a_decision_to_leave_the_column_out_keeps_it_out_and_closes_the_record(
    repository, draft, tmp_path
):
    (item,) = service.submit(repository, draft, TODAY).quarantine

    resolved = service.resolve_quarantined(
        repository, item.use_case_id, item.item_id, "REMOVE", "A. Novak", "Never needed", TODAY
    )
    _run(repository, item.use_case_id, tmp_path)

    assert resolved.resolution is Resolution.LEFT_OUT
    assert "ssn" not in _ddl(tmp_path, item.use_case_id)


def test_deleting_the_use_case_deletes_its_records(repository, draft):
    service.submit(repository, draft, TODAY)

    repository.delete_use_case(draft["use_case_id"])

    assert repository.list_quarantine() == []
