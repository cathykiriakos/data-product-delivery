"""The file record, the pre-filled intake, and the file's place in the lineage graph."""

from __future__ import annotations

import io
from datetime import date, datetime
from pathlib import Path

import pytest

from delivery.artifacts import lineage
from delivery.contracts import UseCaseIntake
from delivery.governance import flag_column
from delivery.governance.evaluate import evaluate
from delivery.persistence import InMemoryRepository
from delivery.pipeline import run_pipeline
from delivery.profiling import ProfileError
from delivery.services import intake as service
from delivery.services import runs

MESSY = Path(__file__).resolve().parents[2] / "fixtures" / "messy"
TODAY = date(2026, 12, 16)
FILES = ("registrar_students.csv", "retention_survey.csv", "Advising Contacts.csv")


@pytest.fixture(autouse=True)
def _in_tmp(in_tmp_cwd):
    """Artifacts are written relative to the working directory."""


@pytest.fixture
def draft() -> dict:
    draft = service.new_draft(datetime(2026, 12, 16, 9, 0, 0))
    draft["use_case_name"] = "Student retention study"
    return draft


def _upload(draft: dict, name: str, **details):
    return service.add_profiled_file(draft, name, (MESSY / name).read_bytes(), TODAY, **details)


def _columns(draft: dict, table: str) -> dict[str, dict]:
    return {r["column_name"]: r for r in draft["source_columns"] if r["table_name"] == table}


# --- the record ----------------------------------------------------------------------------


def test_an_upload_records_the_file_with_its_checksum_and_where_it_came_from(draft):
    profile = _upload(
        draft,
        "registrar_students.csv",
        supplier="Office of the Registrar",
        received_on="2026-12-01",
        agreement_reference="DUA-2026-014",
    )

    assert draft["source_files"] == [
        {
            "file_name": "registrar_students.csv",
            "sha256": profile.sha256,
            "size_bytes": profile.size_bytes,
            "format": "csv",
            "tables": ["registrar_students"],
            "row_count": 40,
            "profiled_on": "2026-12-16",
            "supplier": "Office of the Registrar",
            "received_on": "2026-12-01",
            "agreement_reference": "DUA-2026-014",
        }
    ]
    UseCaseIntake.model_validate(draft)  # the record meets the intake contract


def test_uploading_the_same_file_twice_records_it_once(draft):
    _upload(draft, "retention_survey.csv")
    _upload(draft, "retention_survey.csv", supplier="Institutional Research")

    assert [f["file_name"] for f in draft["source_files"]] == ["retention_survey.csv"]
    assert draft["source_files"][0]["supplier"] == "Institutional Research"
    assert [t["table_name"] for t in draft["source_tables"]] == ["retention_survey"]
    assert len(_columns(draft, "retention_survey")) == 6


def test_a_new_version_of_a_file_replaces_its_record(draft):
    old = _upload(draft, "retention_survey.csv").sha256
    data = (MESSY / "retention_survey.csv").read_bytes() + b"31,S1031,2026-10-30 10:00:00,4,true,\n"

    new = service.add_profiled_file(draft, "retention_survey.csv", data, TODAY).sha256

    assert new != old
    assert [f["sha256"] for f in draft["source_files"]] == [new]
    assert draft["source_files"][0]["row_count"] == 31


def _workbook(sheets: dict[str, list[list]]) -> bytes:
    openpyxl = pytest.importorskip("openpyxl")
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    for title, rows in sheets.items():
        sheet = workbook.create_sheet(title)
        for row in rows:
            sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_a_sheet_removed_from_a_new_version_of_a_workbook_leaves_the_draft(draft):
    students = [["student_id", "gpa"], ["S1", 3.5], ["S2", 2.75]]
    grades = [["student_id", "final_grade"], ["S1", "A"], ["S2", "B"]]
    first = _workbook({"Students": students, "Grades": grades})
    service.add_profiled_file(draft, "Registrar Export.xlsx", first, TODAY)
    assert {t["table_name"] for t in draft["source_tables"]} == {"students", "grades"}

    second = _workbook({"Students": students, "Term Grades": grades})
    service.add_profiled_file(draft, "Registrar Export.xlsx", second, TODAY)

    assert {t["table_name"] for t in draft["source_tables"]} == {"students", "term_grades"}
    assert {r["table_name"] for r in draft["source_columns"]} == {"students", "term_grades"}
    assert draft["source_files"][0]["tables"] == ["students", "term_grades"]


def test_a_file_that_cannot_be_profiled_leaves_the_draft_untouched(draft):
    with pytest.raises(ProfileError, match="empty.csv is empty"):
        service.add_profiled_file(draft, "empty.csv", b"", TODAY)

    assert draft["source_files"] == [] and draft["source_tables"] == []


def test_removing_the_table_removes_the_record_of_a_file_that_held_nothing_else(draft):
    _upload(draft, "retention_survey.csv")

    service.remove_source_table(draft, "retention_survey")

    assert draft["source_files"] == [] and draft["source_columns"] == []


def test_a_file_with_no_supplier_or_date_is_an_advisory_gap(draft):
    _upload(draft, "retention_survey.csv")
    _upload(draft, "registrar_students.csv", supplier="Registrar", received_on="2026-12-01")

    gaps = [g for g in evaluate(draft, TODAY).gaps if g.check == "source_files_documented"]

    assert [gap.issue for gap in gaps] == [
        "retention_survey.csv has no recorded supplier or received date."
    ]
    assert gaps[0].severity.value == "advisory"


