"""Logical column types.

Agents describe columns in a small set of logical types. The artifact layer
maps each one to the right physical type for PostgreSQL or Databricks. An agent
never writes a dialect-specific type.
"""

from __future__ import annotations

import re
from typing import Any

STRING = "STRING"
INT = "INT"
BIGINT = "BIGINT"
DECIMAL = "DECIMAL(18,2)"
DOUBLE = "DOUBLE"
DATE = "DATE"
TIMESTAMP = "TIMESTAMP"
BOOLEAN = "BOOLEAN"

LOGICAL_TYPES = frozenset({STRING, INT, BIGINT, DOUBLE, DATE, TIMESTAMP, BOOLEAN})
NUMERIC_TYPES = frozenset({INT, BIGINT, DOUBLE})

_DECIMAL = re.compile(r"^DECIMAL\((\d{1,2}),(\d{1,2})\)$")

# source type keyword -> logical type. Checked in order, first match wins.
_KEYWORDS: tuple[tuple[str, str], ...] = (
    ("char", STRING),
    ("text", STRING),
    ("string", STRING),
    ("interval", STRING),
    ("point", STRING),
    ("bigint", BIGINT),
    ("int8", BIGINT),
    ("long", BIGINT),
    ("smallint", INT),
    ("tinyint", INT),
    ("int", INT),
    ("serial", INT),
    ("double", DOUBLE),
    ("float", DOUBLE),
    ("real", DOUBLE),
    ("timestamp", TIMESTAMP),
    ("datetime", TIMESTAMP),
    ("date", DATE),
    ("bool", BOOLEAN),
    ("bit", BOOLEAN),
)


def is_logical_type(value: str) -> bool:
    return value in LOGICAL_TYPES or bool(_DECIMAL.match(value))


def is_numeric(logical: str) -> bool:
    return logical in NUMERIC_TYPES or bool(_DECIMAL.match(logical))


def _digits(value: Any) -> int | None:
    text = str(value).strip() if value is not None else ""
    return int(text) if text.isdigit() else None


def logical_type(source_type: Any, precision: Any = None, scale: Any = None) -> str:
    """The logical type for a source column's declared type.

    Anything unrecognized becomes STRING, which is the safe landing type for
    messy extracts.
    """
    text = str(source_type or "").strip().lower()
    if any(word in text for word in ("decimal", "numeric", "number", "money")):
        declared = re.search(r"\((\d+)\s*,\s*(\d+)\)", text)
        if declared:
            return f"DECIMAL({declared.group(1)},{declared.group(2)})"
        p, s = _digits(precision), _digits(scale)
        if p and s is not None and 0 < p <= 38 and s <= p:
            return f"DECIMAL({p},{s})"
        return DECIMAL
    for keyword, logical in _KEYWORDS:
        if keyword in text:
            return logical
    return STRING
