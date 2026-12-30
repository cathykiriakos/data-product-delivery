"""How much a gap matters. Shared by the gap report and the risk profile."""

from __future__ import annotations

from enum import StrEnum


class Severity(StrEnum):
    ADVISORY = "advisory"
    BLOCKS_PROMOTION = "blocks_promotion"
