"""The persistence port: what the application may ask of storage.

UI code, services and the pipeline depend on ``Repository`` and nothing below
it. No caller writes SQL. Two adapters implement it: PostgreSQL
(``delivery.persistence.postgres``) and, from slice U9, Unity Catalog. An
in-memory adapter (``delivery.persistence.memory``) serves the tests.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Protocol, runtime_checkable

from delivery.contracts import QuarantineItem, UseCaseIntake


class UseCaseNotFound(LookupError):
    """No use case has this identifier. Never returned as an empty object."""

    def __init__(self, use_case_id: str):
        self.use_case_id = use_case_id
        super().__init__(f"use case {use_case_id!r} was not found")


class SchemaVersionMismatch(RuntimeError):
    """The database was set up with a different manifest version."""


@dataclass(frozen=True)
class UseCaseSummary:
    use_case_id: str
    use_case_name: str
    tier: str
    owner_name: str | None
    classification: str | None
    submitted_on: date | None
    expires_on: date | None
    updated_at: str


@dataclass(frozen=True)
class ReferenceValue:
    code: str
    label: str
    sort_order: int = 0


@dataclass(frozen=True)
class RunSnapshot:
    """What is kept about one pipeline run."""

    run_id: str
    use_case_id: str
    platform: str
    status: str
    started_at: str
    completed_at: str
    errors: tuple[str, ...] = ()
    run_record: dict[str, Any] | None = None
    # name, path, size in bytes
    artifacts: tuple[tuple[str, str, int], ...] = ()
    sensitive_columns: tuple[dict[str, Any], ...] = ()
    # node id ("layer.table")
    lineage_nodes: tuple[str, ...] = ()
    lineage_edges: tuple[tuple[str, str], ...] = field(default=())


@runtime_checkable
class Repository(Protocol):
    """Storage for use cases, runs, feedback, quarantine records and reference lists."""

    # --- schema ------------------------------------------------------------
    def apply_schema(self, recreate: bool = False) -> None:
        """Create the storage if it is missing. ``recreate`` drops it first."""

    # --- use cases ---------------------------------------------------------
    def save_use_case(self, intake: UseCaseIntake) -> None:
        """Create the use case, or replace it if the identifier exists."""

    def load_use_case(self, use_case_id: str) -> UseCaseIntake:
        """The stored intake. Raises ``UseCaseNotFound``."""

    def list_use_cases(self) -> list[UseCaseSummary]:
        """Every use case, most recently updated first."""

    def delete_use_case(self, use_case_id: str) -> None:
        """Remove a use case and everything recorded about it."""

    # --- runs ----------------------------------------------------------------
    def save_run(self, run: RunSnapshot) -> None:
        """Record a run, replacing any earlier record with the same identifier."""

    def list_runs(self, use_case_id: str) -> list[RunSnapshot]:
        """Runs of a use case, most recent first."""

    # --- feedback ------------------------------------------------------------
    def save_feedback(self, record: dict[str, Any]) -> None:
        """Record a miss or a piece of feedback, replacing one with the same ``miss_id``."""

    def load_feedback(self, use_case_id: str) -> list[dict[str, Any]]:
        """Feedback for a use case, oldest first."""

    # --- quarantine ------------------------------------------------------------
    def save_quarantine(self, items: list[QuarantineItem]) -> None:
        """Record each item, replacing one with the same ``item_id``."""

    def list_quarantine(self, use_case_id: str | None = None) -> list[QuarantineItem]:
        """Quarantine records, of one use case or of all, earliest decision date first."""

    # --- reference lists -------------------------------------------------------
    def replace_reference_list(self, list_name: str, values: list[ReferenceValue]) -> None:
        """Set the whole content of a pick list."""

    def list_reference(self, list_name: str) -> list[ReferenceValue]:
        """The active values of a pick list, in order. Empty if the list is unknown."""
