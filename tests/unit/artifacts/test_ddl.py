"""DDL rendering for both dialects, from structured agent output."""

from __future__ import annotations

import re

import pytest

from delivery.artifacts import ddl
from delivery.artifacts.dialect import Dialect, Target, dialect_for
from delivery.artifacts.validate import check_ddl_dialect, check_ddl_parses, parse_error
from delivery.governance import MaskStrategy
from delivery.pipeline import run_pipeline

POSTGRES = Target(Dialect.POSTGRES)
DATABRICKS = Target(Dialect.DATABRICKS, "lab")


@pytest.fixture(autouse=True)
def _in_tmp(in_tmp_cwd):
    """Artifacts are written relative to the working directory."""


def _statements(use_case: dict, target: Target) -> list[ddl.Statement]:
    platform = "databricks" if target.is_databricks else "postgresql"
    outputs = run_pipeline(use_case["use_case_id"], use_case, platform=platform).state.agent_outputs
    return ddl.render_statements(
        target,
        outputs["data_architect"],
        outputs["data_modeling"],
        outputs["senior_data_engineering"],
    )


def _sql(statements: list[ddl.Statement], name: str) -> str:
    return next(s.sql for s in statements if s.name == name)


# --- dialect -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("platform", "dialect"),
    [
        ("postgresql", Dialect.POSTGRES),
        ("generic", Dialect.POSTGRES),
        ("databricks", Dialect.DATABRICKS),
        ("Databricks", Dialect.DATABRICKS),
    ],
)
def test_platform_maps_to_a_dialect(platform, dialect):
    assert dialect_for(platform) is dialect


@pytest.mark.parametrize(
    ("logical", "postgres", "databricks"),
    [
        ("STRING", "TEXT", "STRING"),
        ("INT", "INTEGER", "INT"),
        ("DOUBLE", "DOUBLE PRECISION", "DOUBLE"),
        ("DECIMAL(18,2)", "NUMERIC(18,2)", "DECIMAL(18,2)"),
        ("TIMESTAMP", "TIMESTAMP", "TIMESTAMP"),
    ],
)
def test_logical_type_maps_to_each_dialect(logical, postgres, databricks):
    assert POSTGRES.physical_type(logical) == postgres
    assert DATABRICKS.physical_type(logical) == databricks


def test_identifiers_are_always_quoted_and_escaped():
    assert POSTGRES.quote("order") == '"order"'
    assert POSTGRES.quote('we"ird') == '"we""ird"'
    assert DATABRICKS.quote("first name") == "`first name`"
    assert POSTGRES.table("gold", "dim_date") == '"gold"."dim_date"'
    assert DATABRICKS.table("gold", "dim_date") == "`lab`.`gold`.`dim_date`"


def test_string_literals_are_escaped_for_each_dialect():
    assert POSTGRES.literal("it's") == "'it''s'"
    assert DATABRICKS.literal("it's") == "'it\\'s'"


def test_year_only_masking_falls_back_to_redaction_for_a_text_column():
    assert POSTGRES.mask(MaskStrategy.YEAR_ONLY, '"dob"', "DATE") == 'EXTRACT(YEAR FROM "dob")'
    assert POSTGRES.mask(MaskStrategy.YEAR_ONLY, '"dob"', "STRING") == "'[REDACTED]'"


# --- postgres --------------------------------------------------------------------


def test_postgres_ddl_has_no_spark_types_or_clauses(full_use_case):
    statements = _statements(full_use_case, POSTGRES)
    script = "\n".join(s.sql for s in statements)

    assert not re.search(r"\bSTRING\b", script)
    assert "USING DELTA" not in script
    assert check_ddl_dialect(statements, POSTGRES).passed


def test_postgres_ddl_parses(full_use_case, student_use_case, minimal_use_case):
    for use_case in (full_use_case, student_use_case, minimal_use_case):
        check = check_ddl_parses(_statements(use_case, POSTGRES), POSTGRES)
        assert check.passed, check.detail


def test_bronze_and_silver_tables_carry_their_source_columns(student_use_case):
    statements = _statements(student_use_case, POSTGRES)

    bronze = _sql(statements, "bronze.students_raw")
    assert '"_record_id" TEXT NOT NULL' in bronze
    assert '"student_id" TEXT NOT NULL' in bronze
    assert '"cumulative_gpa" NUMERIC(3,2)' in bronze
    assert '"date_of_birth" DATE' in _sql(statements, "silver.students_cleaned")


def test_statements_are_in_executable_order(student_use_case):
    kinds = [s.kind for s in _statements(student_use_case, POSTGRES)]

    assert kinds[:4] == ["schema"] * 4
    first_view = next(i for i, kind in enumerate(kinds) if kind.endswith("_view"))
    assert "table" not in kinds[first_view:]


# --- databricks ------------------------------------------------------------------


