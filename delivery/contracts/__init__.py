"""Typed contracts for intake, agent handoffs and the run record."""

from delivery.contracts.agents import AGENT_CONTRACTS
from delivery.contracts.base import Contract
from delivery.contracts.context import DeliveryContext, DeliveryState
from delivery.contracts.governance import GapReport, Governance
from delivery.contracts.intake import SourceFile, UseCaseIntake
from delivery.contracts.quarantine import OutstandingIssue, QuarantineItem, QuarantinePolicy
from delivery.contracts.risk_profile import Overlay, RiskProfile
from delivery.contracts.run_record import RunRecord

# Published contract name to its model. The name is the schema file's stem.
PUBLISHED: dict[str, type[Contract]] = {
    "use_case_intake": UseCaseIntake,
    **{f"agent_{name}": model for name, model in AGENT_CONTRACTS.items()},
    "delivery_context": DeliveryContext,
    "governance_gap_report": GapReport,
    "outstanding_issue": OutstandingIssue,
    "quarantine_item": QuarantineItem,
    "quarantine_policy": QuarantinePolicy,
    "risk_profile": RiskProfile,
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
    "Overlay",
    "QuarantineItem",
    "QuarantinePolicy",
    "RiskProfile",
    "RunRecord",
    "SourceFile",
    "UseCaseIntake",
]
