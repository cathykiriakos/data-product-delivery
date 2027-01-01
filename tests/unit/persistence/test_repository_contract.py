"""What every repository must do, run against each implementation of the port."""

from __future__ import annotations

from datetime import date

import pytest

from delivery.contracts import QuarantineItem, UseCaseIntake
from delivery.persistence import (
    ReferenceValue,
    Repository,
    RunSnapshot,
    UseCaseNotFound,
    stored_use_case,
)


def _intake(data: dict, **changes) -> UseCaseIntake:
    return UseCaseIntake.model_validate({**data, **changes})


def _run(run_id: str = "run-1", use_case_id: str = "UC-STU-001", **changes) -> RunSnapshot:
    values = {
        "run_id": run_id,
        "use_case_id": use_case_id,
        "platform": "postgres",
        "status": "COMPLETED",
        "started_at": "2026-12-14T09:00:00",
        "completed_at": "2026-12-14T09:00:05",
        "errors": (),
        "run_record": {"run_id": run_id, "input_hash": "a" * 64, "code_commit": "abc1234"},
        "artifacts": (
            ("ddl_complete.sql", "out/UC-STU-001/sql/ddl_complete.sql", 4096),
            ("graph.json", "out/UC-STU-001/graph.json", 512),
        ),
        "sensitive_columns": (
            {
                "table_name": "students_cleaned",
                "column_name": "cumulative_gpa",
                "sensitivity_type": "EDUCATION_RECORD",
                "sensitivity": "RESTRICTED",
                "strategy": "REDACT",
                "source": "suggested",
                "decided": "True",
                "decided_by": "Registrar, A. Novak",
                "reason": "Not needed for the study",
            },
            {
                "table_name": "students_cleaned",
                "column_name": "student_id",
                "sensitivity_type": "STUDENT_ID",
                "sensitivity": "CONFIDENTIAL",
                "strategy": "HASH",
                "source": "suggested",
                "decided": "False",
                "decided_by": "",
                "reason": "",
            },
        ),
        "lineage_nodes": ("bronze.students_raw", "source.students"),
        "lineage_edges": (("source.students", "bronze.students_raw"),),
    }
    return RunSnapshot(**{**values, **changes})


def _feedback(miss_id: str, use_case_id: str = "UC-STU-001", **changes) -> dict:
    record = {
        "miss_id": miss_id,
        "workflow_id": "run-1",
        "use_case_id": use_case_id,
        "agent_name": "bsa",
        "category": "USER_FEEDBACK",
        "severity": "MEDIUM",
        "description": "User feedback for bsa",
        "expected_outcome": "User-defined correction",
        "actual_outcome": "Agent output did not meet user expectations",
        "root_cause": "",
        "remediation": "",
        "user_feedback": "Stories are too coarse",
        "created_at": "2026-12-14T09:00:00",
        "resolved": False,
        "resolved_at": None,
        "resolution_notes": "",
    }
    return {**record, **changes}


def test_implementation_satisfies_the_port(repository):
    assert isinstance(repository, Repository)


# --- use cases -------------------------------------------------------------------


def test_saved_intake_loads_back_equal(repository, governed_use_case):
    intake = _intake(governed_use_case)

    repository.save_use_case(intake)

    assert repository.load_use_case("UC-STU-001") == intake


def test_intake_with_no_governance_block_round_trips(repository, minimal_use_case):
    intake = _intake(minimal_use_case)

    repository.save_use_case(intake)

    assert repository.load_use_case("UC-MIN-001") == intake


def test_saving_twice_updates_and_creates_no_duplicate(repository, student_use_case):
    repository.save_use_case(_intake(student_use_case))
    repository.save_use_case(_intake(student_use_case, use_case_name="Renamed study"))

    summaries = repository.list_use_cases()

    assert [s.use_case_id for s in summaries] == ["UC-STU-001"]
    assert summaries[0].use_case_name == "Renamed study"
    assert repository.load_use_case("UC-STU-001").use_case_name == "Renamed study"


def test_loading_an_unknown_identifier_raises_not_found(repository):
    with pytest.raises(UseCaseNotFound) as error:
        repository.load_use_case("UC-NOPE")

    assert error.value.use_case_id == "UC-NOPE"
    assert "UC-NOPE" in str(error.value)


