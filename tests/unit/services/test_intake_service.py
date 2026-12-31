"""The intake service: review, drafts, submission, tables and column decisions."""

from __future__ import annotations

import copy
from datetime import date, datetime

import pytest

from delivery.contracts.governance import Tier
from delivery.persistence import InMemoryRepository, UseCaseNotFound
from delivery.services import intake as service

TODAY = date(2026, 12, 14)
NOW = datetime(2026, 12, 14, 9, 30, 5)


@pytest.fixture
def draft() -> dict:
    draft = service.new_draft(NOW)
    draft["use_case_name"] = "Student retention study"
    service.add_source_table(
        draft,
        "registrar",
        "students",
        "student_id, varchar, key\nssn\ncumulative_gpa, decimal(3,2)\nentry_term",
    )
    return draft


@pytest.fixture
def repository() -> InMemoryRepository:
    return InMemoryRepository()


# --- drafts -------------------------------------------------------------------------------


def test_new_draft_has_an_identifier_and_every_collection():
    draft = service.new_draft(NOW)

    assert draft["use_case_id"] == "UC-20261214-093005"
    assert all(draft[name] == [] for name in service.COLLECTIONS)


def test_review_of_a_draft_with_no_name_names_the_field():
    review = service.review(service.new_draft(NOW), TODAY)

    assert review.intake is None and review.report is None
    assert review.problems == ["Project name: String should have at least 1 character"]


def test_review_saves_nothing_and_reports_gaps(draft, repository):
    review = service.review(draft, TODAY)

    assert review.problems == []
    assert "owner_named" in [gap.check for gap in review.report.blocking]
    assert repository.list_use_cases() == []


def test_blank_form_fields_are_read_as_not_recorded(draft):
    draft["governance"].update(
        classification="",
        project_end_date="",
        owner={"name": "", "email": ""},
        requestor={"name": ""},
        domain_facts={"human_subjects": "unsure", "irb_expiry": "", "irb_determination": ""},
        agreements=[{"reference": "", "provider": "", "expiry": ""}],
    )

    review = service.review(draft, TODAY)

    assert review.problems == []
    governance = review.intake.governance
    assert governance.classification is None and governance.owner is None
    assert governance.requestor is None and governance.agreements == []


def test_a_fellow_without_a_sponsor_reviews_with_a_blocking_gap_not_a_problem(draft):
    draft["governance"]["requestor"] = {"name": "Mina Okafor"}
    draft["governance"]["domain_facts"] = {"requestor_role": "student_fellow"}

    review = service.review(draft, TODAY)

    assert review.problems == []
    assert "fellow_names_sponsor" in [gap.check for gap in review.report.blocking]


def test_a_date_that_is_not_a_date_is_rejected_with_the_field_named(draft):
    draft["governance"]["domain_facts"]["irb_expiry"] = "next June"

    [problem] = service.review(draft, TODAY).problems

    assert problem == "IRB expiration date: enter a date as YYYY-MM-DD"


def test_an_answer_that_is_not_an_option_is_rejected_with_the_options_listed(draft):
    draft["governance"]["domain_facts"]["irb_determination"] = "approved"

    [problem] = service.review(draft, TODAY).problems

    assert problem.startswith("The IRB's decision, as written in its letter: 'approved' is not one")


def test_saved_draft_loads_back_with_every_row(draft, repository):
    service.record_decision(draft["source_columns"][1], "REDACT")
    draft["governance"]["owner"] = {"name": "Dana Reyes", "email": "dreyes@example.edu"}
    service.save_draft(repository, draft)

    loaded = service.load_draft(repository, draft["use_case_id"])

    assert loaded["source_tables"] == draft["source_tables"]
    assert loaded["source_columns"] == draft["source_columns"]
    assert loaded["governance"]["owner"]["name"] == "Dana Reyes"
    assert loaded["governance"]["submitted_on"] is None
    assert all(name in loaded for name in service.COLLECTIONS)


def test_an_invalid_draft_is_not_saved(repository):
    with pytest.raises(service.IntakeRejected) as rejected:
        service.save_draft(repository, service.new_draft(NOW))

    assert rejected.value.problems[0].startswith("Project name")
    assert repository.list_use_cases() == []


def test_loading_a_missing_use_case_raises(repository):
    with pytest.raises(UseCaseNotFound):
        service.load_draft(repository, "UC-NOPE")


def test_without_a_database_nothing_is_saved_and_the_error_says_what_to_do(draft):
    for call in (
        lambda: service.save_draft(None, draft),
        lambda: service.submit(None, draft, TODAY),
        lambda: service.load_draft(None, "UC-1"),
    ):
        with pytest.raises(service.NoStorage) as error:
            call()
        assert "DATABASE_URL" in str(error.value)
    assert service.list_saved(None) == []


# --- submit -------------------------------------------------------------------------------


def test_submit_stores_a_sandbox_use_case_that_expires_ninety_days_out(draft, repository):
    submission = service.submit(repository, draft, TODAY)

    stored = repository.load_use_case(draft["use_case_id"])
    assert stored.governance.tier is Tier.SANDBOX
    assert stored.governance.submitted_on == TODAY
    assert submission.expires_on == date(2027, 3, 14)
    assert submission.report.use_case_id == draft["use_case_id"]


