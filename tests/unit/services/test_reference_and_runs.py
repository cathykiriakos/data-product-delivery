"""The reference list service and the run service."""

from __future__ import annotations

import pytest

from delivery.contracts import UseCaseIntake
from delivery.persistence import InMemoryRepository, UseCaseNotFound
from delivery.pipeline.events import PipelineFinished
from delivery.services import reference, runs

CONFIG = {"reference_data": {"units": ["Lab", "Registrar"]}}


@pytest.fixture
def repository() -> InMemoryRepository:
    return InMemoryRepository()


# --- reference lists ---------------------------------------------------------------------------


def test_pick_list_falls_back_to_the_configuration_file(repository):
    assert [v.label for v in reference.pick_list(None, CONFIG, "units")] == ["Lab", "Registrar"]
    assert [v.label for v in reference.pick_list(repository, CONFIG, "units")] == [
        "Lab",
        "Registrar",
    ]
    assert reference.pick_list(repository, {}, "units") == []


def test_adding_a_value_keeps_the_configured_ones_and_puts_it_last(repository):
    added = reference.add_value(repository, CONFIG, "units", "  Center for Applied AI ")

    assert (added.code, added.label) == ("CENTER_FOR_APPLIED_AI", "Center for Applied AI")
    assert [v.label for v in repository.list_reference("units")] == [
        "Lab",
        "Registrar",
        "Center for Applied AI",
    ]


def test_a_duplicate_or_an_empty_value_is_refused(repository):
    with pytest.raises(reference.DuplicateValue):
        reference.add_value(repository, CONFIG, "units", "lab")
    with pytest.raises(ValueError, match="needs a name"):
        reference.add_value(repository, CONFIG, "units", "   ")

    assert repository.list_reference("units") == []


def test_removing_a_value(repository):
    reference.remove_value(repository, CONFIG, "units", "LAB")

    assert [v.label for v in repository.list_reference("units")] == ["Registrar"]


# --- runs --------------------------------------------------------------------------------------


def test_run_stored_runs_the_stored_intake_and_records_the_run(
    student_use_case, repository, tmp_path
):
    repository.save_use_case(UseCaseIntake.model_validate(student_use_case))

    events = list(
        runs.run_stored(repository, "UC-STU-001", "postgres", str(tmp_path), {"x": 1})
    )

    assert isinstance(events[-1], PipelineFinished) and events[-1].result.completed
    [run] = runs.runs_of(repository, "UC-STU-001")
    assert run.status == "COMPLETED" and run.platform == "postgres"
    assert (tmp_path / "UC-STU-001" / "sql" / "ddl_complete.sql").is_file()


def test_run_stored_never_runs_on_a_made_up_intake(repository, tmp_path):
    with pytest.raises(UseCaseNotFound):
        list(runs.run_stored(repository, "UC-NOPE", "postgres", str(tmp_path)))

    assert list(tmp_path.iterdir()) == []
    assert runs.runs_of(repository, "UC-NOPE") == []
    assert runs.runs_of(None, "UC-NOPE") == []
