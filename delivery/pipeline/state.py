"""The working state the agents read and the runner writes.

Agents were written against plain dictionaries and still read them that way.
The runner validates every agent output against its contract before it is
stored here, so everything in ``agent_outputs`` has passed validation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from delivery.contracts import DeliveryState


@dataclass
class PipelineState:
    workflow_id: str
    use_case_id: str
    state: DeliveryState
    use_case_data: dict[str, Any]
    bi_metadata: dict[str, Any] = field(default_factory=dict)
    agent_outputs: dict[str, dict[str, Any]] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    started_at: str = ""
    completed_at: str = ""
