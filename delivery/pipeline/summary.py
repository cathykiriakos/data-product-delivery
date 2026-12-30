"""Shorten large agent outputs for logs and result summaries."""

from __future__ import annotations

from typing import Any


def safe_summary(output: Any, max_keys: int = 20) -> dict[str, Any]:
    """A truncated copy of one agent output. The full output stays on the state."""
    if not isinstance(output, dict):
        return {"raw": str(output)[:500]}
    summary: dict[str, Any] = {}
    for position, (key, value) in enumerate(output.items()):
        if position >= max_keys:
            summary["_truncated"] = True
            break
        if isinstance(value, str | int | float | bool | type(None)):
            summary[key] = value
        elif isinstance(value, list):
            extra = len(value) - 10
            summary[key] = value[:10] if extra <= 0 else value[:10] + [f"... +{extra} more"]
        elif isinstance(value, dict):
            summary[key] = {k: str(v)[:200] for k, v in list(value.items())[:5]}
        else:
            summary[key] = str(value)[:200]
    return summary
