"""The deployment platform, read in one place.

There are two platforms. Older code and configuration used four names for
them, so every legacy name is accepted here and mapped to one of the two.
Nothing else in the package should compare platform strings.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from typing import Any


class Platform(StrEnum):
    POSTGRES = "postgres"
    DATABRICKS = "databricks"


_ALIASES = {
    "postgres": Platform.POSTGRES,
    "postgresql": Platform.POSTGRES,
    "standalone": Platform.POSTGRES,
    "generic": Platform.POSTGRES,
    "docker": Platform.POSTGRES,
    "databricks": Platform.DATABRICKS,
    "unity_catalog": Platform.DATABRICKS,
}

ACCEPTED_NAMES = tuple(sorted(_ALIASES))


def parse_platform(value: Any) -> Platform:
    """The platform a name refers to. Raises ValueError for an unknown name."""
    key = str(value or "").strip().lower()
    if key not in _ALIASES:
        raise ValueError(f"unknown platform {value!r}; expected one of {', '.join(ACCEPTED_NAMES)}")
    return _ALIASES[key]


def resolve_platform(
    config: Mapping[str, Any] | None = None, env: Mapping[str, str] | None = None
) -> Platform:
    """The active platform: environment first, then config, then PostgreSQL.

    ``DEPLOYMENT_MODE`` wins over ``PLATFORM_TYPE``, which wins over
    ``config['platform']['type']``.
    """
    env = env or {}
    for name in ("DEPLOYMENT_MODE", "PLATFORM_TYPE"):
        if env.get(name, "").strip():
            return parse_platform(env[name])
    configured = ((config or {}).get("platform") or {}).get("type")
    return parse_platform(configured) if configured else Platform.POSTGRES
