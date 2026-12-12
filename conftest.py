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


@pytest.fixture
def in_tmp_cwd(tmp_path, monkeypatch):
    """Run in an empty directory. The feedback loop writes relative to the CWD."""
    monkeypatch.chdir(tmp_path)
    return tmp_path
