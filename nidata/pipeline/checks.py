"""Soft checks on agent output.

The contract decides whether an output is well formed, and a contract failure
stops the run. These checks cover what a contract cannot say: an output that is
well formed but too thin to be useful. A failed check is a warning and a
feedback record. It never stops the run.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

# agent -> (field, predicate, what was expected)
_CHECKS: dict[str, list[tuple[str, Callable[[Any], bool], str]]] = {
    "data_architect": [
        ("pattern", bool, "non-empty pattern"),
        ("security", bool, "at least one security item"),
    ],
    "senior_data_engineering": [
        ("pipelines", bool, "at least one pipeline"),
    ],
    "quality_engineering": [
        ("total_tests", lambda value: value >= 0, "non-negative test count"),
    ],
    "bsa": [
        ("epics", bool, "at least one epic"),
    ],
}


def soft_check(agent_name: str, output: dict[str, Any]) -> list[dict[str, str]]:
    """Issues found in one validated agent output. Empty when it is fine."""
    return [
        {"rule": f"{agent_name}.{field}", "expected": expected, "actual": str(output[field])[:100]}
        for field, passes, expected in _CHECKS.get(agent_name, [])
        if not passes(output[field])
    ]
