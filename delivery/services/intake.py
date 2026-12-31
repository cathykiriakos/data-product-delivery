"""Collect, review, save and submit a use-case intake.

A draft is the intake as a plain dictionary, in the shape of the intake
contract. A draft and a submitted use case are the same stored document: a
draft has no ``submitted_on`` date.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from pydantic import ValidationError

from delivery.contracts import GapReport, QuarantineItem, UseCaseIntake
from delivery.governance import ColumnFlag, SensitivityType, flag_column, suggested_type
from delivery.governance.classification import use_profile
from delivery.governance.evaluate import evaluate
from delivery.governance.profile import profile_for
from delivery.governance.quarantine import is_quarantined
from delivery.governance.tiers import sandbox_expiry
from delivery.persistence.port import Repository, UseCaseNotFound, UseCaseSummary
from delivery.profiling import FileProfile, column_rows, file_record, profile_file, record_file
from delivery.services import quarantine as quarantine_service

Draft = dict[str, Any]

COLLECTIONS = (
    "source_files",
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

_LABELS = {
    "use_case_name": "Project name",
    "use_case_id": "Project identifier",
    "requestor": "Requester",
    "owner": "Responsible person",
    "backup_owner": "Backup contact",
    "technical_contact": "Technical contact",
    "access_end_date": "Fellow end date",
    "domain_facts": "Facts",
    "project_end_date": "Project end date",
    "storage_estimate_gb": "Storage estimate",
    "agreements": "Data use agreement",
    "expiry": "end date",
    "source_files": "Uploaded file",
    "received_on": "date received",
    "reference": "reference",
}


class IntakeRejected(ValueError):
    """The draft does not meet the intake contract. ``problems`` says where."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


class NoStorage(RuntimeError):
    """No database is configured, so nothing can be saved."""

    def __init__(self) -> None:
        super().__init__(
            "No database is configured, so this request cannot be saved. "
            "Set DATABASE_URL and run schema setup."
        )


@dataclass(frozen=True)
class Review:
    """A draft checked against the contract and the policy, with nothing saved."""

    intake: UseCaseIntake | None
    problems: list[str]
    report: GapReport | None


@dataclass(frozen=True)
class Submission:
    intake: UseCaseIntake
    report: GapReport
    expires_on: date
    quarantine: list[QuarantineItem]


def new_draft(now: datetime) -> Draft:
    """An empty draft with a new identifier."""
    draft: Draft = {name: [] for name in COLLECTIONS}
    draft.update(
        use_case_id=f"UC-{now:%Y%m%d-%H%M%S}",
        use_case_name="",
        description="",
        governance={"domain_facts": {}, "agreements": []},
    )
    return draft


def _problem(error: dict[str, Any]) -> str:
    where = [_LABELS.get(str(part), str(part)) for part in error["loc"] if part != "governance"]
    message = str(error["msg"]).removeprefix("Value error, ")
    return f"{' / '.join(where)}: {message}" if where else message


def _pruned(value: Any) -> Any:
    """Governance facts without the blanks a form leaves behind.

    An empty text box means "not recorded", which the contract spells as a
    missing key.
    """
    if isinstance(value, dict):
        pruned = {key: _pruned(item) for key, item in value.items()}
        return {key: item for key, item in pruned.items() if item not in ("", None)}
    if isinstance(value, list):
        return [_pruned(item) for item in value]
    return value.strip() if isinstance(value, str) else value


def _contract_shape(draft: Draft) -> Draft:
    """The draft as the contract reads it. Rows pass through as entered."""
    governance = _pruned(draft.get("governance") or {})
    for role in ("requestor", "owner", "backup_owner", "technical_contact"):
        if not governance.get(role, {}).get("name"):  # a person with no name was not entered
            governance.pop(role, None)
    governance["agreements"] = [a for a in governance.get("agreements", []) if a.get("reference")]
    return {
        **draft,
        "use_case_name": str(draft.get("use_case_name") or "").strip(),
        "governance": governance,
    }


def _validated(draft: Draft) -> UseCaseIntake:
    try:
        return UseCaseIntake.model_validate(_contract_shape(draft))
    except ValidationError as error:
        raise IntakeRejected([_problem(e) for e in error.errors()]) from error


