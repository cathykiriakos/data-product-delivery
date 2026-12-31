"""Shared pytest setup for the whole repository.

Puts ``docker/app`` on the import path once, so tests do not edit ``sys.path``
themselves, and provides the use-case fixtures the tests share.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent
APP_DIR = REPO_ROOT / "docker" / "app"
DEMO_DIR = REPO_ROOT / "tests" / "fixtures" / "student_retention"

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from delivery.persistence.seed import COLLECTIONS  # noqa: E402

# Child collections the delivery pipeline reads from a use-case dictionary.
USE_CASE_COLLECTIONS = COLLECTIONS


@pytest.fixture
def demo_dir() -> Path:
    """The student retention demo: extracts, ``demo.yaml``, the intake and golden files."""
    return DEMO_DIR


@pytest.fixture
def repo_config() -> dict:
    """The base configuration file shipped for the Docker target."""
    return yaml.safe_load((REPO_ROOT / "docker" / "config" / "config.yaml").read_text("utf-8"))


@pytest.fixture
def full_use_case() -> dict:
    """The student retention demo intake, as committed and as the demo command builds it."""
    return json.loads((DEMO_DIR / "intake.json").read_text(encoding="utf-8"))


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
def governed_use_case(student_use_case) -> dict:
    """The student use case with every governance fact recorded and current.

    Evaluated on 2026-12-14 it has no gap of any kind, so a test can remove one
    fact and assert on exactly the gap that appears.
    """
    for column in student_use_case["source_columns"]:
        if column["column_name"] in {"student_id", "enrollment_id", "response_id"}:
            is_key = column["column_name"] != "student_id" or column["table_name"] == "students"
            column["is_primary_key" if is_key else "is_foreign_key"] = "true"
        if column["column_name"] in {"cumulative_gpa", "final_grade"}:
            column["masking_strategy"] = "REDACT"  # the decision a restricted column needs
    student_use_case["governance"] = {
        "tier": "sandbox",
        "submitted_on": "2026-12-01",
        "requestor": {
            "name": "Mina Okafor",
            "unit": "Institutional Research",
            "access_end_date": "2027-06-15",
        },
        "owner": {"name": "Dana Reyes", "email": "dreyes@example.edu"},
        "technical_contact": {"name": "Sam Lee", "email": "slee@example.edu"},
        "classification": "RESTRICTED",
        "deidentification_level": "coded",
        "data_subjects": ["students"],
        "domain": "education",
        "domain_facts": {
            "requestor_role": "student_fellow",
            "sponsoring_faculty": "Prof. Dana Reyes",
            "contains_education_records": "yes",
            "education_records_basis": "studies_exception",
            "education_records_confirmed_by": "Office of the Registrar",
            "from_covered_component": "no",
            "human_subjects": "yes",
            "irb_protocol": "IRB24-0917",
            "irb_determination": "approved_with_expiry",
            "irb_expiry": "2027-09-30",
            "funder": "Spencer Foundation",
            "award_number": "202500123",
        },
        "agreements": [
            {"reference": "DUA-2026-014", "provider": "Registrar", "expiry": "2027-08-31"}
        ],
        "project_end_date": "2027-08-31",
    }
    return student_use_case


@pytest.fixture
def in_tmp_cwd(tmp_path, monkeypatch):
    """Run in an empty directory. The feedback loop writes relative to the CWD."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


# --- switching the active domain pack ----------------------------------------------------------


def forget_pack_caches() -> None:
    """Clear every cache that holds something read from the active pack.

    A process serves one pack, so these are read once. A test that switches
    packs clears them before and after. Add a new pack-reading cache here.
    """
    from delivery import domains
    from delivery.domains import facts
    from delivery.governance import classification, policy, profile, quarantine

    for cached in (
        domains.active_pack,
        facts.load_facts,
        classification._types_of,
        policy._policy_of,
        policy.shipped_checks,
        profile.shipped_profile,
        profile._pack_validated,
        quarantine._shipped_policy,
    ):
        cached.cache_clear()


@pytest.fixture
def activate_pack(monkeypatch):
    """Make another shipped pack the active one for the test: ``activate_pack("legal")``."""
    from delivery.domains import PACK_VARIABLE

    def _activate(pack_id: str) -> None:
        monkeypatch.setenv(PACK_VARIABLE, pack_id)
        forget_pack_caches()

    yield _activate
    monkeypatch.delenv(PACK_VARIABLE, raising=False)
    forget_pack_caches()
