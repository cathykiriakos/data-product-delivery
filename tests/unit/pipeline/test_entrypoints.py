"""The entrypoints call the shared loop: the CLI, the script shim and the viewer."""

from __future__ import annotations

import json
import subprocess
import sys
import types
from pathlib import Path

import pytest

from nidata.pipeline import cli

REPO_ROOT = Path(__file__).resolve().parents[3]
APP_DIR = REPO_ROOT / "docker" / "app"


@pytest.fixture(autouse=True)
def _in_tmp(in_tmp_cwd):
    """The feedback loop and artifacts write relative to the working directory."""


# --- CLI -----------------------------------------------------------------------


def test_cli_runs_without_a_config_or_intake_file(capsys):
    exit_code = cli.main(["--use-case-id", "UC-CLI-001", "--platform", "postgresql"])

    assert exit_code == 0
    assert "Status: COMPLETED" in capsys.readouterr().out
    assert Path("output/UC-CLI-001/sql/ddl_complete.sql").exists()


def test_cli_reads_the_intake_file(minimal_use_case, capsys):
    Path("intake.json").write_text(json.dumps(minimal_use_case), encoding="utf-8")

    exit_code = cli.main(
        [
            "--use-case-id",
            minimal_use_case["use_case_id"],
            "--use-case-file",
            "intake.json",
            "--platform",
            "postgresql",
            "--output-dir",
            "out",
        ]
    )

    assert exit_code == 0
    ddl = Path("out/UC-MIN-001/sql/ddl_complete.sql").read_text(encoding="utf-8")
    assert '"bronze"."enrollment_raw"' in ddl


def test_cli_fails_loudly_on_a_missing_intake_file():
    with pytest.raises(FileNotFoundError):
        cli.main(["--use-case-id", "UC-1", "--use-case-file", "missing.json"])


def test_cli_rejects_an_unknown_platform():
    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--use-case-id", "UC-1", "--platform", "snowflake"])

    assert exit_info.value.code == 2


def test_cli_accepts_the_legacy_platform_names(capsys):
    for name in ("standalone", "postgresql", "generic"):
        assert cli.main(["--use-case-id", "UC-1", "--platform", name]) == 0

    assert '"dialect": "postgres"' in Path("output/UC-1/validation_report.json").read_text(
        encoding="utf-8"
    )