def review(draft: Draft, today: date, appetite: str | None = None) -> Review:
    """What submitting this draft today would find. Saves nothing.

    The profile is the organization's ``appetite`` (else the configured one)
    and the tree answers in the draft's own domain facts.
    """
    try:
        intake = _validated(draft)
    except IntakeRejected as rejected:
        return Review(None, rejected.problems, None)
    profile = profile_for(intake, appetite)
    with use_profile(profile):
        return Review(intake, [], evaluate(intake, today, profile=profile))


def _require(repository: Repository | None) -> Repository:
    if repository is None:
        raise NoStorage()
    return repository


def save_draft(
    repository: Repository | None,
    draft: Draft,
    today: date | None = None,
    appetite: str | None = None,
) -> UseCaseIntake:
    """Store the draft as it is. Raises ``IntakeRejected`` or ``NoStorage``.

    When the use case was already submitted, it stays submitted on its first
    date, and its quarantine records are brought up to date as well, so a
    restricted column added in the edit is quarantined straight away and not
    only at the next run.
    """
    repository = _require(repository)
    governance = {**(draft.get("governance") or {})}
    if not governance.get("submitted_on"):
        submitted_on = _submitted_on(repository, str(draft.get("use_case_id") or ""))
        if submitted_on is not None:
            governance["submitted_on"] = submitted_on.isoformat()
    intake = _validated({**draft, "governance": governance})
    repository.save_use_case(intake)
    if intake.governance.submitted_on is not None:
        quarantine_service.sync(repository, intake, today or date.today(), appetite)
    return intake


def _submitted_on(repository: Repository, use_case_id: str) -> date | None:
    """When the stored use case was submitted, or None when it never was or is not stored."""
    try:
        return repository.load_use_case(use_case_id).governance.submitted_on
    except UseCaseNotFound:
        return None


def load_draft(repository: Repository | None, use_case_id: str) -> Draft:
    """A stored intake as a draft. Raises ``UseCaseNotFound`` or ``NoStorage``."""
    stored = _require(repository).load_use_case(use_case_id).model_dump(mode="json")
    draft = new_draft(datetime.min)
    draft.update(stored)
    return draft


def list_saved(repository: Repository | None) -> list[UseCaseSummary]:
    """Every stored use case, drafts included, most recent first."""
    return repository.list_use_cases() if repository is not None else []


def submit(
    repository: Repository | None,
    draft: Draft,
    today: date,
    appetite: str | None = None,
) -> Submission:
    """Save the draft as a submitted use case. A new one starts in Sandbox today.

    Nothing in the gap report stops a submission. Only a draft the contract
    rejects, or a missing database, does. Submitting again keeps the first
    submission date, so an edit does not extend the Sandbox period.

    A restricted column with no decision does not stop it either. The column
    is left out of the design and gets a quarantine record.
    """
    repository = _require(repository)
    governance = {**(draft.get("governance") or {})}
    governance["submitted_on"] = governance.get("submitted_on") or today.isoformat()
    intake = _validated({**draft, "governance": governance})
    repository.save_use_case(intake)
    profile = profile_for(intake, appetite)
    with use_profile(profile):
        return Submission(
            intake,
            evaluate(intake, today, profile=profile),
            sandbox_expiry(intake.governance.submitted_on, profile),
            quarantine_service.sync(repository, intake, today, appetite),
        )


# --- source tables and their columns ---------------------------------------------------

_KEY_WORDS = {"key": "is_primary_key", "pk": "is_primary_key", "join": "is_foreign_key"}
# A comma that separates fields, not the one inside a type such as DECIMAL(3,2).
_FIELD_COMMA = re.compile(r",(?![^()]*\))")


def columns_from_text(table_name: str, text: str) -> list[dict[str, Any]]:
    """Column rows from one column per line: ``name, type, key``.

    The type defaults to text. The third word is optional: ``key`` marks the
    table's key and ``join`` marks a column that links to another table.
    """
    rows = []
    for line in text.splitlines():
        parts = [part.strip() for part in _FIELD_COMMA.split(line.replace("\t", ","))]
        if not parts[0]:
            continue
        row: dict[str, Any] = {
            "table_name": table_name,
            "column_name": parts[0],
            "data_type": (parts[1] if len(parts) > 1 and parts[1] else "VARCHAR").upper(),
        }
        for word in parts[2:]:
            marker = _KEY_WORDS.get(word.lower())
            if marker:
                row[marker] = "true"
        rows.append(row)
    return rows


