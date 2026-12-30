"""The quarantine record for a restricted column that has no recorded decision.

Such a column is left out of every generated artifact, and the run goes on
without it. The record is what makes sure somebody deals with it: it names the
column, sets two dates, lists who was told, and closes when a decision is
recorded on the intake.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum

from pydantic import Field, model_validator

from delivery.contracts.base import Contract, Part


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
    NUDGE = "NUDGE"


class Notice(Part):
    """One message the platform addressed to people about a quarantined column."""

    kind: NoticeKind
    sent_on: date
    recipients: list[str]
    message: str
    step: str = Field(default="", description="The escalation step that produced the notice.")
    sent_by: str = Field(default="", description="The person who asked for a nudge.")


class QuarantineItem(Contract):
    contract_version = "1.1.0"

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


# --- the escalation contract -------------------------------------------------------------
#
# ``policy.yaml`` holds one of these under ``quarantine``. It says how long each
# period is, who each role is, and which roles are told at each step. The rules
# in ``delivery.governance.quarantine`` read nothing else.


class Trigger(StrEnum):
    """What a step counts its days from."""

    OPENED = "OPENED"
    ACKNOWLEDGEMENT_OVERDUE = "ACKNOWLEDGEMENT_OVERDUE"
    RESOLUTION_OVERDUE = "RESOLUTION_OVERDUE"


class IntakeRole(StrEnum):
    """A person the project's own intake names."""

    OWNER = "owner"
    BACKUP_OWNER = "backup_owner"
    REQUESTOR = "requestor"


class Contact(Part):
    name: str = Field(min_length=1)
    email: str = ""


class Role(Part):
    """Who a role is: a person named on each intake, or the same contacts for every project."""

    label: str = Field(min_length=1)
    from_intake: IntakeRole | None = None
    contacts: list[Contact] = Field(default_factory=list)

    @model_validator(mode="after")
    def _has_one_source(self) -> Role:
        if (self.from_intake is None) == (not self.contacts):
            raise ValueError("a role needs either from_intake or contacts, and not both")
        return self


class EscalationStep(Part):
    """One branch of the tree: when it applies and which roles are told."""

    name: str = Field(min_length=1)
    trigger: Trigger
    days_past: int = Field(
        default=0,
        ge=0,
        description="Days after the record opened, or after the missed date, before this applies.",
    )
    notify: list[str] = Field(min_length=1)


class QuarantinePolicy(Contract):
    contract_version = "1.0.0"

    acknowledge_within_days: int = Field(default=3, ge=1)
    resolve_within_days: int = Field(default=14, ge=1)
    nudge_wait_days: int = Field(
        default=1, ge=0, description="The least number of days between two nudges on one record."
    )
    roles: dict[str, Role] = Field(min_length=1)
    escalation: list[EscalationStep] = Field(min_length=1)

    @model_validator(mode="after")
    def _is_consistent(self) -> QuarantinePolicy:
        if self.acknowledge_within_days >= self.resolve_within_days:
            raise ValueError("acknowledge_within_days must be shorter than resolve_within_days")
        names = [step.name for step in self.escalation]
        if len(names) != len(set(names)):
            raise ValueError("escalation step names must be unique")
        named = {role for step in self.escalation for role in step.notify}
        unknown = sorted(named - set(self.roles))
        if unknown:
            raise ValueError(f"escalation names roles that are not defined: {', '.join(unknown)}")
        if not any(s.trigger is Trigger.OPENED and s.days_past == 0 for s in self.escalation):
            raise ValueError("one escalation step must apply on the day a record opens")
        return self


class OutstandingIssue(Contract):
    """One row of the aging view: an open record, how old it is and who it waits on."""

    contract_version = "1.0.0"

    item_id: str
    use_case_id: str
    use_case_name: str = ""
    table_name: str
    column_name: str
    sensitivity_type: str
    status: QuarantineStatus
    observed_on: date
    days_open: int
    acknowledge_by: date
    resolve_by: date
    waiting_for: str = Field(description="ACKNOWLEDGEMENT or DECISION.")
    waiting_on: str
    days_overdue: int = Field(description="Days past the date for what it waits for, or 0.")
    escalation_step: str
    escalated_to: list[str]
    last_notice_on: date | None = None
    nudges: int = 0
    last_nudged_on: date | None = None
    next_nudge_on: date = Field(description="The first day another nudge is accepted.")
