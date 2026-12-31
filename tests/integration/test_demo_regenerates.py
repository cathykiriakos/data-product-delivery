"""The student retention demo: built by the code, from its extracts, the same every time."""

from __future__ import annotations

import json
from datetime import date

import pytest

from delivery import demo
from delivery.artifacts.lineage import parse_graph_json
from delivery.contracts.governance import Severity
from delivery.governance import flag_column
from delivery.governance.evaluate import evaluate
from delivery.persistence import InMemoryRepository
from delivery.profiling import profile_file
from delivery.services import quarantine as quarantine_service

TODAY = date(2026, 12, 14)
USE_CASE_ID = "UC-STU-2026-001"


@pytest.fixture(autouse=True)
def _in_tmp(in_tmp_cwd):
    """Artifacts and the feedback log are written relative to the working directory."""


@pytest.fixture(scope="module")
def intake():
    return demo.build_intake()


# --- the demo regenerates ----------------------------------------------------------------


def test_the_committed_intake_and_golden_artifacts_are_what_the_code_generates():
    assert demo.differences() == []


def test_the_check_command_passes_and_names_a_file_that_has_drifted(demo_dir, tmp_path, capsys):
    assert demo.main(["--check"]) == 0

    copy = tmp_path / "demo"
    (copy / "extracts").mkdir(parents=True)
    (copy / "demo.yaml").write_bytes((demo_dir / "demo.yaml").read_bytes())
    for extract in (demo_dir / "extracts").iterdir():
        (copy / "extracts" / extract.name).write_bytes(extract.read_bytes())
    (copy / "intake.json").write_text("{}", encoding="utf-8")

    assert demo.main(["--check", "--dir", str(copy)]) == 1
    out = capsys.readouterr().out
    assert "Out of date: intake.json" in out and "Out of date: golden/graph.json" in out

    assert demo.main(["--write", "--dir", str(copy)]) == 0
    assert demo.differences(copy) == []


def test_one_command_writes_validated_artifacts(tmp_path, capsys):
    assert demo.main(["--output-dir", str(tmp_path / "out")]) == 0

    report = json.loads(
        (tmp_path / "out" / USE_CASE_ID / "validation_report.json").read_text(encoding="utf-8")
    )
    assert report["passed"] is True
    assert "Status: COMPLETED" in capsys.readouterr().out


@pytest.mark.parametrize("platform", ["postgres", "databricks"])
def test_the_demo_runs_on_both_platforms(intake, tmp_path, platform):
    result = demo.generate(intake, tmp_path, platform)

    assert result.completed, result.state.errors


# --- every table and column comes from a file ----------------------------------------------


def test_no_table_or_column_is_typed_by_hand(intake, demo_dir):
    profiled = {}
    for extract in sorted((demo_dir / "extracts").iterdir()):
        for table in profile_file(extract.name, extract.read_bytes()).tables:
            profiled[table.table_name] = [column.name for column in table.columns]

    assert len(profiled) == 4
    for table in intake.source_tables:
        columns = [
            column["column_name"]
            for column in intake.source_columns
            if column["table_name"] == table["table_name"]
        ]
        assert columns == profiled[table["table_name"]]
    assert sorted(t["table_name"] for t in intake.source_tables) == sorted(profiled)


def test_every_file_is_recorded_with_where_it_came_from(intake):
    files = {record.file_name: record for record in intake.source_files}

    assert sorted(files) == [
        "advising_contacts.csv",
        "belonging_survey.csv",
        "registrar_enrollment.csv",
        "registrar_grades.csv",
    ]
    assert all(len(record.sha256) == 64 and record.supplier for record in files.values())
    assert files["registrar_grades.csv"].agreement_reference == "DUA-2026-014"


def test_the_lineage_graph_starts_at_the_files(demo_dir):
    nodes, edges = parse_graph_json((demo_dir / "golden" / "graph.json").read_text("utf-8"))

    assert ("file.belonging_survey.csv", "source.belonging_survey") in edges
    assert {n for n in nodes if n.startswith("file.")} == {
        "file.advising_contacts.csv",
        "file.belonging_survey.csv",
        "file.registrar_enrollment.csv",
        "file.registrar_grades.csv",
    }


def test_the_graph_explorer_loads_the_generated_graph(demo_dir):
    # The explorer reads graph.json with this class. A node type it does not know
    # makes it fall back, without a word, to a graph with no files in it.
    from agent_knowledge_graph import AgentKnowledgeGraph, NodeType

    text = (demo_dir / "golden" / "graph.json").read_text(encoding="utf-8")
    graph = AgentKnowledgeGraph.from_json(text)

    nodes, edges = parse_graph_json(text)
    assert len(graph.nodes) == len(nodes) and len(graph.edges) == len(edges)
    files = [node for node in graph.nodes.values() if node.node_type is NodeType.SOURCE_FILE]
    assert len(files) == 4


# --- governance ------------------------------------------------------------------------------


def _flag(intake, table, column):
    row = next(
        row
        for row in intake.source_columns
        if (row["table_name"], row["column_name"]) == (table, column)
    )
    return flag_column(row)


def test_registrar_columns_are_flagged_as_education_records(intake):
    assert _flag(intake, "registrar_grades", "final_grade").code == "EDUCATION_RECORD"
    assert _flag(intake, "registrar_grades", "term_gpa").code == "EDUCATION_RECORD"
    assert _flag(intake, "registrar_enrollment", "student_id").code == "STUDENT_ID"
    assert intake.governance.fact("contains_education_records") == "yes"


def test_the_survey_is_covered_by_a_current_irb_protocol(intake):
    report = evaluate(intake, TODAY)

    assert intake.governance.fact("irb_protocol") == "IRB24-0917"
    assert not {"irb_current", "irb_determination_recorded", "agreements_current"} & {
        gap.check for gap in report.gaps
    }


def test_the_only_thing_blocking_promotion_is_the_undecided_ssn_column(intake):
    gaps = evaluate(intake, TODAY).gaps
    blocking = [gap for gap in gaps if gap.severity is Severity.BLOCKS_PROMOTION]

    assert [gap.check for gap in blocking] == ["restricted_columns_decided"]
    assert "registrar_enrollment.ssn" in blocking[0].issue


def test_the_ssn_column_is_left_out_and_quarantined(intake, demo_dir):
    ddl = (demo_dir / "golden" / "ddl_complete.sql").read_text(encoding="utf-8")
    assert '"ssn"' not in ddl and '"student_id"' in ddl

    (item,) = quarantine_service.sync(InMemoryRepository(), intake, TODAY)
    assert (item.label, item.sensitivity_type) == ("registrar_enrollment.ssn", "GOVERNMENT_ID")
    assert item.notices[0].recipients == [
        "Dana Reyes <dreyes@example.edu>",
        "Data engineering team",
    ]


def test_a_recorded_decision_changes_the_design(intake, demo_dir):
    ddl = (demo_dir / "golden" / "ddl_complete.sql").read_text(encoding="utf-8")

    assert _flag(intake, "registrar_grades", "final_grade").strategy.value == "REDACT"
    assert _flag(intake, "registrar_grades", "term_gpa").strategy.value == "KEEP"
    assert "masked" in ddl.lower()