def add_source_table(draft: Draft, system_name: str, table_name: str, columns_text: str) -> int:
    """Add a table and its columns, replacing a table of the same name.

    Returns the number of columns read.
    """
    remove_source_table(draft, table_name)
    draft["source_tables"].append({"table_name": table_name, "schema_name": system_name})
    if system_name and system_name not in {s.get("system_name") for s in draft["source_systems"]}:
        draft["source_systems"].append({"system_name": system_name})
    columns = columns_from_text(table_name, columns_text)
    draft["source_columns"].extend(columns)
    return len(columns)


def remove_source_table(draft: Draft, table_name: str) -> None:
    """Remove a table, its columns, and the record of a file that held nothing else."""
    for collection in ("source_tables", "source_columns"):
        draft[collection] = [row for row in draft[collection] if row["table_name"] != table_name]
    for file in draft.get("source_files", []):
        file["tables"] = [name for name in file["tables"] if name != table_name]
    draft["source_files"] = [file for file in draft.get("source_files", []) if file["tables"]]


def columns_as_text(draft: Draft, table_name: str) -> str:
    """A table's columns in the form ``columns_from_text`` reads."""
    lines = []
    for row in draft["source_columns"]:
        if row["table_name"] != table_name:
            continue
        words = [row["column_name"], str(row.get("data_type") or "VARCHAR")]
        words += [word for word, marker in _KEY_WORDS.items() if word != "pk" and row.get(marker)]
        lines.append(", ".join(words))
    return "\n".join(lines)


def update_source_columns(draft: Draft, table_name: str, columns_text: str) -> int:
    """Replace a table's columns with the edited text. Returns the number of columns.

    A column whose name is unchanged keeps what else is recorded on it: its
    profile and any decision.
    """
    rows = draft["source_columns"]
    known = {row["column_name"]: row for row in rows if row["table_name"] == table_name}
    edited = columns_from_text(table_name, columns_text)
    merged = []
    for row in edited:
        kept = {
            key: value
            for key, value in known.get(row["column_name"], {}).items()
            if key not in _KEY_WORDS.values()
        }
        merged.append({**kept, **row})
    draft["source_columns"] = [row for row in rows if row["table_name"] != table_name] + merged
    return len(merged)


# --- uploaded files ---------------------------------------------------------------------


def add_profiled_file(
    draft: Draft,
    file_name: str,
    data: bytes,
    today: date,
    supplier: str = "",
    received_on: str = "",
    agreement_reference: str = "",
) -> FileProfile:
    """Profile an uploaded file and pre-fill the draft from it.

    Each table in the file becomes a source table with a column row per
    column, replacing a table of the same name and every table an earlier
    version of the same file gave. The file is recorded once per checksum.
    Nothing of the file's content is kept. Raises ``ProfileError``.
    """
    profile = profile_file(file_name, data)
    record_file(draft, file_record(profile, today, supplier, received_on, agreement_reference))
    system_name = supplier.strip() or profile.file_name
    # A new version of a file replaces every table the old one gave, so a sheet
    # that was removed or renamed does not stay in the draft.
    replaced = {table.table_name for table in profile.tables} | {
        row["table_name"]
        for row in draft["source_tables"]
        if row.get("source_file") == profile.file_name
    }
    for collection in ("source_tables", "source_columns"):
        draft[collection] = [row for row in draft[collection] if row["table_name"] not in replaced]
    for table in profile.tables:
        draft["source_tables"].append(
            {
                "table_name": table.table_name,
                "schema_name": system_name,
                "source_file": profile.file_name,
                "row_count": table.row_count,
            }
        )
    if system_name not in {s.get("system_name") for s in draft["source_systems"]}:
        draft["source_systems"].append({"system_name": system_name})
    draft["source_columns"].extend(column_rows(profile))
    return profile


# --- column decisions -------------------------------------------------------------------


