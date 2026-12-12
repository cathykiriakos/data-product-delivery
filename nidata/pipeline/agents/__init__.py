"""The seven delivery agents, in chain order."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from nidata.contracts import DeliveryState
from nidata.pipeline.agents.architect import DataArchitectAgent
from nidata.pipeline.agents.assessment import AssessmentDiscoveryAgent
from nidata.pipeline.agents.bsa import BSAAgent
from nidata.pipeline.agents.engineering import SeniorDataEngineeringAgent
from nidata.pipeline.agents.modeling import DataModelingAgent
from nidata.pipeline.agents.quality import QualityEngineeringAgent
from nidata.pipeline.agents.review import ReviewSummaryAgent
from nidata.pipeline.state import PipelineState


class Agent(Protocol):
    def execute(self, context: PipelineState, config: dict[str, Any]) -> dict[str, Any]: ...


@dataclass(frozen=True)
class AgentSpec:
    name: str
    display: str
    state_on_complete: DeliveryState
    prompt_file: str
    factory: type[Agent]


DELIVERY_AGENTS: tuple[AgentSpec, ...] = (
    AgentSpec(
        "assessment_discovery",
        "Assessment & Discovery Agent",
        DeliveryState.ASSESSMENT_COMPLETE,
        "assessment_discovery.txt",
        AssessmentDiscoveryAgent,
    ),
    AgentSpec(
        "data_architect",
        "Data Architect Agent",
        DeliveryState.ARCHITECTURE_COMPLETE,
        "data_architect.txt",
        DataArchitectAgent,
    ),
    AgentSpec(
        "data_modeling",
        "Data Modeling Agent",
        DeliveryState.MODELING_COMPLETE,
        "data_modeling.txt",
        DataModelingAgent,
    ),
    AgentSpec(
        "senior_data_engineering",
        "Senior Data Engineering Agent",
        DeliveryState.ENGINEERING_COMPLETE,
        "senior_data_engineering.txt",
        SeniorDataEngineeringAgent,
    ),
    AgentSpec(
        "quality_engineering",
        "Quality Engineering Agent",
        DeliveryState.QUALITY_COMPLETE,
        "quality_engineering.txt",
        QualityEngineeringAgent,
    ),
    AgentSpec(
        "bsa",
        "BSA Agent",
        DeliveryState.BSA_COMPLETE,
        "bsa_agent.txt",
        BSAAgent,
    ),
    AgentSpec(
        "review_summary",
        "Review & Summary Agent",
        DeliveryState.REVIEW_COMPLETE,
        "review_summary.txt",
        ReviewSummaryAgent,
    ),
)

__all__ = ["DELIVERY_AGENTS", "Agent", "AgentSpec"]
