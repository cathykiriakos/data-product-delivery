"""The wizard against PostgreSQL: submit in the app, then run from what was stored.

Needs Streamlit and ``DELIVERY_TEST_DATABASE_URL``. CI runs it in the ``app`` job.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("psycopg2")

from streamlit.testing.v1 import AppTest  # noqa: E402

from delivery.persistence.postgres import PostgresRepository  # noqa: E402
from delivery.services import runs  # noqa: E402

pytestmark = pytest.mark.app

REPO_ROOT = Path(__file__).resolve().parents[2]
APP_FILE = REPO_ROOT / "docker" / "app" / "streamlit_app.py"
DATABASE_URL = os.environ.get("DELIVERY_TEST_DATABASE_URL", "")


@pytest.fixture
def repository(monkeypatch):
    if not DATABASE_URL:
        pytest.skip("DELIVERY_TEST_DATABASE_URL is not set")
    repository = PostgresRepository(DATABASE_URL)
    repository.apply_schema(recreate=True)
    # the app finds its database the way a deployment does
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("PLATFORM_TYPE", "postgres")
    monkeypatch.setenv("DELIVERY_CONFIG", str(REPO_ROOT / "docker" / "config" / "config.yaml"))
    return repository


def _fill(at: AppTest, **values: str) -> None:
    for key, value in values.items():
        for kind in (at.text_input, at.text_area, at.selectbox, at.radio):
            matches = [widget for widget in kind if widget.key == f"w_{key}"]
            if matches:
                matches[0].set_value(value)
                break
        else:
            raise AssertionError(f"no widget with key w_{key}")


def _click(at: AppTest, label: str = "", key: str = "") -> None:
    button = at.button(key=f"w_{key}") if key else next(b for b in at.button if b.label == label)
    button.click()
    at.run()
    assert not at.exception, at.exception


def test_wizard_submit_is_stored_in_postgres_and_the_pipeline_runs_from_it(
    repository, tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    at = AppTest.from_file(str(APP_FILE), default_timeout=60)
    at.run()
    assert not at.exception, at.exception

    _fill(at, project_name="Student retention study", project_unit="Institutional Research")
    _click(at, "Save and continue")
    _fill(
        at,
        requestor_name="Mina Okafor",
        fact_requestor_role="Student fellow",
        fact_sponsoring_faculty="Prof. Dana Reyes",
        owner_name="Dana Reyes",
        owner_email="dreyes@example.edu",
    )
    _click(at, "Save and continue")
    _fill(
        at,
        table_system="registrar",
        table_name="students",
        table_columns="student_id, varchar, key\nssn\ncumulative_gpa, decimal(3,2)\nentry_term",
    )
    _click(at, "Add table")
    _click(at, key="step_6")
    _click(at, key="submit")

    [summary] = repository.list_use_cases()
    stored = repository.load_use_case(summary.use_case_id)
    assert (summary.tier, summary.owner_name) == ("sandbox", "Dana Reyes")
    assert stored.governance.fact("sponsoring_faculty") == "Prof. Dana Reyes"
    assert stored.governance.fact("requestor_role") == "student_fellow"
    assert stored.model_extra["unit"] == "Institutional Research"
    assert [c["column_name"] for c in stored.source_columns][1] == "ssn"
    assert list(tmp_path.iterdir()) == []  # no JSON fallback file

    events = list(runs.run_stored(repository, summary.use_case_id, "postgres", str(tmp_path)))

    assert events[-1].result.completed, events[-1].result.state.errors
    ddl = (tmp_path / summary.use_case_id / "sql" / "ddl_complete.sql").read_text("utf-8")
    assert '"ssn"' not in ddl  # no decision was recorded, so the design leaves it out
    assert "'[REDACTED]' AS \"cumulative_gpa\"" in ddl
    [run] = repository.list_runs(summary.use_case_id)
    assert run.status == "COMPLETED"
