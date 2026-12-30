"""The risk profile: the settings a run and a review were held to, and where they came from.

A profile is built in three layers (ADR 0017): the pack's defaults, the
organization's appetite, and the outcome of the project decision tree. The
result is recorded on the gap report and the run record, so two runs with the
same answers are held to the same settings and anyone reading a report can
see which ones applied.

An ``Overlay`` is what one layer may change. A ``RiskProfile`` is the resolved
whole: every setting has a value.
"""

from __future__ import annotations

from pydantic import Field, model_validator

from delivery.contracts.base import Contract, Part
from delivery.contracts.severity import Severity

# A mask default names a MaskStrategy. The strategies live in the governance
# package, which this module cannot import, so the value is validated by pattern
# here and against the real list where the profile is resolved.
_STRATEGY = r"^[A-Z][A-Z0-9_]*$"


class QuarantineClock(Part):
    """The two periods of the quarantine clock. Either may be left unset in an overlay."""

    acknowledge_within_days: int | None = Field(default=None, ge=1)
    resolve_within_days: int | None = Field(default=None, ge=1)


class Overlay(Part):
    """What one layer of a profile may change. Every field is optional.

    ``check_severity`` keys are check ids, or ``"*"`` for every check.
    ``mask_default`` keys are sensitivity type codes, or ``RESTRICTED`` or
    ``CONFIDENTIAL`` for every type at that sensitivity.
    """

    check_severity: dict[str, Severity] = Field(default_factory=dict)
    mask_default: dict[str, str] = Field(default_factory=dict)
    quarantine: QuarantineClock = Field(default_factory=QuarantineClock)
    sandbox_expiry_days: int | None = Field(default=None, ge=1)
    keep_in_clear_allowed: dict[str, bool] = Field(default_factory=dict)
    required_facts: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _strategies_are_codes(self) -> Overlay:
        import re

        for code, strategy in self.mask_default.items():
            if not re.fullmatch(_STRATEGY, strategy):
                raise ValueError(f"mask_default {code}: {strategy!r} is not a masking strategy")
        return self

    def is_empty(self) -> bool:
        return self == Overlay()


class TreeAnswer(Part):
    node: str
    answer: str


class ResolvedQuarantineClock(Part):
    acknowledge_within_days: int = Field(ge=1)
    resolve_within_days: int = Field(ge=1)


class RiskProfile(Contract):
    """The settings in force, and the path that produced them.

    ``complete`` is false when a tree was asked and the answers did not reach
    an outcome. The settings are then the pack defaults and the appetite only.
    """

    contract_version = "1.0.0"

    pack: str
    pack_version: int
    policy_version: int
    appetite: str

    tree_id: str | None = None
    tree_version: int | None = None
    answers: list[TreeAnswer] = Field(default_factory=list)
    outcome: str | None = None
    outcome_label: str = ""
    complete: bool = True

    check_severity: dict[str, Severity]
    mask_default: dict[str, str]
    quarantine: ResolvedQuarantineClock
    sandbox_expiry_days: int = Field(ge=1)
    keep_in_clear_allowed: dict[str, bool]
    required_facts: list[str] = Field(default_factory=list)

    @property
    def label(self) -> str:
        """One line for a screen: the appetite, and the outcome when there is one."""
        if self.outcome_label:
            return f"{self.appetite}, {self.outcome_label}"
        return self.appetite
