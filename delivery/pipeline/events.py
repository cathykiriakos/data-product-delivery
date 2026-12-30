"""Progress events the runner yields.

The Streamlit viewer, the CLI and the demo runner all render the same stream,
so none of them needs its own copy of the loop.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from delivery.pipeline.runner import PipelineResult


@dataclass(frozen=True)
class PipelineStarted:
    workflow_id: str
    use_case_id: str
    total_agents: int


@dataclass(frozen=True)
class AgentStarted:
    name: str
    display: str
    index: int  # 1-based position in the chain


@dataclass(frozen=True)
class AgentFinished:
    name: str
    display: str
    index: int
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class AgentFailed:
    name: str
    display: str
    index: int
    error: str


@dataclass(frozen=True)
class ArtifactsWritten:
    manifest: dict[str, Any]


@dataclass(frozen=True)
class PipelineFinished:
    result: PipelineResult


Event = (
    PipelineStarted
    | AgentStarted
    | AgentFinished
    | AgentFailed
    | ArtifactsWritten
    | PipelineFinished
)
