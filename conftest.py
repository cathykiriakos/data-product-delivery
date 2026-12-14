"""Shared pytest setup for the whole repository.

Puts ``docker/app`` on the import path once, so tests do not edit ``sys.path``
themselves, and provides the two use-case fixtures the characterization tests
pin against.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent
APP_DIR = REPO_ROOT / "docker" / "app"
SEED_DATA_DIR = REPO_ROOT / "databricks" / "volumes" / "app_data" / "test_data"

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

# Child collections the delivery pipeline reads from a use-case dictionary.
USE_CASE_COLLECTIONS = (
    "source_systems",
    "source_tables",
    "source_columns",
    "target_tables",
    "target_columns",
    "functional_requirements",
    "nonfunctional_requirements",
    "data_quality_rules",
    "transformation_rules",
    "stakeholders",
)


def _read_rows(name: str) -> list[dict[str, str]]:
    with open(SEED_DATA_DIR / f"{name}.csv", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture
def full_use_case() -> dict:
    """The complete seed use case, assembled from the committed CSV files."""
    use_case = dict(_read_rows("use_case_master")[0])
    for name in USE_CASE_COLLECTIONS:
        use_case[name] = _read_rows(name)
    return use_case


@pytest.fixture
def minimal_use_case() -> dict:
    """The thinnest intake a prototype can submit: one source table, nothing else."""
    use_case: dict = {name: [] for name in USE_CASE_COLLECTIONS}
    use_case.update(
        use_case_id="UC-MIN-001",
        use_case_name="Minimal intake",
        description="",
        source_tables=[{"table_name": "enrollment", "schema_name": "sis"}],
    )
    return use_case


def _columns(table: str, *specs: tuple) -> list[dict]:
    return [
        {"table_name": table, "column_name": name, "data_type": data_type, "is_nullable": nullable}
        for name, data_type, nullable in specs
    ]


@pytest.fixture
def student_use_case() -> dict:
    """A small university intake: registrar tables plus a survey, keyed by table name.

    It has what the seed fixture lacks: columns whose names suggest education
    records and identifiers, and data quality rules that name real columns.
    """
    use_case: dict = {name: [] for name in USE_CASE_COLLECTIONS}
    use_case.update(
        use_case_id="UC-STU-001",
        use_case_name="Student retention study",
        description="Registrar records joined to a belonging survey.",
        source_tables=[
            {"table_name": "students", "schema_name": "sis"},
            {"table_name": "enrollments", "schema_name": "sis"},
            {"table_name": "survey_responses", "schema_name": "survey"},
        ],
        source_columns=(
            _columns(
                "students",
                ("student_id", "VARCHAR", "false"),
                ("first_name", "VARCHAR", "true"),
                ("last_name", "VARCHAR", "true"),
                ("email", "VARCHAR", "true"),
                ("date_of_birth", "DATE", "true"),
                ("phone", "VARCHAR", "true"),
                ("home_address", "VARCHAR", "true"),
                ("cumulative_gpa", "DECIMAL(3,2)", "true"),
                ("entry_term", "VARCHAR", "true"),
            )
            + _columns(
                "enrollments",
                ("enrollment_id", "VARCHAR", "false"),
                ("student_id", "VARCHAR", "false"),
                ("course_code", "VARCHAR", "true"),
                ("term_code", "VARCHAR", "true"),
                ("final_grade", "VARCHAR", "true"),
                ("credits", "INTEGER", "true"),
                ("enrolled_on", "DATE", "true"),
            )
            + _columns(
                "survey_responses",
                ("response_id", "VARCHAR", "false"),
                ("student_id", "VARCHAR", "true"),
                ("submitted_at", "TIMESTAMP", "true"),
                ("belonging_score", "INTEGER", "true"),
            )
        ),
        data_quality_rules=[
            {
                "rule_name": "Student ID present",
                "rule_type_code": "NOT_NULL",
                "target_table": "students",
                "target_column": "student_id",
                "severity_level": "CRITICAL",
                "rule_sql": "",
            },
            {
                "rule_name": "Enrollment ID unique",
                "rule_type_code": "UNIQUE",
                "target_table": "enrollments",
                "target_column": "enrollment_id",
                "severity_level": "CRITICAL",
                "rule_sql": "",
            },
            {
                "rule_name": "GPA in range",
                "rule_type_code": "RANGE_CHECK",
                "target_table": "students",
                "target_column": "cumulative_gpa",
                "severity_level": "HIGH",
                "rule_sql": "SELECT * FROM students WHERE cumulative_gpa > 4",
            },
        ],
    )
    return use_case


@pytest.fixture
def in_tmp_cwd(tmp_path, monkeypatch):
    """Run in an empty directory. The feedback loop writes relative to the CWD."""
    monkeypatch.chdir(tmp_path)
    return tmp_path
