"""Intake, pipeline, artifacts and the seed data share one definition of sensitivity."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

from nidata.artifacts import ddl
from nidata.artifacts.dialect import Dialect, Target
from nidata.governance import (
    SENSITIVITY_TYPES,
    MaskStrategy,
    Sensitivity,
    flag_column,
)
from nidata.pipeline import run_pipeline

REPO_ROOT = Path(__file__).resolve().parents[3]
POSTGRES = Target(Dialect.POSTGRES)


@pytest.fixture(autouse=True)
def _in_tmp(in_tmp_cwd):
    """Artifacts are written relative to the working directory."""


def _engineering(use_case: dict) -> dict:
    result = run_pipeline(use_case["use_case_id"], use_case, platform="postgresql")
    assert result.completed, result.state.errors
    return result.state.agent_outputs["senior_data_engineering"]


# --- flag_column: the suggestion and the owner's overrides ---------------------------


def test_name_gives_a_suggested_flag():
    flag = flag_column({"column_name": "Student_ID"})

    assert (flag.column_name, flag.code, flag.source) == ("student_id", "STUDENT_ID", "suggested")
    assert flag.strategy is MaskStrategy.HASH


def test_ordinary_column_has_no_flag():
    assert flag_column({"column_name": "course_code"}) is None
    assert flag_column({"column_name": ""}) is None
    assert flag_column({}) is None


def test_owner_can_clear_a_suggestion():
    assert flag_column({"column_name": "grade", "sensitivity": "cleared"}) is None


def test_owner_can_mark_a_column_the_name_does_not_suggest():
    flag = flag_column({"column_name": "advising_notes", "sensitivity": "restricted"})

    assert flag.code == "OWNER_MARKED"
    assert flag.sensitivity is Sensitivity.RESTRICTED
    assert flag.strategy is MaskStrategy.NONE
    assert flag.source == "owner"


def test_owner_can_raise_the_sensitivity_of_a_suggested_column():
    flag = flag_column({"column_name": "email", "sensitivity": "RESTRICTED"})

    assert flag.code == "EMAIL"
    assert flag.sensitivity is Sensitivity.RESTRICTED
    assert flag.strategy is MaskStrategy.HASH  # the type's default still applies
    assert flag.source == "owner"


def test_owner_can_choose_the_masking_strategy():
    flag = flag_column({"column_name": "email", "masking_strategy": "redact"})

    assert flag.strategy is MaskStrategy.REDACT
    assert flag.source == "suggested"


def test_unrecognized_override_values_are_ignored():
    row = {"column_name": "email", "sensitivity": "secret", "masking_strategy": "rot13"}
    flag = flag_column(row)

    assert flag.sensitivity is Sensitivity.CONFIDENTIAL
    assert flag.strategy is MaskStrategy.HASH


# --- intake and artifacts agree ----------------------------------------------------------


def test_intake_flag_matches_the_flag_the_artifacts_carry(student_use_case):
    by_column = {
        (flag["table_name"], flag["column_name"]): flag
        for flag in _engineering(student_use_case)["sensitive_columns"]
    }

    for column in student_use_case["source_columns"]:
        intake_flag = flag_column(column)
        key = (f"{column['table_name']}_cleaned", column["column_name"])
        if intake_flag is None:
            assert key not in by_column
        else:
            assert by_column[key]["sensitivity_type"] == intake_flag.code
            assert by_column[key]["strategy"] == intake_flag.strategy
            assert by_column[key]["sensitivity"] == intake_flag.sensitivity


def test_student_id_is_flagged_the_same_everywhere(student_use_case):
    flags = [
        flag
        for flag in _engineering(student_use_case)["sensitive_columns"]
        if flag["column_name"] == "student_id"
    ]

    assert len(flags) == 3  # one per table that carries it
    assert {flag["sensitivity_type"] for flag in flags} == {"STUDENT_ID"}
    assert flag_column({"column_name": "student_id"}).code == "STUDENT_ID"


def test_cleared_column_is_not_masked_in_the_view(student_use_case):
    term = next(c for c in student_use_case["source_columns"] if c["column_name"] == "final_grade")
    term["sensitivity"] = "CLEARED"
    outputs = run_pipeline("UC-STU-001", student_use_case, platform="postgresql").state
    statements = ddl.render_statements(
        POSTGRES,
        outputs.agent_outputs["data_architect"],
        outputs.agent_outputs["data_modeling"],
        outputs.agent_outputs["senior_data_engineering"],
    )

    view = next(s.sql for s in statements if s.name == "silver.enrollments_cleaned_masked")

    assert '    "final_grade"' in view
    assert 'AS "final_grade"' not in view


def test_owner_marked_column_with_a_strategy_is_masked(student_use_case):
    student_use_case["source_columns"].append(
        {
            "table_name": "survey_responses",
            "column_name": "free_text",
            "data_type": "TEXT",
            "sensitivity": "RESTRICTED",
            "masking_strategy": "REDACT",
        }
    )
    result = run_pipeline("UC-STU-001", student_use_case, platform="postgresql", output_dir="out")

    script = Path(result.artifacts["ddl_script"]).read_text(encoding="utf-8")
    summary = Path(result.artifacts["executive_summary"]).read_text(encoding="utf-8")

    assert "'[REDACTED]' AS \"free_text\"" in script
    assert "| survey_responses_cleaned | free_text | Marked by the data owner | RESTRICTED |" in (
        summary
    )


def test_column_with_no_strategy_passes_through_and_the_report_says_so(student_use_case):
    student_use_case["source_columns"].append(
        {"table_name": "students", "column_name": "advising_notes", "sensitivity": "RESTRICTED"}
    )

    result = run_pipeline("UC-STU-001", student_use_case, platform="postgresql", output_dir="out")

    assert result.completed, result.state.errors
    script = Path(result.artifacts["ddl_script"]).read_text(encoding="utf-8")
    report = Path(result.artifacts["validation_report"]).read_text(encoding="utf-8")
    assert '    "advising_notes"' in script
    assert "1 left unmasked with no strategy chosen" in report


# --- the seed table mirrors the types ------------------------------------------------------


def test_bi_metadata_seed_matches_the_sensitivity_types():
    sql = (REPO_ROOT / "docker/docker/bi_metadata_schema.sql").read_text(encoding="utf-8")
    block = sql[sql.index("INSERT INTO ref_pii_types") :]
    block = block[: block.index("ON CONFLICT")]
    rows = re.findall(r"\('([A-Z_]+)', '([^']+)', '([A-Z]+)', '([A-Z0-9_]+)',", block)

    expected = [
        (entry.code, entry.label, entry.sensitivity.value, entry.strategy.value)
        for entry in SENSITIVITY_TYPES
    ]
    assert rows == expected


# --- what U5 deleted stays deleted ---------------------------------------------------------


@pytest.mark.parametrize(
    "module",
    [
        "intake_validator",
        "completion_scorer",
        "gatekeeper_summary",
        "intake_gate_integration",
        "admin_override",
        "intake_gate_config",
        "ui_guides",
        "source_discovery_agent",
    ],
)
def test_intake_gate_module_is_gone(module):
    assert importlib.util.find_spec(module) is None
    assert not (REPO_ROOT / "docker" / "app" / f"{module}.py").exists()


def test_knowledge_graph_has_no_approver_constraint():
    import agent_knowledge_graph as graph

    names = {member.name for member in graph.ConstraintType} | {
        member.name for member in graph.EdgeType
    }

    assert not any("APPROV" in name for name in names)
    assert not hasattr(graph.AgentKnowledgeGraph, "check_approver_constraint")


def test_knowledge_graph_constraint_checks_still_run():
    import agent_knowledge_graph as graph

    checks = graph.AgentKnowledgeGraph("UC-1").run_all_constraint_checks()

    assert [check.constraint_type.name for check in checks] == [
        "PK_DEFINED",
        "FK_DOCUMENTED",
        "DQ_RULE_EXISTS",
        "OWNER_ASSIGNED",
        "M2M_MAPPING_VALID",
    ]
