"""The quarantine record for a restricted column that has no recorded decision.

Such a column is left out of every generated artifact, and the run goes on
without it. The record is what makes sure somebody deals with it: it names the
column, sets two dates, lists who was told, and closes when a decision is
recorded on the intake.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum

from pydantic import Field

from nidata.contracts.base import Contract, Part


class QuarantineStatus(StrEnum):
    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"


class Resolution(StrEnum):
    MASKED = "MASKED"
    KEPT_IN_CLEAR = "KEPT_IN_CLEAR"
    LEFT_OUT = "LEFT_OUT"
    NOT_SENSITIVE = "NOT_SENSITIVE"
    REMOVED_FROM_SOURCE = "REMOVED_FROM_SOURCE"


class NoticeKind(StrEnum):
    OPENED = "OPENED"
    ACKNOWLEDGEMENT_OVERDUE = "ACKNOWLEDGEMENT_OVERDUE"
    RESOLUTION_OVERDUE = "RESOLUTION_OVERDUE"
    RESOLVED = "RESOLVED"


class Notice(Part):
    """One message the platform addressed to people about a quarantined column."""

    kind: NoticeKind
    sent_on: date
    recipients: list[str]
    message: str


class QuarantineItem(Contract):
    contract_version = "1.0.0"

    item_id: str = Field(min_length=1)
    use_case_id: str = Field(min_length=1)
    table_name: str
    column_name: str
    sensitivity_type: str
    reason: str

    status: QuarantineStatus = QuarantineStatus.OPEN
    opened_on: date
    acknowledge_by: date
    resolve_by: date

    acknowledged_by: str = ""
    acknowledged_on: date | None = None

    resolution: Resolution | None = None
    resolved_by: str = ""
    resolved_on: date | None = None
    resolution_note: str = ""
    applied_in_run: str = Field(
        default="",
        description="The first completed run that used the intake after the decision.",
    )

    notices: list[Notice] = Field(default_factory=list)

    @property
    def is_open(self) -> bool:
        return self.status is not QuarantineStatus.RESOLVED

    @property
    def label(self) -> str:
        return f"{self.table_name}.{self.column_name}"
