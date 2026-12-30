"""The run record: what is needed to reproduce a pipeline run.

It is the only artifact allowed to differ between two runs on the same intake.
Slice U4 writes it. Slice U10 fills the model fields.
"""

from __future__ import annotations

from pydantic import Field

from delivery.contracts.base import Contract
from delivery.contracts.risk_profile import RiskProfile


class RunRecord(Contract):
    contract_version = "1.1.0"

    run_id: str
    use_case_id: str
    started_at: str
    completed_at: str
    platform: str

    code_commit: str = Field(description="Git commit of the code that ran, or the word unknown.")
    contract_versions: dict[str, str] = Field(
        description="Contract name to the version it was validated against."
    )
    input_hash: str = Field(description="SHA-256 of the canonical intake JSON.")
    prompt_hash: str | None = Field(
        default=None, description="SHA-256 over the prompts used. None when no model ran."
    )

    risk_profile: RiskProfile | None = Field(
        default=None, description="The profile the run was held to. None for a run before D3."
    )

    model_id: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