# --- the pre-filled intake -----------------------------------------------------------------


def test_an_upload_prefills_the_table_and_its_columns(draft):
    _upload(draft, "registrar_students.csv", supplier="Office of the Registrar")

    assert draft["source_tables"] == [
        {
            "table_name": "registrar_students",
            "schema_name": "Office of the Registrar",
            "source_file": "registrar_students.csv",
            "row_count": 40,
        }
    ]
    assert draft["source_systems"] == [{"system_name": "Office of the Registrar"}]
    columns = _columns(draft, "registrar_students")
    assert columns["cumulative_gpa"] == {
        "table_name": "registrar_students",
        "column_name": "cumulative_gpa",
        "data_type": "DECIMAL(3,2)",
        "null_rate": 0.0,
        "distinct_count": 20,
    }
    # The first column that could be a key is offered as the key.
    assert [name for name, row in columns.items() if row.get("is_primary_key")] == ["student_id"]


def test_every_prefilled_value_can_be_edited_and_the_profile_stays(draft):
    _upload(draft, "retention_survey.csv")
    text = service.columns_as_text(draft, "retention_survey")
    assert text.splitlines()[:2] == ["response_id, INT, key", "student_id, VARCHAR"]

    edited = text.replace("response_id, INT, key", "response_id, BIGINT").replace(
        "student_id, VARCHAR", "student_id, VARCHAR, key"
    )
    edited = "\n".join(line for line in edited.splitlines() if not line.startswith("comments"))
    count = service.update_source_columns(draft, "retention_survey", edited)

    columns = _columns(draft, "retention_survey")
    assert count == 5 and "comments" not in columns
    assert columns["response_id"]["data_type"] == "BIGINT"
    assert "is_primary_key" not in columns["response_id"]
    assert columns["student_id"]["is_primary_key"] == "true"
    assert columns["student_id"]["distinct_count"] == 30  # what the profile found is kept


def test_a_suggestion_from_the_name_can_be_cleared(draft):
    _upload(draft, "registrar_students.csv")
    netid = _columns(draft, "registrar_students")["netid"]
    assert flag_column(netid).code == "STUDENT_ID"

    service.record_decision(netid, "NOT_SENSITIVE")

    assert flag_column(netid) is None


def test_a_suggestion_from_the_values_flags_the_column_and_leaves_it_out(draft):
    _upload(draft, "Advising Contacts.csv")
    ref = _columns(draft, "advising_contacts")["ref"]

    flag = flag_column(ref)

    assert ref["profiled_type"] == "GOVERNMENT_ID"
    assert (flag.code, flag.strategy.value, flag.decided) == ("GOVERNMENT_ID", "REMOVE", False)
    assert "advising_contacts.ref" in [c.label for c in service.sensitive_candidates(draft)]


# --- lineage -------------------------------------------------------------------------------


def test_the_lineage_graph_shows_each_file_upstream_of_its_source_table(draft):
    for name in FILES:
        _upload(draft, name)

    result = run_pipeline(draft["use_case_id"], draft, platform="postgresql")

    assert result.completed, result.state.errors
    graph = lineage.build_graph(
        draft["use_case_id"], result.state.agent_outputs["senior_data_engineering"]
    )
    assert graph.edge_set() >= {
        ("file.registrar_students.csv", "source.registrar_students"),
        ("file.retention_survey.csv", "source.retention_survey"),
        ("file.Advising Contacts.csv", "source.advising_contacts"),
    }
    nodes, edges = lineage.parse_graph_json(lineage.to_graph_json(graph))
    assert (nodes, edges) == lineage.parse_mermaid(lineage.to_mermaid(graph))
    document = lineage.to_graph_json(graph)
    assert '"node_type": "SOURCE_FILE"' in document


def test_an_intake_with_no_uploaded_file_has_no_file_node(student_use_case):
    result = run_pipeline(student_use_case["use_case_id"], student_use_case, platform="postgresql")

    graph = lineage.build_graph(
        student_use_case["use_case_id"], result.state.agent_outputs["senior_data_engineering"]
    )

    assert not [node for node in graph.nodes if node.startswith("file.")]


# --- the slice's verification ----------------------------------------------------------------


def test_three_extracts_become_a_submitted_sandbox_use_case_with_nothing_typed(draft, tmp_path):
    repository = InMemoryRepository()
    for name in FILES:
        _upload(draft, name)

    submission = service.submit(repository, draft, TODAY)
    events = list(
        runs.run_stored(repository, draft["use_case_id"], "postgresql", str(tmp_path), today=TODAY)
    )

    assert submission.intake.governance.tier.value == "sandbox"
    assert len(submission.intake.source_tables) == 3
    assert len(submission.intake.source_columns) == 22
    assert events[-1].result.completed, events[-1].result.state.errors
    (run,) = repository.list_runs(draft["use_case_id"])
    assert "file.retention_survey.csv" in run.lineage_nodes
    ddl = (tmp_path / draft["use_case_id"] / "sql" / "ddl_complete.sql").read_text(encoding="utf-8")
    assert "contact_date" in ddl
    assert "ref" not in {word.strip('",') for word in ddl.split()}  # quarantined, so left out