@dataclass(frozen=True)
class Candidate:
    """A column a person should look at: its row, the name's suggestion, and the flag."""

    row: dict[str, Any]
    suggestion: SensitivityType | None
    flag: ColumnFlag | None

    @property
    def label(self) -> str:
        return f"{self.row['table_name']}.{self.row['column_name']}"


def sensitive_candidates(draft: Draft) -> list[Candidate]:
    """Columns whose name suggests a sensitive type, or that carry a recorded decision."""
    candidates = []
    for row in draft["source_columns"]:
        suggestion = suggested_type(row)
        if suggestion is not None or row.get("sensitivity") or row.get("masking_strategy"):
            candidates.append(Candidate(row, suggestion, flag_column(row)))
    return candidates


def record_decision(
    row: dict[str, Any], decision: str, decided_by: str = "", reason: str = ""
) -> None:
    """Write one decision onto a column row.

    ``decision`` is a masking strategy, ``NOT_SENSITIVE``, or empty to clear
    whatever was recorded.
    """
    for key in ("masking_strategy", "decision_by", "decision_reason"):
        row.pop(key, None)
    if row.get("sensitivity") == "NOT_SENSITIVE":  # an owner's RESTRICTED mark stays
        del row["sensitivity"]
    if decision == "NOT_SENSITIVE":
        row["sensitivity"] = decision
    elif decision:
        row["masking_strategy"] = decision
    if decision and decided_by.strip():
        row["decision_by"] = decided_by.strip()
    if decision and reason.strip():
        row["decision_reason"] = reason.strip()


def recorded_decision(row: dict[str, Any]) -> str:
    """The decision ``record_decision`` wrote, or empty."""
    if row.get("sensitivity") == "NOT_SENSITIVE":
        return "NOT_SENSITIVE"
    return str(row.get("masking_strategy") or "")


# --- quarantined columns -------------------------------------------------------------------


class DecisionRejected(ValueError):
    """The decision does not take the column out of quarantine. The message says why."""


def quarantined_row(draft: Draft, item: QuarantineItem) -> dict[str, Any] | None:
    """The column row of ``draft`` that a quarantine record is about, or None."""
    return next(
        (
            row
            for row in draft["source_columns"]
            if str(row.get("table_name") or "").lower() == item.table_name
            and str(row.get("column_name") or "").strip().lower() == item.column_name
        ),
        None,
    )


def apply_resolution(
    draft: Draft, item: QuarantineItem, decision: str, decided_by: str, reason: str
) -> dict[str, Any] | None:
    """Copy a decision just recorded on a stored use case into an open draft of it.

    Without this, saving the open draft would write back the column as it was and
    undo the decision. Returns the row that changed, or None when the draft is of
    another use case or no longer has the column. Nothing else in the draft changes.
    """
    if draft.get("use_case_id") != item.use_case_id:
        return None
    row = quarantined_row(draft, item)
    if row is not None:
        record_decision(row, decision, decided_by, reason)
    return row


def resolve_quarantined(
    repository: Repository | None,
    use_case_id: str,
    item_id: str,
    decision: str,
    decided_by: str,
    reason: str,
    today: date,
    appetite: str | None = None,
) -> QuarantineItem:
    """Record a decision on a quarantined column of a stored use case.

    The decision is written to the intake, so the next run applies it, and the
    quarantine record closes. Every such decision needs a name and a reason.
    Raises ``DecisionRejected``, ``QuarantineItemNotFound`` or ``UseCaseNotFound``.
    """
    repository = _require(repository)
    item = quarantine_service.find(repository, use_case_id, item_id)
    if not (decision and decided_by.strip() and reason.strip()):
        raise DecisionRejected("A decision on a quarantined column needs a name and a reason.")
    draft = load_draft(repository, use_case_id)
    row = quarantined_row(draft, item)
    if row is not None:
        record_decision(row, decision, decided_by, reason)
    intake = _validated(draft)
    if row is not None:
        # Checked under the profile the use case runs under, the same one sync and
        # the next run apply, so a decision the profile refuses is refused here too.
        flag = flag_column(row, profile_for(intake, appetite))
        if is_quarantined(flag):
            raise DecisionRejected(flag.problem or "That decision leaves the column undecided.")
    repository.save_use_case(intake)
    quarantine_service.sync(repository, intake, today, appetite)
    return quarantine_service.find(repository, use_case_id, item_id)
