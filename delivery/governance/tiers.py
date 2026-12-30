"""Tiers and the Sandbox expiry date.

Promotion, renewal and the effect of a lapse on a Managed use case are built in
slice U11. This module holds what the policy check and the intake need now.
"""

from __future__ import annotations

from datetime import date, timedelta

from delivery.contracts.governance import Tier
from delivery.governance.evaluate import load_policy


def sandbox_expiry(submitted_on: date) -> date:
    """The day a Sandbox use case expires unless its owner renews it."""
    return submitted_on + timedelta(days=load_policy()["sandbox_expiry_days"])


__all__ = ["Tier", "sandbox_expiry"]
