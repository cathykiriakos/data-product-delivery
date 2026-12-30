"""The Databricks Apps bundle holds the same wizard that runs in Docker."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
BUILD = REPO_ROOT / "databricks" / "app" / "build.py"


@pytest.fixture(scope="module")
def build_module():
    spec = importlib.util.spec_from_file_location("databricks_app_build", BUILD)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_bundle_holds_the_wizard_the_package_and_the_config(build_module, tmp_path):
    out = tmp_path / "bundle"

    entries = build_module.build(out)

    expected = {
        "streamlit_app.py",
        "streamlit_artifact_viewer.py",
        "delivery",
        "config",
        "app.yaml",
    }
    assert expected <= set(entries)
    assert (out / "config" / "config.yaml").is_file()
    assert (out / "delivery" / "domains" / "education" / "policy.yaml").is_file()
    assert (out / "requirements.txt").is_file()
    assert not list(out.rglob("__pycache__"))


def test_the_bundle_wizard_is_byte_identical_to_the_docker_one(build_module, tmp_path):
    out = tmp_path / "bundle"
    build_module.build(out)

    for name in ("streamlit_app.py", "streamlit_artifact_viewer.py", "graph_explorer.py"):
        assert (out / name).read_bytes() == (REPO_ROOT / "docker" / "app" / name).read_bytes()


def test_app_yaml_runs_streamlit_on_the_databricks_platform():
    app = yaml.safe_load((REPO_ROOT / "databricks" / "app" / "app.yaml").read_text("utf-8"))

    assert app["command"][:3] == ["streamlit", "run", "streamlit_app.py"]
    env = {entry["name"]: entry for entry in app["env"]}
    assert env["DEPLOYMENT_MODE"]["value"] == "databricks"
    assert "valueFrom" in env["DATABRICKS_TOKEN"], "the token comes from a secret, never a value"
    assert "value" not in env["DATABRICKS_TOKEN"]


def test_app_requirements_pin_what_docker_pins():
    docker = dict(_pins(REPO_ROOT / "docker" / "requirements.txt"))
    app = dict(_pins(REPO_ROOT / "databricks" / "app" / "requirements.txt"))

    for name in ("streamlit", "pandas", "numpy", "pyarrow", "pydantic", "sqlglot"):
        assert app[name] == docker[name], name
    assert "psycopg2-binary" not in app
    assert "databricks-sql-connector" in app


def test_the_notebooks_and_the_test_requirements_pin_what_docker_pins():
    """Dependabot does not read a `%pip install` line, so a test holds it in step."""
    docker = dict(_pins(REPO_ROOT / "docker" / "requirements.txt"))
    tests = dict(_pins(REPO_ROOT / "requirements-test.txt"))
    shared = ("pydantic", "sqlglot", "Jinja2", "PyYAML", "openpyxl")

    for name in shared:
        assert tests[name] == docker[name], name
    for notebook in sorted((REPO_ROOT / "databricks" / "notebooks").glob("*.py")):
        (line,) = [
            ln for ln in notebook.read_text(encoding="utf-8").splitlines() if "%pip install" in ln
        ]
        pinned = dict(part.split("==") for part in line.split() if "==" in part)
        assert pinned == {name: docker[name] for name in shared}, notebook.name


def _pins(path: Path) -> list[tuple[str, str]]:
    pins = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if "==" in line:
            name, version = line.split("==")
            pins.append((name.strip(), version.strip()))
        elif line and not line.startswith("#"):
            pins.append((line.split(">")[0].split("<")[0].strip(), ""))
    return pins
