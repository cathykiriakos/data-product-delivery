"""Banking-era vocabulary does not come back.

The scan covers every tracked text file. A path may hold a term only if the
allowlist names it. There are two kinds of entry:

- ``PERMANENT``: files that describe what was removed or forbid it, such as the
  removal ledger, the decision records and the rules in ``CLAUDE.md``.
- ``PENDING``: paths a later slice removes or rewrites. Each names that slice.

Both directions are enforced. A term outside the allowlist fails, and so does a
``PENDING`` entry that no longer matches anything, so finished cleanup cannot
leave a stale exemption behind. Do not add an entry for new code: remove the
term.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

# The boundaries are letters and digits only, so a term inside an identifier
# such as ``is_approver`` or ``CREDIT_CARD_NUMBER`` is still found. A word
# boundary would treat the underscore as part of the word and miss it.
TERMS = re.compile(
    r"(?<![a-z0-9])("
    r"sox|sarbanes|bcbs|basel|glba|pci(-dss)?|ccar|dfast|sr 11-7|aml|kyc"
    r"|credit[ _]risk|credit[ _]card|bank[ _]account"
    r"|approvers?|admin[ _]override|sign-?offs?"
    r")(?![a-z0-9])",
    re.IGNORECASE,
)

BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".mp4", ".twbx", ".pbix"}

# Files that record or forbid the vocabulary. These stay.
PERMANENT = (
    "CLAUDE.md",
    "docs/adr/",
    "docs/plans/",
    "docs/program-management/",
    "tests/governance/",
    "tests/unit/governance/",
)

# Paths a later slice removes or rewrites: prefix -> the slice that clears it.
PENDING = {
    "docker/docker/": "U6",  # schema.sql: approval and override tables, banking seeds
    "docker/app/streamlit_app.py": "U7",  # the approver checkbox in the wizard
    "README.md": "U8",
    "SOLUTION_ARCHITECTURE.md": "U8",
    "docs/user-guides/": "U8",
    "docker/output/": "U8",  # credit-risk demo artifacts
    "docker/artifacts/": "U8",
    "output/": "U8",
    "tests/e2e/": "U8",
    "tests/stress/": "U8",
    ".vscode/tasks.json": "U8",  # tasks that run the credit-risk suites
    "databricks/": "U9",
    "tests/e2e_databricks/": "U9",
    "docker/app/bi_enhanced_agents.py": "U12",  # legacy pipeline
    "docker/app/bi_enhanced_orchestration.py": "U12",
}


def _tracked_files() -> list[str]:
    git = shutil.which("git")
    if git is None:
        pytest.skip("git is not installed")
    completed = subprocess.run(
        [git, "ls-files"],
        cwd=REPO_ROOT,
        capture_output=True,
        stdin=subprocess.DEVNULL,
        text=True,
        check=True,
    )
    return completed.stdout.split("\n")


def _files_with_terms() -> dict[str, list[str]]:
    """Tracked text file -> the distinct terms found in it."""
    found: dict[str, list[str]] = {}
    for relative in _tracked_files():
        path = REPO_ROOT / relative
        if not relative or not path.is_file() or path.suffix.lower() in BINARY_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        terms = sorted({match.group(0).lower() for match in TERMS.finditer(text)})
        if terms:
            found[relative] = terms
    return found


def _allowed(relative: str, prefixes) -> bool:
    return any(relative == prefix or relative.startswith(prefix) for prefix in prefixes)


@pytest.fixture(scope="module")
def files_with_terms() -> dict[str, list[str]]:
    return _files_with_terms()


def test_no_banking_term_outside_the_allowlist(files_with_terms):
    offenders = {
        relative: terms
        for relative, terms in files_with_terms.items()
        if not _allowed(relative, PERMANENT) and not _allowed(relative, PENDING)
    }

    assert offenders == {}, "remove these terms; do not extend the allowlist for new code"


def test_every_pending_entry_still_has_something_to_clear(files_with_terms):
    stale = [
        f"{prefix} ({slice_id})"
        for prefix, slice_id in PENDING.items()
        if not any(_allowed(relative, [prefix]) for relative in files_with_terms)
    ]

    assert stale == [], "these paths are clean now: delete their PENDING entries"


def test_the_shared_package_and_its_config_are_clean(files_with_terms):
    dirty = [
        relative
        for relative in files_with_terms
        if relative.startswith(("nidata/", "docker/config/", ".claude/skills/", "docker/prompts/"))
    ]

    assert dirty == []


@pytest.mark.parametrize(
    "text",
    [
        "SOX Compliance",
        "is_approver = st.checkbox",
        "requires sign-off from the committee",
        "signoff",
        "CREDIT_CARD",
        "bank account number",
        "PCI-DSS",
        "admin_override",
        "approvers = [s for s in stakeholders]",
        "APPROVER_ASSIGNED",
    ],
)
def test_scan_finds_each_kind_of_term(text):
    assert TERMS.search(text)


@pytest.mark.parametrize(
    "text",
    [
        "approval of the protocol by the IRB",  # the IRB approves protocols; that word stays
        "the owner approves nothing here",
        "a soxhlet extractor",
        "basellayer",
        "epci",
        "student_account_balance",
    ],
)
def test_scan_leaves_ordinary_words_alone(text):
    assert not TERMS.search(text)
