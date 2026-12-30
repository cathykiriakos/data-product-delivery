"""Generated PostgreSQL artifacts run on a real database.

Needs a PostgreSQL the tests may write to, named by ``DELIVERY_TEST_DATABASE_URL``.
Without it, or without the driver, every test here skips and says why. CI runs
them against a service container.

    DELIVERY_TEST_DATABASE_URL=postgresql://delivery:delivery@localhost:5432/delivery_test \\
        python -m pytest -m postgres

The tests drop and recreate the ``bronze``, ``silver``, ``gold`` and
``semantic`` schemas. Do not point them at a database you want to keep.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from delivery.artifacts import assertions as dq
from delivery.artifacts.ddl import LAYERS
from delivery.pipeline import run_pipeline

pytestmark = pytest.mark.postgres

DATABASE_URL = os.environ.get("DELIVERY_TEST_DATABASE_URL")


@pytest.fixture
def connection(in_tmp_cwd):
    if not DATABASE_URL:
        pytest.skip("DELIVERY_TEST_DATABASE_URL is not set")
    psycopg2 = pytest.importorskip("psycopg2")

    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = True
    with conn.cursor() as cursor:
        for schema in LAYERS:
            cursor.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
    yield conn
    conn.close()


def _run(use_case: dict):
    result = run_pipeline(
        use_case["use_case_id"], use_case, platform="postgresql", output_dir="out"
    )
    assert result.completed, result.state.errors
    return result


def _apply_ddl(connection, result) -> None:
    script = Path(result.artifacts["ddl_script"]).read_text(encoding="utf-8")
    with connection.cursor() as cursor:
        cursor.execute(script)


def _assertions(result) -> list[dq.Assertion]:
    index = json.loads(Path(result.artifacts["dq_assertion_index"]).read_text(encoding="utf-8"))
    return [dq.Assertion(**entry) for entry in index]


def _tables(connection) -> set[str]:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT table_schema || '.' || table_name FROM information_schema.tables "
            "WHERE table_schema = ANY(%s)",
            (list(LAYERS),),
        )
        return {row[0] for row in cursor.fetchall()}


@pytest.mark.parametrize("fixture", ["student_use_case", "full_use_case", "minimal_use_case"])
def test_ddl_applies_to_an_empty_database(connection, fixture, request):
    result = _run(request.getfixturevalue(fixture))

    _apply_ddl(connection, result)

    assert "gold.dim_date" in _tables(connection)


def test_ddl_can_be_applied_twice(connection, student_use_case):
    result = _run(student_use_case)

    _apply_ddl(connection, result)
    _apply_ddl(connection, result)

    assert "silver.students_cleaned_masked" in _tables(connection)


def test_ddl_creates_every_table_and_view_it_names(connection, student_use_case):
    result = _run(student_use_case)
    _apply_ddl(connection, result)

    assert _tables(connection) >= {
        "bronze.students_raw",
        "silver.students_cleaned",
        "silver.students_cleaned_masked",
        "gold.dim_students",
        "gold.fact_enrollments",
        "gold.fact_survey_responses",
        "semantic.vw_fact_enrollments_detail",
    }


def test_column_types_are_postgres_types(connection, student_use_case):
    _apply_ddl(connection, _run(student_use_case))

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_schema = 'silver' AND table_name = 'students_cleaned'"
        )
        types = dict(cursor.fetchall())

    assert types["student_id"] == "text"
    assert types["cumulative_gpa"] == "numeric"
    assert types["date_of_birth"] == "date"
    assert types["_processed_ts"] == "timestamp without time zone"


def test_masked_view_hides_every_flagged_value(connection, student_use_case):
    _apply_ddl(connection, _run(student_use_case))

    with connection.cursor() as cursor:
        cursor.execute(
            'INSERT INTO "silver"."students_cleaned" '
            '("_silver_id", "student_id", "first_name", "last_name", "email", "date_of_birth", '
            '"phone", "home_address", "cumulative_gpa", "entry_term") VALUES '
            "('1', 'S1001', 'Ada', 'Lovelace', 'ada@example.edu', DATE '2004-12-10', "
            "'773-555-0199', '1 Main St', 3.91, '2023FA')"
        )
        cursor.execute(
            'SELECT "student_id", "first_name", "email", "date_of_birth", "phone", '
            '"home_address", "cumulative_gpa", "entry_term" '
            'FROM "silver"."students_cleaned_masked"'
        )
        student_id, first_name, email, born, phone, address, gpa, term = cursor.fetchone()

    assert student_id != "S1001" and len(student_id) == 32
    assert first_name != "Ada"
    assert email != "ada@example.edu"
    assert int(born) == 2004
    assert phone == "***0199"
    assert address == "[REDACTED]"
    assert gpa == "[REDACTED]"
    assert term == "2023FA"  # not flagged, passes through


def test_assertions_return_no_rows_on_clean_data_and_rows_on_bad_data(
    connection, student_use_case
):
    result = _run(student_use_case)
    _apply_ddl(connection, result)
    assertions = _assertions(result)

    def insert(student_id, enrollment_id):
        with connection.cursor() as cursor:
            cursor.execute(
                'INSERT INTO "gold"."dim_students" '
                '("students_key", "students_id", "student_id", "_effective_from", "_is_current") '
                "VALUES ('k', 'n', %s, CURRENT_TIMESTAMP, TRUE)",
                (student_id,),
            )
            cursor.execute(
                'INSERT INTO "gold"."fact_enrollments" ("fact_id", "event_date", "enrollment_id") '
                "VALUES ('f', CURRENT_DATE, %s)",
                (enrollment_id,),
            )

    assert dq.run_assertions(connection, assertions) == {
        "student_id_present": 0,
        "enrollment_id_unique": 0,
    }

    insert("S1", "E1")
    assert dq.run_assertions(connection, assertions) == {
        "student_id_present": 0,
        "enrollment_id_unique": 0,
    }

    insert(None, "E1")  # a missing student id, and a repeated enrollment id
    assert dq.run_assertions(connection, assertions) == {
        "student_id_present": 1,
        "enrollment_id_unique": 1,
    }


def test_assertion_script_runs_as_written(connection, student_use_case):
    result = _run(student_use_case)
    _apply_ddl(connection, result)
    script = Path(result.artifacts["dq_assertions"]).read_text(encoding="utf-8")

    with connection.cursor() as cursor:
        cursor.execute(script)  # the last statement's result is available; none may error
        assert cursor.fetchall() == []
