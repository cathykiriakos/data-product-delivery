"""The context handed from one delivery agent to the next."""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field

from delivery.contracts.agents import (
    AssessmentDiscoveryOutput,
    BsaOutput,
    DataArchitectOutput,
    DataModelingOutput,
    QualityEngineeringOutput,
    ReviewSummaryOutput,
    SeniorDataEngineeringOutput,
)
from delivery.contracts.base import Contract, Part
from delivery.contracts.intake import UseCaseIntake


class DeliveryState(StrEnum):
    INITIALIZED = "INITIALIZED"
    ASSESSMENT_COMPLETE = "ASSESSMENT_COMPLETE"
    ARCHITECTURE_COMPLETE = "ARCHITECTURE_COMPLETE"
    MODELING_COMPLETE = "MODELING_COMPLETE"
    ENGINEERING_COMPLETE = "ENGINEERING_COMPLETE"
    QUALITY_COMPLETE = "QUALITY_COMPLETE"
    BSA_COMPLETE = "BSA_COMPLETE"
    REVIEW_COMPLETE = "REVIEW_COMPLETE"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class AgentOutputs(Part):
    """Outputs so far. An agent that has not run yet is ``None``."""

    assessment_discovery: AssessmentDiscoveryOutput | None = None
    data_architect: DataArchitectOutput | None = None
    data_modeling: DataModelingOutput | None = None
    senior_data_engineering: SeniorDataEngineeringOutput | None = None
    quality_engineering: QualityEngineeringOutput | None = None
    bsa: BsaOutput | None = None
    review_summary: ReviewSummaryOutput | None = None


class DeliveryContext(Contract):
    contract_version = "1.0.0"

    workflow_id: str
    use_case_id: str
    state: DeliveryState = DeliveryState.INITIALIZED
    use_case: UseCaseIntake
    agent_outputs: AgentOutputs = Field(default_factory=AgentOutputs)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    started_at: str = ""
    completed_at: str = ""
