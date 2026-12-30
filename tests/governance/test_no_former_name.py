"""The former product name does not come back.

The package, the environment variables, the schema, the Compose names and the
user interface were renamed in S3 (ADR 0015). The scan covers every tracked
text file. Only the documents that record the history may hold the old name:
the decision records, the plans and the ledger.
"""

from __future__ import annotations

import re

import pytest

from tests.governance.test_no_banking_terms import (
    BINARY_SUFFIXES,
    REPO_ROOT,
    _allowed,
    _tracked_files,
)

# Case-insensitive, so the identifier, the environment variable prefix and the
# display name are all caught, inside or outside a longer word.
FORMER_NAME = re.compile(r"nidata", re.IGNORECASE)

HISTORY = (
    "docs/adr/",
    "docs/plans/",
    "docs/program-management/",
    "tests/governance/test_no_former_name.py",
)


def _files_with_the_former_name() -> list[str]:
    found: list[str] = []
    for relative in _tracked_files():
        path = REPO_ROOT / relative
        if not relative or not path.is_file() or path.suffix.lower() in BINARY_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if FORMER_NAME.search(text):
            found.append(relative)
    return found


def test_the_former_name_appears_only_in_the_history():
    offenders = [
        relative
        for relative in _files_with_the_former_name()
        if not _allowed(relative, HISTORY)
    ]

    assert offenders == [], "the product is Data Product Delivery; the package is `delivery`"


def test_no_tracked_path_carries_the_former_name():
    assert [path for path in _tracked_files() if FORMER_NAME.search(path)] == []


@pytest.mark.parametrize("text", ["import nidata.pipeline", "NIDATA_CATALOG", "Welcome to NiData"])
def test_the_pattern_catches_each_form(text):
    assert FORMER_NAME.search(text)