def test_stored_use_case_returns_none_for_missing_and_a_dict_for_present(
    repository, student_use_case
):
    assert stored_use_case(repository, "UC-STU-001") is None
    assert stored_use_case(None, "UC-STU-001") is None

    repository.save_use_case(_intake(student_use_case))
    data = stored_use_case(repository, "UC-STU-001")

    assert data["use_case_name"] == "Student retention study"
    assert len(data["source_columns"]) == 20
    assert data["governance"]["tier"] == "sandbox"


def test_use_cases_are_listed_most_recently_updated_first(
    repository, student_use_case, minimal_use_case
):
    repository.save_use_case(_intake(student_use_case))
    repository.save_use_case(_intake(minimal_use_case))
    assert [s.use_case_id for s in repository.list_use_cases()] == ["UC-MIN-001", "UC-STU-001"]

    repository.save_use_case(_intake(student_use_case))
    assert [s.use_case_id for s in repository.list_use_cases()] == ["UC-STU-001", "UC-MIN-001"]


def test_summary_carries_the_governance_projections(
    repository, governed_use_case, minimal_use_case
):
    repository.save_use_case(_intake(governed_use_case))
    repository.save_use_case(_intake(minimal_use_case))

    bare, governed = repository.list_use_cases()

    assert governed.tier == "sandbox"
    assert governed.owner_name == "Dana Reyes"
    assert governed.classification == "RESTRICTED"
    assert governed.submitted_on == date(2026, 12, 1)
    assert governed.expires_on == date(2027, 8, 31)  # the agreement, before the IRB date
    assert (bare.owner_name, bare.classification, bare.submitted_on) == (None, None, None)
    assert bare.expires_on is None


def test_empty_repository_lists_nothing(repository):
    assert repository.list_use_cases() == []


def test_deleting_a_use_case_removes_its_runs_and_feedback(
    repository, student_use_case, minimal_use_case
):
    repository.save_use_case(_intake(student_use_case))
    repository.save_use_case(_intake(minimal_use_case))
    repository.save_run(_run())
    repository.save_run(_run("run-min", "UC-MIN-001"))
    repository.save_feedback(_feedback("MISS_1"))

    repository.delete_use_case("UC-STU-001")

    assert [s.use_case_id for s in repository.list_use_cases()] == ["UC-MIN-001"]
    assert repository.list_runs("UC-STU-001") == []
    assert repository.load_feedback("UC-STU-001") == []
    assert len(repository.list_runs("UC-MIN-001")) == 1


# --- runs --------------------------------------------------------------------------


def test_saved_run_lists_back_equal(repository):
    run = _run()

    repository.save_run(run)

    assert repository.list_runs("UC-STU-001") == [run]


def test_failed_run_keeps_its_errors_and_has_no_run_record(repository):
    run = _run(
        status="FAILED",
        errors=("Data Modeling Agent: output failed its contract",),
        run_record=None,
        artifacts=(),
        sensitive_columns=(),
        lineage_nodes=(),
        lineage_edges=(),
    )

    repository.save_run(run)

    assert repository.list_runs("UC-STU-001") == [run]


def test_saving_a_run_again_replaces_it_and_its_children(repository):
    repository.save_run(_run())
    replacement = _run(artifacts=(("graph.json", "out/UC-STU-001/graph.json", 600),))

    repository.save_run(replacement)

    assert repository.list_runs("UC-STU-001") == [replacement]


def test_runs_are_listed_most_recent_first_and_per_use_case(repository):
    repository.save_run(_run("run-1", started_at="2026-12-14T09:00:00"))
    repository.save_run(_run("run-2", started_at="2026-12-14T10:00:00"))
    repository.save_run(_run("run-other", "UC-MIN-001"))

    assert [r.run_id for r in repository.list_runs("UC-STU-001")] == ["run-2", "run-1"]
    assert repository.list_runs("UC-NOPE") == []


# --- feedback ------------------------------------------------------------------------


def test_saved_feedback_loads_back_oldest_first(repository):
    repository.save_feedback(_feedback("MISS_2", created_at="2026-12-14T10:00:00"))
    repository.save_feedback(_feedback("MISS_1", created_at="2026-12-14T09:00:00"))
    repository.save_feedback(_feedback("MISS_X", "UC-MIN-001"))

    loaded = repository.load_feedback("UC-STU-001")

    assert [r["miss_id"] for r in loaded] == ["MISS_1", "MISS_2"]
    assert loaded[0] == _feedback("MISS_1", created_at="2026-12-14T09:00:00")


