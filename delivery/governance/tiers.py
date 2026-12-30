"""Tiers and the Sandbox expiry date.

Promotion, renewal and the effect of a lapse on a Managed use case are built in
slice U11. This module holds what the policy check and the intake need now.
"""

from __future__ import annotations

from datetime import date, timedelta

from delivery.contracts.governance import Tier
from delivery.contracts.risk_profile import RiskProfile
from delivery.governance.classification import active_profile
from delivery.governance.profile import shipped_profile


def sandbox_expiry(submitted_on: date, profile: RiskProfile | None = None) -> date:
    """The day a Sandbox use case expires unless its owner renews it.

    The period comes from the profile: the one given, else the one active in
    this context, else the shipped policy under the configured appetite.
    """
    profile = profile or active_profile() or shipped_profile()
    return submitted_on + timedelta(days=profile.sandbox_expiry_days)


__all__ = ["Tier", "sandbox_expiry"]