def test_script_shim_runs_from_a_checkout_without_installing_the_package():
    # This is the command the Databricks MCP server shells out to.
    completed = subprocess.run(
        [
            sys.executable,
            str(APP_DIR / "multi_agent_delivery.py"),
            "--use-case-id",
            "UC-SHIM-001",
            "--platform",
            "postgresql",
        ],
        capture_output=True,
        stdin=subprocess.DEVNULL,  # pytest's captured stdin is not inheritable on Windows
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert "Status: COMPLETED" in completed.stdout


# --- viewer ----------------------------------------------------------------------


class _FakeStatus:
    def __init__(self, label: str):
        self.label = label
        self.state = "running"
        self.lines: list[str] = []

    def update(self, label: str, state: str) -> None:
        self.label, self.state = label, state

    def write(self, text: str) -> None:
        self.lines.append(text)


@pytest.fixture
def viewer(monkeypatch):
    """The viewer module, imported against a stand-in for Streamlit."""
    fake = types.ModuleType("streamlit")
    fake.statuses = []
    fake.messages = []

    def status(label, expanded=False):
        widget = _FakeStatus(label)
        fake.statuses.append(widget)
        return widget

    fake.status = status
    fake.json = lambda value: fake.messages.append(("json", value))
    fake.success = lambda text: fake.messages.append(("success", text))
    fake.error = lambda text: fake.messages.append(("error", text))

    monkeypatch.setitem(sys.modules, "streamlit", fake)
    monkeypatch.delitem(sys.modules, "streamlit_artifact_viewer", raising=False)
    monkeypatch.delitem(sys.modules, "graph_explorer", raising=False)
    import streamlit_artifact_viewer

    yield streamlit_artifact_viewer, fake
    sys.modules.pop("streamlit_artifact_viewer", None)
    sys.modules.pop("graph_explorer", None)


def _stored(use_case: dict):
    """A repository that holds the use case, as the viewer's launcher expects."""
    from nidata.contracts import UseCaseIntake
    from nidata.persistence import InMemoryRepository

    repository = InMemoryRepository()
    repository.save_use_case(UseCaseIntake.model_validate(use_case))
    return repository


def test_viewer_renders_one_completed_status_per_agent(viewer, minimal_use_case):
    module, fake = viewer

    module.run_pipeline_with_progress(
        _stored(minimal_use_case), "UC-MIN-001", "postgresql", "out", None
    )

    assert len(fake.statuses) == 7
    assert all(widget.state == "complete" for widget in fake.statuses)
    assert fake.statuses[0].label == "Assessment & Discovery Agent: COMPLETE"
    assert [kind for kind, _ in fake.messages] == ["json", "success"]
    assert Path("out/UC-MIN-001/delivery_summary.md").exists()


def test_viewer_shows_a_failed_agent_and_the_error(viewer, minimal_use_case, monkeypatch):
    module, fake = viewer
    from nidata.pipeline import DELIVERY_AGENTS
    from nidata.pipeline import runner as runner_module
    from nidata.pipeline.agents import AgentSpec

    class Broken:
        def execute(self, context, config):
            return {}

    specs = tuple(
        AgentSpec(s.name, s.display, s.state_on_complete, s.prompt_file, Broken)
        if s.name == "data_architect"
        else s
        for s in DELIVERY_AGENTS
    )
    monkeypatch.setattr(runner_module, "DELIVERY_AGENTS", specs)

    module.run_pipeline_with_progress(
        _stored(minimal_use_case), "UC-MIN-001", "postgresql", "out", None
    )

    assert [widget.state for widget in fake.statuses] == ["complete", "error"]
    assert "failed its contract" in fake.statuses[1].label
    assert [kind for kind, _ in fake.messages] == ["error"]


def test_viewer_reports_a_use_case_that_is_not_stored_and_runs_nothing(viewer):
    module, fake = viewer
    from nidata.persistence import InMemoryRepository

    module.run_pipeline_with_progress(InMemoryRepository(), "UC-NOPE", "postgresql", "out", None)

    assert fake.statuses == []
    assert fake.messages == [("error", "use case 'UC-NOPE' was not found")]
    assert not Path("out").exists()


def test_viewer_does_not_reach_into_runner_internals():
    source = (APP_DIR / "streamlit_artifact_viewer.py").read_text(encoding="utf-8")

    for forbidden in ("MultiAgentDeliveryOrchestrator", "_call_claude", "_generate_artifacts"):
        assert forbidden not in source


def test_demo_runner_does_not_reach_into_runner_internals():
    source = (APP_DIR / "demo_runner.py").read_text(encoding="utf-8")

    for forbidden in ("MultiAgentDeliveryOrchestrator", "_call_claude", "_generate_artifacts"):
        assert forbidden not in source


# --- docker build context ---------------------------------------------------------


def test_compose_builds_from_the_repository_root():
    import yaml

    compose = yaml.safe_load(
        (REPO_ROOT / "docker/docker/docker-compose.yml").read_text(encoding="utf-8")
    )
    builds = [service["build"] for service in compose["services"].values() if "build" in service]

    assert builds, "expected at least one built service"
    for build in builds:
        assert build["context"] == "../.."
        assert (REPO_ROOT / build["dockerfile"]).exists()


@pytest.mark.parametrize("dockerfile", ["Dockerfile", "Dockerfile.streamlit"])
def test_dockerfile_copies_the_shared_package_from_root_relative_paths(dockerfile):
    lines = (REPO_ROOT / "docker/docker" / dockerfile).read_text(encoding="utf-8").splitlines()
    copies = [line.split() for line in lines if line.startswith("COPY ")]

    assert ["COPY", "nidata/", "/app/nidata/"] in copies
    for _, source, _ in copies:
        assert not source.startswith(".."), f"{source} reaches above the build context"
        assert (REPO_ROOT / source).exists(), f"{source} does not exist in the build context"


def test_dockerignore_keeps_the_package_and_app_in_the_context():
    ignored = {
        line.strip()
        for line in (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }

    for needed in ("nidata", "docker", "docker/app", "docker/config", "docker/requirements.txt"):
        assert needed not in ignored
    for unwanted in ("tests", "output", "docker/output", ".git"):
        assert unwanted in ignored
