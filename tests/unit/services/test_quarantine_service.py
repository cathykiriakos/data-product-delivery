"""Quarantine through the services: submit, run, acknowledge, decide, run again."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from delivery.contracts import UseCaseIntake
from delivery.contracts.quarantine import NoticeKind, QuarantineStatus, Resolution
from delivery.persistence import InMemoryRepository, UseCaseNotFound
from delivery.services import intake as service
from delivery.services import quarantine, runs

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
    service.save_draft(repository, draft, TODAY + timedelta(days=1))

    _run(repository, draft["use_case_id"], tmp_path, TODAY + timedelta(days=1))

    (item,) = repository.list_quarantine(draft["use_case_id"])
    assert (item.label, item.opened_on) == ("students.passport_number", TODAY + timedelta(days=1))
    assert "passport_number" not in _ddl(tmp_path, draft["use_case_id"])


def test_saving_an_edit_of_a_submitted_use_case_opens_the_record_at_once(repository, draft):
    del draft["source_columns"][1]  # no ssn at submission
    service.submit(repository, draft, TODAY)
    service.update_source_columns(draft, "students", "student_id, varchar, key\npassport_number")

    service.save_draft(repository, draft, TODAY + timedelta(days=1))

    (item,) = repository.list_quarantine(draft["use_case_id"])
    assert (item.label, item.opened_on) == ("students.passport_number", TODAY + timedelta(days=1))


def test_saving_a_draft_that_was_never_submitted_opens_nothing(repository, draft):
    service.save_draft(repository, draft, TODAY)

    assert repository.list_quarantine(draft["use_case_id"]) == []


def test_a_decision_on_the_quarantine_page_survives_saving_the_open_draft(repository, draft):
    (item,) = service.submit(repository, draft, TODAY).quarantine
    draft["description"] = "An edit made while the decision was recorded elsewhere."
    service.resolve_quarantined(
        repository, item.use_case_id, item.item_id, "REDACT", "A. Novak", "Not needed", TODAY
    )

    row = service.apply_resolution(draft, item, "REDACT", "A. Novak", "Not needed")
    service.save_draft(repository, draft, TODAY)

    assert row is not None and row["masking_strategy"] == "REDACT"
    stored = service.load_draft(repository, draft["use_case_id"])
    (ssn,) = [c for c in stored["source_columns"] if c["column_name"] == "ssn"]
    assert (ssn["masking_strategy"], ssn["decision_by"]) == ("REDACT", "A. Novak")
    assert stored["description"] == "An edit made while the decision was recorded elsewhere."
    (record,) = repository.list_quarantine(draft["use_case_id"])
    assert record.status is QuarantineStatus.RESOLVED


def test_a_decision_is_not_copied_into_a_draft_of_another_use_case(repository, draft):
    (item,) = service.submit(repository, draft, TODAY).quarantine
    other = service.new_draft(datetime(2026, 12, 20, 9, 0, 0))

    assert service.apply_resolution(other, item, "REDACT", "A. Novak", "Not needed") is None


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


def test_a_decision_recorded_while_a_run_goes_is_claimed_by_the_next_run(
    repository, draft, tmp_path
):
    (item,) = service.submit(repository, draft, TODAY).quarantine
    events = runs.run_stored(repository, item.use_case_id, "postgresql", str(tmp_path), today=TODAY)
    next(events)  # the run has read the intake
    service.resolve_quarantined(
        repository, item.use_case_id, item.item_id, "REDACT", "A. Novak", "Checked", TODAY
    )
    during = list(events)[-1].result
    assert during.completed, during.state.errors

    (stored,) = repository.list_quarantine(item.use_case_id)
    assert stored.status is QuarantineStatus.RESOLVED and stored.applied_in_run == ""
    assert "ssn" not in _ddl(tmp_path, item.use_case_id)  # built from the older intake

    after = _run(repository, item.use_case_id, tmp_path, TODAY + timedelta(days=1))

    (stored,) = repository.list_quarantine(item.use_case_id)
    assert stored.applied_in_run == after.state.workflow_id


def test_a_run_never_claims_a_decision_on_a_column_its_intake_did_not_have(
    repository, draft, tmp_path
):
    ssn = draft["source_columns"].pop(1)  # no ssn when the run reads the intake
    service.submit(repository, draft, TODAY)
    use_case_id = draft["use_case_id"]
    events = runs.run_stored(repository, use_case_id, "postgresql", str(tmp_path), today=TODAY)
    next(events)
    draft["source_columns"].append(ssn)
    service.save_draft(repository, draft, TODAY)
    (item,) = repository.list_quarantine(draft["use_case_id"])
    service.resolve_quarantined(
        repository, item.use_case_id, item.item_id, "REDACT", "A. Novak", "Checked", TODAY
    )

    assert list(events)[-1].result.completed

    (stored,) = repository.list_quarantine(draft["use_case_id"])
    assert stored.status is QuarantineStatus.RESOLVED and stored.applied_in_run == ""


def test_a_run_without_the_column_claims_a_record_resolved_by_removing_it(
    repository, draft, tmp_path
):
    service.submit(repository, draft, TODAY)
    del draft["source_columns"][1]
    service.save_draft(repository, draft, TODAY)
    (item,) = repository.list_quarantine(draft["use_case_id"])
    assert item.resolution is Resolution.REMOVED_FROM_SOURCE

    result = _run(repository, draft["use_case_id"], tmp_path)

    (stored,) = repository.list_quarantine(draft["use_case_id"])
    assert stored.applied_in_run == result.state.workflow_id


def test_the_cli_runs_a_stored_use_case_through_quarantine(repository, draft, monkeypatch):
    from delivery.pipeline import cli

    (item,) = service.submit(repository, draft, TODAY).quarantine
    service.resolve_quarantined(
        repository, item.use_case_id, item.item_id, "REDACT", "A. Novak", "Checked", TODAY
    )
    monkeypatch.setattr(cli, "open_repository", lambda config, env: repository)

    assert cli.main(["--use-case-id", item.use_case_id, "--platform", "postgres"]) == 0

    (run,) = repository.list_runs(item.use_case_id)
    (stored,) = repository.list_quarantine(item.use_case_id)
    assert stored.applied_in_run == run.run_id


def test_the_cli_opens_the_record_for_a_column_saved_after_submission(
    repository, draft, monkeypatch
):
    from delivery.pipeline import cli

    del draft["source_columns"][1]  # no ssn at submission
    service.submit(repository, draft, TODAY)
    edited = service.load_draft(repository, draft["use_case_id"])
    service.update_source_columns(edited, "students", "student_id, varchar, key\npassport_number")
    repository.save_use_case(UseCaseIntake.model_validate(edited))  # no sync on the way
    monkeypatch.setattr(cli, "open_repository", lambda config, env: repository)

    assert cli.main(["--use-case-id", draft["use_case_id"], "--platform", "postgres"]) == 0

    (item,) = repository.list_quarantine(draft["use_case_id"])
    assert item.label == "students.passport_number" and item.is_open


class _CatalogRepository(InMemoryRepository):
    catalog = "production"


def test_generated_sql_names_the_catalog_the_use_case_was_read_from(draft, tmp_path):
    repository = _CatalogRepository()
    service.submit(repository, draft, TODAY)
    config = {"database": {"catalog": "delivery_dev"}}

    events = runs.run_stored(
        repository, draft["use_case_id"], "databricks", str(tmp_path), config, today=TODAY
    )

    assert list(events)[-1].result.completed
    ddl = _ddl(tmp_path, draft["use_case_id"])
    assert "`production`.`bronze`" in ddl and "delivery_dev" not in ddl
    assert config == {"database": {"catalog": "delivery_dev"}}  # the caller's config is kept


def test_a_repository_with_no_catalog_leaves_the_configured_one():
    config = {"database": {"catalog": "lab", "url": "x"}}

    assert runs.with_repository_catalog(config, InMemoryRepository()) == config
    assert runs.with_repository_catalog(config, _CatalogRepository())["database"] == {
        "catalog": "production",
        "url": "x",
    }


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


# --- the aging view and the nudge ------------------------------------------------------------


def test_the_aging_view_lists_open_records_with_the_longest_overdue_first(repository, draft):
    first = service.submit(repository, draft, TODAY)
    other = service.new_draft(datetime(2026, 12, 20, 9, 0, 0))
    other["use_case_name"] = "Aid outcomes"
    service.add_source_table(other, "aid", "awards", "award_id, varchar, key\npassport_number")
    service.submit(repository, other, TODAY + timedelta(days=4))
    day = TODAY + timedelta(days=6)

    issues = quarantine.outstanding(repository, day)

    assert [(i.column_name, i.days_open, i.days_overdue) for i in issues] == [
        ("ssn", 6, 3),
        ("passport_number", 2, 0),
    ]
    assert issues[0].use_case_name == "Student retention study"
    assert issues[0].escalation_step == "acknowledgement_overdue"  # refreshed on the way
    assert first.quarantine[0].item_id == issues[0].item_id


def test_the_aging_view_lists_one_use_case_when_asked(repository, draft):
    first = service.submit(repository, draft, TODAY)
    other = service.new_draft(datetime(2026, 12, 20, 9, 0, 0))
    other["use_case_name"] = "Aid outcomes"
    service.add_source_table(other, "aid", "awards", "award_id, varchar, key\npassport_number")
    service.submit(repository, other, TODAY)

    issues = quarantine.outstanding(repository, TODAY, use_case_id=first.intake.use_case_id)

    assert [i.column_name for i in issues] == ["ssn"]


def test_a_resolved_record_leaves_the_aging_view(repository, draft):
    (item,) = service.submit(repository, draft, TODAY).quarantine
    service.resolve_quarantined(
        repository, item.use_case_id, item.item_id, "REDACT", "A. Novak", "Not needed", TODAY
    )

    assert quarantine.outstanding(repository, TODAY) == []
    assert quarantine.outstanding(None, TODAY) == []


def test_a_nudge_is_stored_and_a_second_one_the_same_day_is_refused(repository, draft):
    (item,) = service.submit(repository, draft, TODAY).quarantine

    quarantine.nudge(repository, item.use_case_id, item.item_id, "Sam Rivera", TODAY)

    (stored,) = repository.list_quarantine()
    assert stored.notices[-1].kind is NoticeKind.NUDGE
    (issue,) = quarantine.outstanding(repository, TODAY)
    assert (issue.nudges, issue.last_nudged_on) == (1, TODAY)
    with pytest.raises(ValueError, match="The next nudge can go on"):
        quarantine.nudge(repository, item.use_case_id, item.item_id, "Sam Rivera", TODAY)
    assert repository.list_quarantine() == [stored]


def test_the_aging_view_exports_as_csv_with_the_contract_fields(repository, draft):
    service.submit(repository, draft, TODAY)

    header, row, *rest = quarantine.as_csv(quarantine.outstanding(repository, TODAY)).splitlines()

    assert header.startswith("item_id,use_case_id,use_case_name,table_name,column_name")
    assert "students,ssn,GOVERNMENT_ID,OPEN,2026-12-16,0," in row and rest == []


def test_refresh_reconciles_under_the_configured_profile(repository, draft, monkeypatch):
    """A page refresh must not close a record that the configured appetite opened."""
    from delivery.governance import quarantine as rules
    from delivery.governance.profile import APPETITE_VARIABLE

    monkeypatch.setenv(APPETITE_VARIABLE, "conservative")
    service.submit(repository, draft, TODAY)
    seen = []
    original = rules.reconcile

    def spy(intake, items, today, policy=None, profile=None):
        seen.append(profile.appetite if profile else None)
        return original(intake, items, today, policy, profile)

    monkeypatch.setattr(rules, "reconcile", spy)
    quarantine.refresh(repository, TODAY)

    assert seen == ["conservative"]


def test_a_decision_the_project_profile_forbids_is_refused_before_it_is_saved(repository, draft):
    """Under the health outcome a health column may not be kept in clear, whoever signs."""
    columns = "student_id, varchar, key\ndiagnosis_code"
    service.add_source_table(draft, "counseling", "visits", columns)
    draft["governance"]["domain_facts"] = {
        "identifiable": "Yes",
        "leaves_university": "No",
        "health_adjacent": "Yes",
    }
    items = service.submit(repository, draft, TODAY).quarantine
    (item,) = [i for i in items if i.column_name == "diagnosis_code"]

    with pytest.raises(service.DecisionRejected, match="not allowed under the current risk"):
        service.resolve_quarantined(
            repository, item.use_case_id, item.item_id, "KEEP", "A. Novak", "Needed", TODAY
        )

    assert item in repository.list_quarantine(item.use_case_id)
