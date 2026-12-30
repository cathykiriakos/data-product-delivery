"""Read the loosely typed intake rows the agents share.

Intake rows come from the wizard, from seed files and from uploaded extracts,
so the same fact can arrive under different keys or as a string. These helpers
are the one place that tolerance lives.
"""

from __future__ import annotations

from typing import Any

from delivery.governance import is_removed
from delivery.logical_types import logical_type

Row = dict[str, Any]

_FALSE = {"false", "f", "0", "no", "n"}


def as_bool(value: Any, default: bool = True) -> bool:
    """Read a boolean that may be a bool, a string from a CSV, or missing."""
    if isinstance(value, bool):
        return value
    if value is None or str(value).strip() == "":
        return default
    return str(value).strip().lower() not in _FALSE


def table_name(table: Row) -> str:
    return str(table.get("table_name") or "unknown").lower()


def columns_of(use_case: Row, table: Row) -> list[Row]:
    """The columns that belong to one source or target table.

    A column points at its table by identifier when the intake has identifiers
    (``target_table_id`` for a target table, ``source_table_id`` for a source
    table), and by ``table_name`` when it does not.
    """
    for id_key, collection in (
        ("target_table_id", "target_columns"),
        ("source_table_id", "source_columns"),
    ):
        table_id = table.get(id_key)
        if table_id:
            return [c for c in use_case.get(collection, []) if c.get(id_key) == table_id]

    name = table.get("table_name")
    if not name:
        return []
    return [
        column
        for collection in ("source_columns", "target_columns")
        for column in use_case.get(collection, [])
        if column.get("table_name") == name
    ]


def design_columns_of(use_case: Row, table: Row) -> list[Row]:
    """The columns of a table that the generated design may contain.

    A restricted column with no recorded decision, and any column its owner
    chose to remove, is left out here, so no generated table or view has it.
    """
    return [column for column in columns_of(use_case, table) if not is_removed(column)]


def column_spec(column: Row) -> Row:
    """One source column as the name, logical type, nullability and comment."""
    return {
        "name": str(column.get("column_name") or "unknown").lower(),
        "type": logical_type(
            column.get("data_type"), column.get("precision_value"), column.get("scale_value")
        ),
        "nullable": as_bool(column.get("is_nullable"), default=True),
        "comment": str(column.get("column_description") or column.get("description") or ""),
    }


def column_specs(use_case: Row, table: Row) -> list[Row]:
    """Column specs for a source table, with repeated names dropped."""
    specs: list[Row] = []
    seen: set[str] = set()
    for column in design_columns_of(use_case, table):
        spec = column_spec(column)
        if spec["name"] not in seen:
            seen.add(spec["name"])
            specs.append(spec)
    return specs
