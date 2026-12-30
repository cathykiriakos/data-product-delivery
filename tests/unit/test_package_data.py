"""Every data file the package reads at run time ships in the built package.

The prompts, templates, domain packs and the table manifest are loaded with
``importlib.resources`` or a path beside the module. A file that is tracked in
``delivery/`` but matched by no ``package-data`` pattern would be present in a
checkout and missing from a wheel, and the Databricks App bundle and the
Docker images install from the checkout, so only the wheel would break.
"""

from __future__ import annotations

import fnmatch
import subprocess
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE = REPO_ROOT / "delivery"


def _package_data_patterns() -> list[str]:
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return pyproject["tool"]["setuptools"]["package-data"]["delivery"]


def _tracked_data_files() -> list[str]:
    completed = subprocess.run(
        ["git", "ls-files", "delivery"],
        cwd=REPO_ROOT,
        capture_output=True,
        stdin=subprocess.DEVNULL,
        text=True,
        check=True,
    )
    return [
        line.removeprefix("delivery/")
        for line in completed.stdout.split("\n")
        if line and not line.endswith(".py")
    ]


def test_every_tracked_data_file_matches_a_package_data_pattern():
    patterns = _package_data_patterns()
    unmatched = [
        relative
        for relative in _tracked_data_files()
        if not any(fnmatch.fnmatch(relative, pattern) for pattern in patterns)
    ]

    assert unmatched == [], "add a package-data pattern in pyproject.toml for these files"


def test_every_package_data_pattern_matches_something():
    files = _tracked_data_files()
    idle = [
        pattern
        for pattern in _package_data_patterns()
        if not any(fnmatch.fnmatch(relative, pattern) for relative in files)
    ]

    assert idle == [], "these package-data patterns match no tracked file"
