"""Banking-era vocabulary does not come back.

The scan covers every tracked text file. A path may hold a term only if the
allowlist names it. There are two kinds of entry:

- ``PERMANENT``: files that describe what was removed or forbid it, such as the
  removal ledger, the decision records and the rules in ``CLAUDE.md``.
- ``PENDING``: paths a later slice removes or rewrites. Each names that slice.
- ``PACK_FOLDERS``: a domain pack whose field has this vocabulary may use it
  inside its own folder and nowhere else (plan decision 1, ADR 0021). Its
  tests, its demo and every other pack stay clean.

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
# Nothing is pending. A new entry here needs a slice that removes it.
PENDING: dict[str, str] = {}

# A pack may name the regulations and the data of its own field inside its own
# folder. The finance pack is the only one whose field has this vocabulary.
PACK_FOLDERS = ("delivery/domains/finance/",)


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
        if not _allowed(relative, PERMANENT)
        and not _allowed(relative, PENDING)
        and not _allowed(relative, PACK_FOLDERS)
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
        if relative.startswith(
            ("delivery/", "docker/config/", ".claude/skills/", "docker/prompts/")
        )
        and not _allowed(relative, PACK_FOLDERS)
    ]

    assert dirty == []


def test_only_the_finance_pack_uses_its_vocabulary_and_it_does(files_with_terms):
    """The exemption is for one pack's own folder, not for its demo, its tests or another pack."""
    packs = [
        relative
        for relative in files_with_terms
        if relative.startswith(("delivery/domains/", "tests/fixtures/", "tests/unit/domains/"))
    ]

    assert packs, "the finance pack no longer needs its exemption: remove PACK_FOLDERS"
    assert all(_allowed(relative, PACK_FOLDERS) for relative in packs), packs
    assert all(relative.startswith("delivery/domains/finance/") for relative in packs)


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
