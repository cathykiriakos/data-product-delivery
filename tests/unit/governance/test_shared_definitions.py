"""Intake, pipeline, artifacts and the seed data share one definition of sensitivity."""

from __future__ import annotations

import importlib.util
import json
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
    assert flag.decided is False  # a default, not a choice


@pytest.mark.parametrize(
    ("written", "code"),
    [("dateOfBirth", "DATE_OF_BIRTH"), ("studentId", "STUDENT_ID"), ("SSNValue", "GOVERNMENT_ID")],
)
def test_a_camel_case_name_is_flagged_like_its_snake_case_form(written, code):
    flag = flag_column({"column_name": written})

    assert flag is not None, written
    assert (flag.column_name, flag.code) == (written.lower(), code)


def test_ordinary_column_has_no_flag():
    assert flag_column({"column_name": "course_code"}) is None
    assert flag_column({"column_name": ""}) is None
    assert flag_column({}) is None


def test_a_confidential_suggestion_can_be_marked_not_sensitive():
    assert flag_column({"column_name": "cell_type", "sensitivity": "not_sensitive"}) is None


def test_a_restricted_suggestion_stands_until_a_name_and_reason_are_recorded():
    row = {"column_name": "sat_fat", "sensitivity": "NOT_SENSITIVE"}
    flag = flag_column(row)

    assert flag.code == "EDUCATION_RECORD"
    assert flag.decided is False
    assert "needs a name and a reason" in flag.problem

    row.update(decision_by="D. Reyes", decision_reason="Saturated fat, a nutrition measure")
    assert flag_column(row) is None


def test_owner_can_mark_a_column_the_name_does_not_suggest():
    flag = flag_column({"column_name": "advising_notes", "sensitivity": "restricted"})

    assert flag.code == "OWNER_MARKED"
    assert flag.sensitivity is Sensitivity.RESTRICTED
    assert flag.strategy is MaskStrategy.REMOVE  # left out until someone decides
    assert flag.decided is False
    assert flag.source == "owner"


def test_owner_can_raise_the_sensitivity_of_a_suggested_column():
    flag = flag_column({"column_name": "email", "sensitivity": "RESTRICTED"})

    assert flag.code == "EMAIL"
    assert flag.sensitivity is Sensitivity.RESTRICTED
    assert flag.strategy is MaskStrategy.REMOVE  # owner-confirmed restricted fails closed
    assert flag.source == "owner"


def test_owner_can_choose_the_masking_strategy():
    flag = flag_column({"column_name": "email", "masking_strategy": "redact"})

    assert flag.strategy is MaskStrategy.REDACT
    assert flag.decided is True
    assert flag.source == "suggested"


def test_a_government_id_is_left_out_until_decided_and_refuses_unsafe_masking():
    assert flag_column({"column_name": "ssn"}).strategy is MaskStrategy.REMOVE

    for unsafe in ("HASH", "LAST4"):
        flag = flag_column({"column_name": "ssn", "masking_strategy": unsafe})
        assert flag.strategy is MaskStrategy.REMOVE
        assert flag.decided is False
        assert "cannot be hashed or shortened" in flag.problem

    assert flag_column({"column_name": "ssn", "masking_strategy": "REDACT"}).decided is True


def test_keeping_a_column_in_clear_records_who_decided():
    row = {"column_name": "final_grade", "masking_strategy": "KEEP"}
    assert flag_column(row).strategy is MaskStrategy.REDACT  # the default still applies

    row.update(decision_by="Registrar, A. Novak", decision_reason="The outcome under study")
    flag = flag_column(row)

    assert flag.strategy is MaskStrategy.KEEP
    assert (flag.decided, flag.decided_by) == (True, "Registrar, A. Novak")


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


def _statements(use_case: dict) -> list:
    outputs = run_pipeline(use_case["use_case_id"], use_case, platform="postgresql").state
    assert not outputs.errors, outputs.errors
    return ddl.render_statements(
        POSTGRES,
        outputs.agent_outputs["data_architect"],
        outputs.agent_outputs["data_modeling"],
        outputs.agent_outputs["senior_data_engineering"],
    )


def _grade(use_case: dict) -> dict:
    return next(c for c in use_case["source_columns"] if c["column_name"] == "final_grade")


def _enrollments_view(use_case: dict) -> str:
    return next(
        s.sql for s in _statements(use_case) if s.name == "silver.enrollments_cleaned_masked"
    )


def test_undecided_restricted_name_guess_is_masked_by_default(student_use_case):
    assert "'[REDACTED]' AS \"final_grade\"" in _enrollments_view(student_use_case)


def test_kept_column_passes_through_the_view_in_clear(student_use_case):
    _grade(student_use_case).update(
        masking_strategy="KEEP",
        decision_by="Registrar, A. Novak",
        decision_reason="The outcome under study",
    )

    view = _enrollments_view(student_use_case)

    assert '    "final_grade"' in view
    assert 'AS "final_grade"' not in view


def test_removed_column_is_in_no_generated_statement(student_use_case):
    _grade(student_use_case)["masking_strategy"] = "REMOVE"

    assert not any('"final_grade"' in s.sql for s in _statements(student_use_case))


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


def test_undecided_owner_restricted_column_is_left_out_and_the_reports_say_so(student_use_case):
    student_use_case["source_columns"].append(
        {"table_name": "students", "column_name": "advising_notes", "sensitivity": "RESTRICTED"}
    )

    result = run_pipeline("UC-STU-001", student_use_case, platform="postgresql", output_dir="out")

    assert result.completed, result.state.errors
    script = Path(result.artifacts["ddl_script"]).read_text(encoding="utf-8")
    report = Path(result.artifacts["validation_report"]).read_text(encoding="utf-8")
    summary = Path(result.artifacts["executive_summary"]).read_text(encoding="utf-8")
    assert "advising_notes" not in script
    assert "1 left out of the design" in report
    assert "| RESTRICTED | REMOVE | No decision yet: default applied |" in summary


def test_a_rule_on_a_removed_column_is_reported_and_not_generated(student_use_case):
    gpa = next(
        c for c in student_use_case["source_columns"] if c["column_name"] == "cumulative_gpa"
    )
    gpa["masking_strategy"] = "REMOVE"

    result = run_pipeline("UC-STU-001", student_use_case, platform="postgresql", output_dir="out")

    assert result.completed, result.state.errors
    listed = Path(result.artifacts["dq_assertion_index"]).read_text(encoding="utf-8")
    entry = next(a for a in json.loads(listed) if a["rule_name"] == "GPA in range")
    assert entry["status"] == "not_generated"
    assert "not in the generated schema" in entry["reason"]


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