def test_databricks_ddl_uses_delta_and_the_catalog(student_use_case):
    statements = _statements(student_use_case, DATABRICKS)

    bronze = _sql(statements, "bronze.students_raw")
    assert bronze.startswith("CREATE TABLE IF NOT EXISTS `lab`.`bronze`.`students_raw`")
    assert "USING DELTA" in bronze
    assert "`student_id` STRING NOT NULL" in bronze
    assert _sql(statements, "bronze") == "CREATE SCHEMA IF NOT EXISTS `lab`.`bronze`"


def test_databricks_ddl_parses(full_use_case, student_use_case, minimal_use_case):
    for use_case in (full_use_case, student_use_case, minimal_use_case):
        check = check_ddl_parses(_statements(use_case, DATABRICKS), DATABRICKS)
        assert check.passed, check.detail


def test_fact_is_partitioned_only_by_a_column_it_has(student_use_case):
    statements = _statements(student_use_case, DATABRICKS)

    assert "PARTITIONED BY (`event_date`)" in _sql(statements, "gold.fact_enrollments")


def test_comment_with_an_apostrophe_still_parses():
    column = {"name": "note", "type": "STRING", "nullable": True, "comment": "the PI's own code"}
    statement = ddl._create_table(DATABRICKS, "gold", "t", [column])

    assert parse_error(statement.sql, Dialect.DATABRICKS) is None


# --- masked views ------------------------------------------------------------------


def test_one_masked_view_per_table_masks_every_flagged_column(student_use_case):
    statements = _statements(student_use_case, POSTGRES)
    views = [s for s in statements if s.kind == "masked_view"]

    assert [v.name for v in views] == [
        "silver.students_cleaned_masked",
        "silver.enrollments_cleaned_masked",
        "silver.survey_responses_cleaned_masked",
    ]
    students = views[0].sql
    assert 'md5(CAST("student_id" AS TEXT)) AS "student_id"' in students
    assert 'md5(CAST("email" AS TEXT)) AS "email"' in students
    assert 'EXTRACT(YEAR FROM "date_of_birth") AS "date_of_birth"' in students
    assert "'***' || RIGHT(CAST(\"phone\" AS TEXT), 4) AS \"phone\"" in students
    assert "'[REDACTED]' AS \"cumulative_gpa\"" in students
    assert "'[REDACTED]' AS \"home_address\"" in students


def test_unflagged_columns_pass_through_the_masked_view(student_use_case):
    students = _sql(_statements(student_use_case, POSTGRES), "silver.students_cleaned_masked")

    assert '    "entry_term"' in students
    assert '    "_silver_id"' in students
    assert students.rstrip().endswith('FROM "silver"."students_cleaned"')


def test_databricks_masking_uses_sha2(student_use_case):
    students = _sql(_statements(student_use_case, DATABRICKS), "silver.students_cleaned_masked")

    assert "sha2(CAST(`student_id` AS STRING), 256) AS `student_id`" in students


def test_no_masked_view_without_a_flagged_column(minimal_use_case):
    kinds = {s.kind for s in _statements(minimal_use_case, POSTGRES)}

    assert "masked_view" not in kinds


# --- semantic views ----------------------------------------------------------------


def test_view_puts_from_before_join():
    engineering = {
        "semantic_views": [
            {
                "view_name": "vw_fact_orders_detail",
                "fact_table": "fact_orders",
                "joins": [{"dimension": "dim_date", "key": "date_key"}],
            }
        ]
    }

    (view,) = ddl._semantic_views(POSTGRES, engineering)

    assert view.sql.index("FROM") < view.sql.index("JOIN")
    assert 'LEFT JOIN "gold"."dim_date" AS "dim_date" ON f."date_key" = "dim_date"."date_key"' in (
        view.sql
    )
    assert parse_error(view.sql, Dialect.POSTGRES) is None


def test_view_joins_only_on_keys_both_tables_have(student_use_case):
    outputs = run_pipeline("UC-STU-001", student_use_case, platform="postgresql").state
    views = outputs.agent_outputs["senior_data_engineering"]["semantic_views"]

    # No fact in this intake carries date_key or students_key, so nothing is joined.
    assert all(view["joins"] == [] for view in views)
    assert {view["fact_table"] for view in views} == {"fact_enrollments", "fact_survey_responses"}


# --- script ------------------------------------------------------------------------


def test_script_has_no_timestamp_and_ends_every_statement(student_use_case):
    statements = _statements(student_use_case, POSTGRES)

    script = ddl.render_script(POSTGRES, "UC-STU-001", "Student retention study", statements)

    assert "Generated" not in script
    assert script.count(";\n") == len(statements)
    assert "-- Dialect: postgres" in script


def test_two_sources_with_one_table_name_create_one_table():
    architect = {
        "bronze_tables": [
            {"table_name": "roster_raw", "columns": [], "source_system": "a"},
            {"table_name": "roster_raw", "columns": [], "source_system": "b"},
        ],
        "silver_tables": [],
    }
    modeling = {"dimensions": [], "facts": []}
    engineering = {"sensitive_columns": [], "semantic_views": []}

    statements = ddl.render_statements(POSTGRES, architect, modeling, engineering)

    assert [s.name for s in statements if s.kind == "table"] == ["bronze.roster_raw"]
