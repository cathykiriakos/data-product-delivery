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

from nidata.contracts import GapReport, UseCaseIntake
from nidata.governance import ColumnFlag, SensitivityType, classify_column, flag_column
from nidata.governance.evaluate import evaluate
from nidata.governance.tiers import sandbox_expiry
from nidata.persistence.port import Repository, UseCaseSummary

Draft = dict[str, Any]

COLLECTIONS = (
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
    "sponsoring_faculty": "Sponsoring faculty",
    "access_end_date": "Fellow end date",
    "irb_expiry": "IRB expiration date",
    "human_subjects_determined_on": "Date of the human subjects answer",
    "project_end_date": "Project end date",
    "storage_estimate_gb": "Storage estimate",
    "agreements": "Data use agreement",
    "expiry": "end date",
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


def new_draft(now: datetime) -> Draft:
    """An empty draft with a new identifier."""
    draft: Draft = {name: [] for name in COLLECTIONS}
    draft.update(
        use_case_id=f"UC-{now:%Y%m%d-%H%M%S}",
        use_case_name="",
        description="",
        governance={"ethics": {}, "agreements": []},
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


def review(draft: Draft, today: date) -> Review:
    """What submitting this draft today would find. Saves nothing."""
    try:
        intake = _validated(draft)
    except IntakeRejected as rejected:
        return Review(None, rejected.problems, None)
    return Review(intake, [], evaluate(intake, today))


def _require(repository: Repository | None) -> Repository:
    if repository is None:
        raise NoStorage()
    return repository


def save_draft(repository: Repository | None, draft: Draft) -> UseCaseIntake:
    """Store the draft as it is. Raises ``IntakeRejected`` or ``NoStorage``."""
    intake = _validated(draft)
    _require(repository).save_use_case(intake)
    return intake


def load_draft(repository: Repository | None, use_case_id: str) -> Draft:
    """A stored intake as a draft. Raises ``UseCaseNotFound`` or ``NoStorage``."""
    stored = _require(repository).load_use_case(use_case_id).model_dump(mode="json")
    draft = new_draft(datetime.min)
    draft.update(stored)
    return draft


def list_saved(repository: Repository | None) -> list[UseCaseSummary]:
    """Every stored use case, drafts included, most recent first."""
    return repository.list_use_cases() if repository is not None else []


def submit(repository: Repository | None, draft: Draft, today: date) -> Submission:
    """Save the draft as a submitted use case. A new one starts in Sandbox today.

    Nothing in the gap report stops a submission. Only a draft the contract
    rejects, or a missing database, does. Submitting again keeps the first
    submission date, so an edit does not extend the Sandbox period.
    """
    repository = _require(repository)
    governance = {**(draft.get("governance") or {})}
    governance["submitted_on"] = governance.get("submitted_on") or today.isoformat()
    intake = _validated({**draft, "governance": governance})
    repository.save_use_case(intake)
    return Submission(
        intake, evaluate(intake, today), sandbox_expiry(intake.governance.submitted_on)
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
    for collection in ("source_tables", "source_columns"):
        draft[collection] = [row for row in draft[collection] if row["table_name"] != table_name]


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
        suggestion = classify_column(str(row.get("column_name") or ""))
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