def test_gaps_never_stop_a_submission(draft, repository):
    submission = service.submit(repository, draft, TODAY)

    assert submission.report.blocking  # unsure answers, no owner, undecided columns
    assert len(repository.list_use_cases()) == 1


def test_submit_does_not_change_the_draft_it_was_given(draft, repository):
    before = copy.deepcopy(draft)

    service.submit(repository, draft, TODAY)

    assert draft == before


def test_submitting_again_keeps_the_first_date_and_the_expiry(draft, repository):
    service.submit(repository, draft, TODAY)
    edited = service.load_draft(repository, draft["use_case_id"])
    edited["description"] = "Now with a clearer question."

    again = service.submit(repository, edited, date(2027, 1, 20))

    assert again.intake.governance.submitted_on == TODAY
    assert again.expires_on == date(2027, 3, 14)
    assert repository.load_use_case(draft["use_case_id"]).description.startswith("Now with")


def test_a_rejected_draft_is_not_submitted(repository):
    with pytest.raises(service.IntakeRejected):
        service.submit(repository, service.new_draft(NOW), TODAY)

    assert repository.list_use_cases() == []


# --- tables ---------------------------------------------------------------------------------


def test_columns_are_read_one_per_line_with_optional_type_and_marker():
    rows = service.columns_from_text(
        "students", "student_id, varchar, key\n\n  ssn  \nadvisor_id,,join\ngpa\tdecimal(3,2)"
    )

    assert rows == [
        {
            "table_name": "students",
            "column_name": "student_id",
            "data_type": "VARCHAR",
            "is_primary_key": "true",
        },
        {"table_name": "students", "column_name": "ssn", "data_type": "VARCHAR"},
        {
            "table_name": "students",
            "column_name": "advisor_id",
            "data_type": "VARCHAR",
            "is_foreign_key": "true",
        },
        # the comma inside the type is part of the type
        {"table_name": "students", "column_name": "gpa", "data_type": "DECIMAL(3,2)"},
    ]


def test_adding_a_table_again_replaces_it(draft):
    count = service.add_source_table(draft, "registrar", "students", "student_id\nentry_term")

    assert count == 2
    assert [t["table_name"] for t in draft["source_tables"]] == ["students"]
    assert [c["column_name"] for c in draft["source_columns"]] == ["student_id", "entry_term"]
    assert draft["source_systems"] == [{"system_name": "registrar"}]


def test_removing_a_table_removes_its_columns(draft):
    service.add_source_table(draft, "survey", "responses", "response_id\nstudent_id")

    service.remove_source_table(draft, "students")

    assert [t["table_name"] for t in draft["source_tables"]] == ["responses"]
    assert {c["table_name"] for c in draft["source_columns"]} == {"responses"}


# --- column decisions -------------------------------------------------------------------------


def test_candidates_are_the_columns_a_person_should_look_at(draft):
    candidates = service.sensitive_candidates(draft)

    assert [c.label for c in candidates] == [
        "students.student_id",
        "students.ssn",
        "students.cumulative_gpa",
    ]
    assert [c.flag.decided for c in candidates] == [False, False, False]


def test_a_column_marked_not_sensitive_stays_listed_so_the_decision_can_be_changed(draft):
    student_id = draft["source_columns"][0]
    service.record_decision(student_id, "NOT_SENSITIVE")

    [candidate] = [c for c in service.sensitive_candidates(draft) if c.row is student_id]

    assert candidate.flag is None
    assert service.recorded_decision(student_id) == "NOT_SENSITIVE"


def test_recording_and_clearing_a_decision(draft):
    gpa = draft["source_columns"][2]

    service.record_decision(gpa, "KEEP", " Registrar, A. Novak ", " The outcome under study ")
    assert gpa["masking_strategy"] == "KEEP"
    assert (gpa["decision_by"], gpa["decision_reason"]) == (
        "Registrar, A. Novak",
        "The outcome under study",
    )
    assert service.recorded_decision(gpa) == "KEEP"

    service.record_decision(gpa, "")
    assert not {"masking_strategy", "decision_by", "decision_reason", "sensitivity"} & set(gpa)


def test_changing_a_decision_keeps_an_owners_restricted_mark():
    row = {"table_name": "t", "column_name": "advising_notes", "sensitivity": "RESTRICTED"}

    service.record_decision(row, "REDACT")

    assert row["sensitivity"] == "RESTRICTED" and row["masking_strategy"] == "REDACT"


def test_a_decision_changes_what_the_review_finds(draft):
    def undecided() -> int:
        report = service.review(draft, TODAY).report
        return [gap.check for gap in report.gaps].count("restricted_columns_decided")

    assert undecided() == 2  # ssn and cumulative_gpa

    service.record_decision(draft["source_columns"][1], "REMOVE")
    service.record_decision(draft["source_columns"][2], "REDACT")

    assert undecided() == 0


def test_a_fellow_with_no_name_entered_reviews_without_an_error(draft):
    """The unnamed requester is dropped by the form; the fellow checks must not reach for it."""
    draft["governance"]["requestor"] = {"name": ""}
    draft["governance"]["domain_facts"] = {"requestor_role": "student_fellow"}

    review = service.review(draft, TODAY)

    assert review.problems == []
    checks = {gap.check for gap in review.report.gaps}
    assert {"fellow_names_sponsor", "fellow_access_end_date"} <= checks
