"""Typed contracts for intake, agent handoffs and the run record."""

from nidata.contracts.agents import AGENT_CONTRACTS
from nidata.contracts.base import Contract
from nidata.contracts.context import DeliveryContext, DeliveryState
from nidata.contracts.governance import GapReport, Governance
from nidata.contracts.intake import SourceFile, UseCaseIntake
from nidata.contracts.quarantine import OutstandingIssue, QuarantineItem, QuarantinePolicy
from nidata.contracts.run_record import RunRecord

# Published contract name to its model. The name is the schema file's stem.
PUBLISHED: dict[str, type[Contract]] = {
    "use_case_intake": UseCaseIntake,
    **{f"agent_{name}": model for name, model in AGENT_CONTRACTS.items()},
    "delivery_context": DeliveryContext,
    "governance_gap_report": GapReport,
    "outstanding_issue": OutstandingIssue,
    "quarantine_item": QuarantineItem,
    "quarantine_policy": QuarantinePolicy,
    "run_record": RunRecord,
}

__all__ = [
    "AGENT_CONTRACTS",
    "PUBLISHED",
    "Contract",
    "DeliveryContext",
    "DeliveryState",
    "GapReport",
    "Governance",
    "OutstandingIssue",
    "QuarantineItem",
    "QuarantinePolicy",
    "RunRecord",
    "SourceFile",
    "UseCaseIntake",
]