def test_saving_feedback_again_replaces_the_record(repository):
    repository.save_feedback(_feedback("MISS_1"))
    resolved = _feedback(
        "MISS_1", resolved=True, resolved_at="2026-12-15T08:00:00", resolution_notes="Split"
    )

    repository.save_feedback(resolved)

    assert repository.load_feedback("UC-STU-001") == [resolved]


# --- quarantine ------------------------------------------------------------------------


def _quarantined(column: str, use_case_id: str = "UC-STU-001", **changes) -> QuarantineItem:
    values = {
        "item_id": f"{use_case_id}:students.{column}",
        "use_case_id": use_case_id,
        "table_name": "students",
        "column_name": column,
        "sensitivity_type": "GOVERNMENT_ID",
        "reason": "A government identifier with no recorded decision.",
        "opened_on": date(2026, 12, 16),
        "acknowledge_by": date(2026, 12, 19),
        "resolve_by": date(2026, 12, 30),
        "notices": [
            {
                "kind": "OPENED",
                "sent_on": date(2026, 12, 16),
                "recipients": ["Dr. Imani Okafor <iokafor@example.edu>"],
                "message": "students.ssn is restricted and has no recorded decision.",
            }
        ],
    }
    return QuarantineItem.model_validate({**values, **changes})


def test_saved_quarantine_records_load_back_equal_earliest_decision_date_first(repository):
    later = _quarantined("ssn")
    sooner = _quarantined("passport_number", resolve_by=date(2026, 12, 21))
    elsewhere = _quarantined("ssn", use_case_id="UC-OTHER")

    repository.save_quarantine([later, sooner, elsewhere])

    assert repository.list_quarantine("UC-STU-001") == [sooner, later]
    assert repository.list_quarantine() == [sooner, elsewhere, later]
    assert repository.list_quarantine("UC-NONE") == []


def test_saving_a_quarantine_record_again_replaces_it(repository):
    item = _quarantined("ssn")
    repository.save_quarantine([item])
    seen = QuarantineItem.model_validate(
        {
            **item.model_dump(),
            "status": "ACKNOWLEDGED",
            "acknowledged_by": "Lee Park",
            "acknowledged_on": date(2026, 12, 17),
        }
    )

    repository.save_quarantine([seen])

    assert repository.list_quarantine("UC-STU-001") == [seen]


def test_deleting_a_use_case_removes_its_quarantine_records(repository, student_use_case):
    repository.save_use_case(_intake(student_use_case))
    use_case_id = student_use_case["use_case_id"]
    kept = _quarantined("ssn", use_case_id="UC-OTHER")
    repository.save_quarantine([_quarantined("ssn", use_case_id=use_case_id), kept])

    repository.delete_use_case(use_case_id)

    assert repository.list_quarantine() == [kept]


# --- reference lists -------------------------------------------------------------------


def test_reference_list_is_returned_in_order(repository):
    repository.replace_reference_list(
        "units",
        [ReferenceValue("LAB", "Lab", 2), ReferenceValue("SCHOOL", "School or College", 1)],
    )

    assert repository.list_reference("units") == [
        ReferenceValue("SCHOOL", "School or College", 1),
        ReferenceValue("LAB", "Lab", 2),
    ]


def test_replacing_a_reference_list_drops_the_old_values(repository):
    repository.replace_reference_list("units", [ReferenceValue("LAB", "Lab", 1)])
    repository.replace_reference_list("roles", [ReferenceValue("PI", "PI", 1)])

    repository.replace_reference_list("units", [ReferenceValue("LIBRARY", "Library", 1)])

    assert [v.code for v in repository.list_reference("units")] == ["LIBRARY"]
    assert [v.code for v in repository.list_reference("roles")] == ["PI"]


def test_unknown_reference_list_is_empty(repository):
    assert repository.list_reference("nope") == []


# --- schema --------------------------------------------------------------------------------


def test_applying_the_schema_again_keeps_stored_data(repository, student_use_case):
    repository.save_use_case(_intake(student_use_case))

    repository.apply_schema()

    assert [s.use_case_id for s in repository.list_use_cases()] == ["UC-STU-001"]


def test_recreating_the_schema_drops_stored_data(repository, student_use_case):
    repository.save_use_case(_intake(student_use_case))
    repository.replace_reference_list("units", [ReferenceValue("LAB", "Lab", 1)])

    repository.apply_schema(recreate=True)

    assert repository.list_use_cases() == []
    assert repository.list_reference("units") == []
