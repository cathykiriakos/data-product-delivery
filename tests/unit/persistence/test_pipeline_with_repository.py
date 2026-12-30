"""The pipeline reads from and records to a repository when it is given one."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from delivery.contracts import UseCaseIntake
from delivery.persistence import InMemoryRepository, stored_use_case
from delivery.pipeline import DELIVERY_AGENTS, cli, run_pipeline
from delivery.pipeline import runner as runner_module
from delivery.pipeline.agents import AgentSpec
from delivery.pipeline.feedback import FeedbackLoop, FileFeedbackStore

REPO_ROOT = Path(__file__).resolve().parents[3]
APP_DIR = REPO_ROOT / "docker" / "app"


@pytest.fixture(autouse=True)
def _in_tmp(in_tmp_cwd):
    """Artifacts and feedback files are written relative to the working directory."""


def _break_agent(monkeypatch, name: str) -> None:
    class Broken:
        def execute(self, context, config):
            return {}

    specs = tuple(
        AgentSpec(s.name, s.display, s.state_on_complete, s.prompt_file, Broken)
        if s.name == name
        else s
        for s in DELIVERY_AGENTS
    )
    monkeypatch.setattr(runner_module, "DELIVERY_AGENTS", specs)


# --- the wizard-to-pipeline path, through the port -----------------------------------


def test_a_saved_use_case_is_read_back_and_run(student_use_case):
    repository = InMemoryRepository()
    repository.save_use_case(UseCaseIntake.model_validate(student_use_case))

    intake = stored_use_case(repository, "UC-STU-001")
    result = run_pipeline(
        "UC-STU-001", intake, platform="postgres", output_dir="out", repository=repository
    )

    assert result.completed, result.state.errors
    ddl = Path(result.artifacts["ddl_script"]).read_text(encoding="utf-8")
    assert '"silver"."students_cleaned_masked"' in ddl


def test_stored_intake_produces_the_same_artifacts_as_the_original(student_use_case):
    repository = InMemoryRepository()
    repository.save_use_case(UseCaseIntake.model_validate(student_use_case))

    run_pipeline("UC-STU-001", student_use_case, platform="postgres", output_dir="direct")
    run_pipeline(
        "UC-STU-001",
        stored_use_case(repository, "UC-STU-001"),
        platform="postgres",
        output_dir="stored",
    )

    for name in ("sql/ddl_complete.sql", "tests/dq_assertions.sql", "graph.json"):
        direct = (Path("direct/UC-STU-001") / name).read_bytes()
        assert direct == (Path("stored/UC-STU-001") / name).read_bytes(), name


# --- a run is recorded -----------------------------------------------------------------


def test_completed_run_is_recorded_with_artifacts_flags_and_lineage(student_use_case):
    repository = InMemoryRepository()

    result = run_pipeline(
        "UC-STU-001", student_use_case, platform="postgres", output_dir="out", repository=repository
    )

    (run,) = repository.list_runs("UC-STU-001")
    assert run.run_id == result.state.workflow_id
    assert (run.status, run.platform, run.errors) == ("COMPLETED", "postgres", ())
    assert run.run_record["input_hash"] and run.run_record["run_id"] == run.run_id
    assert [name for name, _, _ in run.artifacts] == sorted(
        f["filename"] for f in result.artifacts["files"]
    )
    assert all(size > 0 for _, _, size in run.artifacts)
    gpa = next(f for f in run.sensitive_columns if f["column_name"] == "cumulative_gpa")
    assert gpa == {
        "column_name": "cumulative_gpa",
        "table_name": "students_cleaned",
        "sensitivity_type": "EDUCATION_RECORD",
        "label": "Likely education record",
        "sensitivity": "RESTRICTED",
        "strategy": "REDACT",
        "source": "suggested",
        "decided": "False",  # the default redaction, which nobody chose
        "decided_by": "",
        "reason": "",
    }
    assert "gold.dim_students" in run.lineage_nodes
    assert ("source.students", "bronze.students_raw") in run.lineage_edges


def test_failed_run_is_recorded_with_its_errors(student_use_case, monkeypatch):
    _break_agent(monkeypatch, "data_modeling")
    repository = InMemoryRepository()

    run_pipeline("UC-STU-001", student_use_case, platform="postgres", repository=repository)

    (run,) = repository.list_runs("UC-STU-001")
    assert run.status == "FAILED"
    assert "data_modeling output failed its contract" in run.errors[0]
    assert run.run_record is None and run.artifacts == ()
    assert run.lineage_nodes == ()


def test_run_without_a_repository_records_nothing_and_still_writes_artifacts(minimal_use_case):
    result = run_pipeline("UC-MIN-001", minimal_use_case, platform="postgres", output_dir="out")

    assert result.completed
    assert Path("out/UC-MIN-001/run_record.json").exists()


# --- feedback goes to the store ------------------------------------------------------------


def test_feedback_goes_to_the_repository_not_to_files(student_use_case, monkeypatch):
    _break_agent(monkeypatch, "data_modeling")
    repository = InMemoryRepository()

    result = run_pipeline(
        "UC-STU-001", student_use_case, platform="postgres", repository=repository
    )

    (record,) = repository.load_feedback("UC-STU-001")
    assert record["severity"] == "CRITICAL" and record["agent_name"] == "data_modeling"
    assert result.feedback_summary["total_misses"] == 1
    assert not Path("output/_feedback_loop").exists()


def test_feedback_from_an_earlier_run_is_loaded_into_the_next(student_use_case, monkeypatch):
    repository = InMemoryRepository()
    _break_agent(monkeypatch, "data_modeling")
    run_pipeline("UC-STU-001", student_use_case, platform="postgres", repository=repository)
    monkeypatch.setattr(runner_module, "DELIVERY_AGENTS", DELIVERY_AGENTS)  # the real chain again

    result = run_pipeline(
        "UC-STU-001", student_use_case, platform="postgres", repository=repository
    )

    assert result.completed
    assert result.feedback_summary["total_misses"] == 1  # the earlier miss, still on record


def test_file_store_keeps_the_latest_version_of_a_record(tmp_path):
    feedback = FeedbackLoop({}, storage_dir=str(tmp_path))
    record = feedback.record_user_feedback("w1", "UC-1", "bsa", "Stories are too coarse")

    assert feedback.resolve_miss(record.miss_id, "Split into two stories")

    reloaded = FileFeedbackStore(str(tmp_path)).load_feedback("UC-1")
    assert len(reloaded) == 1
    assert reloaded[0]["resolved"] is True
    assert reloaded[0]["resolution_notes"] == "Split into two stories"


def test_file_store_is_empty_for_an_unknown_use_case(tmp_path):
    assert FileFeedbackStore(str(tmp_path)).load_feedback("UC-NOPE") == []


def test_resolving_a_miss_updates_it_in_the_repository():
    repository = InMemoryRepository()
    feedback = FeedbackLoop({}, store=repository)
    record = feedback.record_user_feedback("w1", "UC-1", "bsa", "Too coarse")

    feedback.resolve_miss(record.miss_id, "Fixed")

    (stored,) = repository.load_feedback("UC-1")
    assert stored["resolved"] is True


# --- the CLI ----------------------------------------------------------------------------------


def test_cli_runs_the_stored_use_case_and_records_the_run(student_use_case, monkeypatch, capsys):
    repository = InMemoryRepository()
    repository.save_use_case(UseCaseIntake.model_validate(student_use_case))
    monkeypatch.setattr(cli, "open_repository", lambda config, env: repository)

    assert cli.main(["--use-case-id", "UC-STU-001"]) == 0

    assert "students_cleaned" in Path("output/UC-STU-001/sql/ddl_complete.sql").read_text("utf-8")
    assert len(repository.list_runs("UC-STU-001")) == 1


def test_cli_runs_the_empty_stub_when_the_use_case_is_not_stored(monkeypatch):
    repository = InMemoryRepository()
    monkeypatch.setattr(cli, "open_repository", lambda config, env: repository)

    assert cli.main(["--use-case-id", "UC-NEW-001"]) == 0
    assert len(repository.list_runs("UC-NEW-001")) == 1


def test_cli_platform_defaults_to_the_environment(monkeypatch):
    monkeypatch.setenv("DEPLOYMENT_MODE", "databricks")
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert cli.main(["--use-case-id", "UC-1"]) == 0

    report = json.loads(Path("output/UC-1/validation_report.json").read_text("utf-8"))
    assert report["dialect"] == "databricks"


# --- no SQL outside the persistence layer ---------------------------------------------------------


@pytest.mark.parametrize(
    "module",
    ["streamlit_artifact_viewer.py", "graph_explorer.py", "schema_setup.py",
     "csv_bulk_loader.py", "multi_agent_delivery.py"],
)
def test_entrypoint_does_not_talk_to_the_database_directly(module):
    source = (APP_DIR / module).read_text(encoding="utf-8")

    assert "psycopg2" not in source
    assert "use_case_master" not in source


@pytest.mark.parametrize(
    ("driver", "adapter"),
    [
        ("psycopg2", "delivery/persistence/postgres.py"),
        ("databricks import sql", "delivery/persistence/unity_catalog.py"),
    ],
)
def test_only_the_adapter_imports_its_driver(driver, adapter):
    importers = sorted(
        path.relative_to(REPO_ROOT).as_posix()
        for path in (REPO_ROOT / "delivery").rglob("*.py")
        if driver in path.read_text(encoding="utf-8")
    )

    assert importers == [adapter]
