"""The writer: check first, write only what passed, record how to reproduce it."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from delivery.artifacts import ddl, validate, writer
from delivery.artifacts.dialect import Dialect, Target
from delivery.artifacts.run_record import code_commit, input_hash
from delivery.contracts import PUBLISHED, RunRecord
from delivery.governance import disclaimer
from delivery.pipeline import run_pipeline

EXPECTED_FILES = {
    "sql/ddl_complete.sql",
    "tests/dq_assertions.sql",
    "tests/dq_assertions.json",
    "delivery_summary.md",
    "sdlc_artifacts.md",
    "graph.json",
    "run_record.json",
    "validation_report.json",
}


@pytest.fixture(autouse=True)
def _in_tmp(in_tmp_cwd):
    """Artifacts are written relative to the working directory."""


def _run(use_case: dict, platform: str = "postgresql", output_dir: str = "out", **options):
    return run_pipeline(
        use_case["use_case_id"], use_case, platform=platform, output_dir=output_dir, **options
    )


def _files(root: str) -> set[str]:
    base = Path(root)
    return {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()}


# --- what is written ---------------------------------------------------------------


@pytest.mark.parametrize("platform", ["postgresql", "databricks"])
def test_a_run_writes_the_full_artifact_set(student_use_case, platform):
    result = _run(student_use_case, platform)

    assert result.completed, result.state.errors
    assert _files("out/UC-STU-001") == EXPECTED_FILES


def test_manifest_points_at_the_real_paths_under_the_output_dir(student_use_case):
    result = _run(student_use_case, output_dir="elsewhere")

    assert result.artifacts["ddl_script"] == "elsewhere/UC-STU-001/sql/ddl_complete.sql"
    for key in writer.ARTIFACTS:
        assert Path(result.artifacts[key]).exists(), key
    assert len(result.artifacts["files"]) == len(EXPECTED_FILES)


def test_minimal_intake_writes_valid_artifacts(minimal_use_case):
    result = _run(minimal_use_case)

    report = json.loads(Path(result.artifacts["validation_report"]).read_text(encoding="utf-8"))
    assert result.completed
    assert report["passed"] is True


def test_validation_report_lists_every_check_as_passed(student_use_case):
    result = _run(student_use_case)

    report = json.loads(Path(result.artifacts["validation_report"]).read_text(encoding="utf-8"))

    assert report["dialect"] == "postgres"
    assert [check["name"] for check in report["checks"]] == [
        "ddl_parses",
        "ddl_dialect",
        "masking_complete",
        "assertions_parse",
        "lineage_consistent",
        "sensitivity_disclaimer",
        "run_record_valid",
    ]
    assert all(check["passed"] for check in report["checks"])


def test_files_use_unix_line_endings_on_every_platform(student_use_case):
    _run(student_use_case)

    for relative in EXPECTED_FILES:
        assert b"\r\n" not in (Path("out/UC-STU-001") / relative).read_bytes(), relative


# --- the spec ------------------------------------------------------------------------


def test_summary_flags_sensitive_columns_and_carries_the_disclaimer(student_use_case):
    _run(student_use_case)
    summary = Path("out/UC-STU-001/delivery_summary.md").read_text(encoding="utf-8")

    assert disclaimer() in summary
    gpa_row = (
        "| students_cleaned | cumulative_gpa | Likely education record "
        "| RESTRICTED | REDACT |"
    )
    assert gpa_row in summary
    assert "| students_cleaned | student_id | Student or campus identifier |" in summary


def test_summary_says_so_when_nothing_is_flagged(minimal_use_case):
    _run(minimal_use_case)
    summary = Path("out/UC-MIN-001/delivery_summary.md").read_text(encoding="utf-8")

    assert disclaimer() in summary
    assert "No column name matched a sensitivity type." in summary


def test_summary_embeds_the_lineage_diagram_and_the_assertion_table(student_use_case):
    _run(student_use_case)
    summary = Path("out/UC-STU-001/delivery_summary.md").read_text(encoding="utf-8")

    assert "```mermaid\nflowchart LR" in summary
    assert "| Student ID present | NOT_NULL | CRITICAL | on gold.dim_students |" in summary
    assert "| GPA in range | RANGE_CHECK | HIGH | not generated:" in summary


def test_documents_use_review_not_audit_wording(student_use_case):
    _run(student_use_case)
    text = "".join(
        (Path("out/UC-STU-001") / name).read_text(encoding="utf-8")
        for name in ("delivery_summary.md", "sdlc_artifacts.md")
    )

    assert "Review Status" in text
    assert "audit" not in text.lower()
    assert "Generated:" not in text


# --- the run record --------------------------------------------------------------------


def test_run_record_satisfies_its_contract_and_names_the_run(student_use_case):
    result = _run(student_use_case)

    record = RunRecord.model_validate_json(
        Path(result.artifacts["run_record"]).read_text(encoding="utf-8")
    )

    assert record.run_id == result.state.workflow_id
    assert record.use_case_id == "UC-STU-001"
    assert record.platform == "postgresql"
    assert record.input_hash == input_hash(student_use_case)
    assert record.contract_versions == {n: m.contract_version for n, m in PUBLISHED.items()}
    assert record.model_id is None and record.prompt_hash is None and record.input_tokens == 0


def test_input_hash_ignores_key_order_and_changes_with_content():
    assert input_hash({"a": 1, "b": [1, 2]}) == input_hash({"b": [1, 2], "a": 1})
    assert input_hash({"a": 1}) != input_hash({"a": 2})


def test_code_commit_prefers_the_environment_variable(monkeypatch):
    monkeypatch.setenv("DELIVERY_CODE_COMMIT", "abc1234")

    assert code_commit() == "abc1234"


def test_code_commit_is_unknown_without_git_or_the_variable(monkeypatch):
    monkeypatch.delenv("DELIVERY_CODE_COMMIT", raising=False)
    monkeypatch.setattr("delivery.artifacts.run_record.shutil.which", lambda name: None)

    assert code_commit() == "unknown"


# --- repeatability -----------------------------------------------------------------------


@pytest.mark.parametrize("platform", ["postgresql", "databricks"])
def test_two_runs_differ_only_in_the_run_record(student_use_case, platform):
    # Real clock and real identifiers on both runs: nothing but the run record may differ.
    _run(student_use_case, platform, "run_a")
    _run(student_use_case, platform, "run_b", clock=lambda: datetime(2030, 1, 1))

    first, second = Path("run_a/UC-STU-001"), Path("run_b/UC-STU-001")
    differing = {
        relative
        for relative in EXPECTED_FILES
        if (first / relative).read_bytes() != (second / relative).read_bytes()
    }

    assert differing == {"run_record.json"}


# --- failed validation -------------------------------------------------------------------


def _break_views(monkeypatch):
    """Make the renderer emit a view that is not valid SQL."""

    def broken(target, engineering):
        sql = "CREATE VIEW v AS SELECT 1 FRM t"
        return [ddl.Statement("semantic_view", "semantic.broken", sql)]

    monkeypatch.setattr(ddl, "_semantic_views", broken)


def test_unparseable_ddl_fails_the_run_and_writes_no_sql(student_use_case, monkeypatch):
    _break_views(monkeypatch)

    result = _run(student_use_case)

    assert result.status == "FAILED"
    assert "ddl_parses" in result.state.errors[0]
    assert "semantic.broken" in result.state.errors[0]
    assert _files("out/UC-STU-001") == {"validation_report.json"}


def test_failed_validation_report_names_the_failing_check(student_use_case, monkeypatch):
    _break_views(monkeypatch)
    _run(student_use_case)

    report = json.loads(Path("out/UC-STU-001/validation_report.json").read_text(encoding="utf-8"))

    assert report["passed"] is False
    failed = [check["name"] for check in report["checks"] if not check["passed"]]
    assert failed == ["ddl_parses"]


def test_failed_validation_is_recorded_in_the_feedback_log(student_use_case, monkeypatch):
    _break_views(monkeypatch)

    result = _run(student_use_case)

    assert result.feedback_summary["by_agent"] == {"artifacts": 1}


def test_spark_type_in_postgres_ddl_fails_the_dialect_check():
    statement = ddl.Statement("table", "gold.t", 'CREATE TABLE "gold"."t" ("a" STRING)')

    check = validate.check_ddl_dialect([statement], Target(Dialect.POSTGRES))

    assert not check.passed
    assert "gold.t" in check.detail


def test_unmasked_flagged_column_fails_the_masking_check():
    target = Target(Dialect.POSTGRES)
    view = ddl.Statement(
        "masked_view",
        "silver.students_cleaned_masked",
        'CREATE OR REPLACE VIEW v AS SELECT "student_id", \'[REDACTED]\' AS "gpa" FROM t',
    )
    flags = [
        {"table_name": "students_cleaned", "column_name": "student_id", "strategy": "HASH"},
        {"table_name": "students_cleaned", "column_name": "gpa", "strategy": "REDACT"},
        {"table_name": "advisors_cleaned", "column_name": "email", "strategy": "HASH"},
        {"table_name": "students_cleaned", "column_name": "notes", "strategy": "NONE"},
    ]

    check = validate.check_masking([view], {"sensitive_columns": flags}, target)

    assert not check.passed
    assert "students_cleaned.student_id: selected unmasked" in check.detail
    assert "advisors_cleaned.email: no masked view" in check.detail
    assert "gpa" not in check.detail
    assert "notes" not in check.detail  # no strategy chosen yet, so nothing to verify


def test_incomplete_statement_and_misordered_view_do_not_parse():
    assert validate.parse_error("CREATE TABLE t (a INT", Dialect.POSTGRES)
    assert validate.parse_error(
        "CREATE VIEW v AS SELECT f.* LEFT JOIN d ON f.a = d.a FROM f", Dialect.POSTGRES
    )
    assert validate.parse_error('SELECT * FROM "gold"."t"', Dialect.POSTGRES) is None
