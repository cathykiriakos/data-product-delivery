"""Every module under docker/app is reached from an entrypoint or a test.

The legacy eight-agent pipeline sat under ``docker/app`` for a year with no
importer. This test keeps that from happening again: a module that nothing
imports is deleted or given a caller, never left.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
APP_DIR = REPO_ROOT / "docker" / "app"

# Programs. Compose, the Dockerfiles and CI run these by name.
ENTRYPOINTS = {
    "streamlit_app",
    "multi_agent_delivery",
    "schema_setup",
    "csv_bulk_loader",
}

_IMPORT = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))", re.MULTILINE)


def _modules() -> dict[str, Path]:
    found = {}
    for path in APP_DIR.rglob("*.py"):
        if "__pycache__" in path.parts or path.name == "__init__.py":
            continue
        found[".".join(path.relative_to(APP_DIR).with_suffix("").parts)] = path
    return found


def _imported_names(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    return {(a or b).split(".")[0] for a, b in _IMPORT.findall(text)} | {
        (a or b) for a, b in _IMPORT.findall(text)
    }


def test_every_app_module_has_an_importer_or_is_an_entrypoint():
    modules = _modules()
    sources = list(modules.values()) + list((REPO_ROOT / "tests").rglob("*.py"))
    imported: set[str] = set()
    for path in sources:
        imported |= _imported_names(path)

    orphans = sorted(
        name
        for name in modules
        if name not in ENTRYPOINTS and name not in imported and name.split(".")[-1] not in imported
    )

    assert orphans == [], "delete these or give them a caller"


def test_no_legacy_prompts_remain_and_every_package_prompt_is_used():
    assert not (REPO_ROOT / "docker" / "prompts").exists()

    prompt_dir = REPO_ROOT / "delivery" / "pipeline" / "prompts"
    prompts = sorted(p.stem for p in prompt_dir.glob("*.txt"))
    agents_text = "".join(
        p.read_text(encoding="utf-8")
        for p in (REPO_ROOT / "delivery" / "pipeline").rglob("*.py")
    )
    unused = [name for name in prompts if name not in agents_text]

    assert len(prompts) == 7
    assert unused == []


def test_the_app_folder_holds_no_banking_era_module():
    names = set(_modules())

    for gone in (
        "agent_orchestration",
        "bi_enhanced_agents",
        "bi_enhanced_orchestration",
        "run_agentic_solution",
        "tableau_integration",
        "bi_parser_utility",
        "bi_database_connectors",
        "report_metadata_discovery",
        "ddl_generator",
        "agent_metadata_writer",
    ):
        assert gone not in names
