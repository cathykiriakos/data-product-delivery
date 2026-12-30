"""Render DDL for one target from validated agent output.

Every statement is built from structured data: tables and logical column types
from the architect and modeling agents, masking and views from the engineering
agent. Nothing here depends on the clock, so the script is identical run to
run.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from delivery.artifacts.dialect import Target
from delivery.governance import MASKING, MaskStrategy

LAYERS = ("bronze", "silver", "gold", "semantic")

# name, logical type, nullable, comment
_BRONZE_META = (
    ("_record_id", "STRING", False, "Unique record ID"),
    ("_source_file", "STRING", True, "Source file path"),
    ("_source_system", "STRING", True, "Source system ID"),
    ("_ingestion_ts", "TIMESTAMP", True, "Ingestion timestamp"),
    ("_batch_id", "STRING", True, "Batch ID"),
)
_SILVER_META = (
    ("_silver_id", "STRING", False, "Silver record ID"),
    ("_bronze_id", "STRING", True, "Source bronze ID"),
    ("_processed_ts", "TIMESTAMP", True, "Processing timestamp"),
    ("_is_valid", "BOOLEAN", True, "DQ validation flag"),
)


@dataclass(frozen=True)
class Statement:
    """One SQL statement, without its terminator, and what it creates."""

    kind: str  # schema | table | masked_view | semantic_view
    name: str
    sql: str


def _meta(rows: tuple) -> list[dict[str, Any]]:
    return [{"name": n, "type": t, "nullable": null, "comment": c} for n, t, null, c in rows]


def with_meta(meta: tuple, columns: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Metadata columns first, then source columns that do not repeat a name."""
    taken = {row[0] for row in meta}
    return _meta(meta) + [column for column in columns if column["name"] not in taken]


def silver_columns(table: dict[str, Any]) -> list[dict[str, Any]]:
    """Every column of a silver table, as rendered in its DDL."""
    return with_meta(_SILVER_META, table["columns"])


def _column_line(target: Target, column: dict[str, Any]) -> str:
    line = f"{target.quote(column['name'])} {target.physical_type(column['type'])}"
    if not column["nullable"]:
        line += " NOT NULL"
    if target.is_databricks and column.get("comment"):
        line += f" COMMENT {target.literal(column['comment'])}"
    return line


def _create_table(
    target: Target,
    schema: str,
    name: str,
    columns: list[dict[str, Any]],
    suffix: str = "",
) -> Statement:
    lines = ",\n".join(f"    {_column_line(target, column)}" for column in columns)
    sql = f"CREATE TABLE IF NOT EXISTS {target.table(schema, name)} (\n{lines}\n)"
    if target.is_databricks:
        sql += "\nUSING DELTA" + suffix
    return Statement("table", f"{schema}.{name}", sql)


def _masked_views(
    target: Target, architect: dict[str, Any], engineering: dict[str, Any]
) -> list[Statement]:
    """One masked view per silver table that has a column to mask.

    A removed column is not in the silver table at all, and a column kept on a
    recorded decision passes through as it is.
    """
    strategies: dict[str, dict[str, MaskStrategy]] = {}
    for flag in engineering["sensitive_columns"]:
        strategy = MaskStrategy(flag["strategy"])
        if strategy in MASKING:
            strategies.setdefault(flag["table_name"], {})[flag["column_name"]] = strategy

    views = []
    for table in architect["silver_tables"]:
        flagged = strategies.get(table["table_name"])
        if not flagged:
            continue
        select = []
        for column in silver_columns(table):
            quoted = target.quote(column["name"])
            if column["name"] in flagged:
                masked = target.mask(flagged[column["name"]], quoted, column["type"])
                select.append(f"    {masked} AS {quoted}")
            else:
                select.append(f"    {quoted}")
        name = f"{table['table_name']}_masked"
        source = target.table("silver", table["table_name"])
        sql = (
            f"CREATE OR REPLACE VIEW {target.table('silver', name)} AS\n"
            "SELECT\n" + ",\n".join(select) + f"\nFROM {source}"
        )
        views.append(Statement("masked_view", f"silver.{name}", sql))
    return views


def _semantic_views(target: Target, engineering: dict[str, Any]) -> list[Statement]:
    views = []
    for view in engineering["semantic_views"]:
        sql = (
            f"CREATE OR REPLACE VIEW {target.table('semantic', view['view_name'])} AS\n"
            "SELECT f.*\n"
            f"FROM {target.table('gold', view['fact_table'])} AS f"
        )
        for join in view["joins"]:
            alias = target.quote(join["dimension"])
            key = target.quote(join["key"])
            sql += (
                f"\nLEFT JOIN {target.table('gold', join['dimension'])} AS {alias}"
                f" ON f.{key} = {alias}.{key}"
            )
        views.append(Statement("semantic_view", f"semantic.{view['view_name']}", sql))
    return views


def render_statements(
    target: Target,
    architect: dict[str, Any],
    modeling: dict[str, Any],
    engineering: dict[str, Any],
) -> list[Statement]:
    """Every DDL statement for the use case, in an order that can be executed."""
    statements = [
        Statement("schema", layer, f"CREATE SCHEMA IF NOT EXISTS {target.schema(layer)}")
        for layer in LAYERS
    ]
    created: set[str] = set()

    def add_table(schema: str, name: str, columns: list[dict[str, Any]], suffix: str = "") -> None:
        if f"{schema}.{name}" in created:  # two sources can share a table name
            return
        created.add(f"{schema}.{name}")
        statements.append(_create_table(target, schema, name, columns, suffix))

    change_feed = "\nTBLPROPERTIES ('delta.enableChangeDataFeed' = 'true')"
    for table in architect["bronze_tables"]:
        columns = with_meta(_BRONZE_META, table["columns"])
        add_table("bronze", table["table_name"], columns, change_feed)
    for table in architect["silver_tables"]:
        add_table("silver", table["table_name"], silver_columns(table), change_feed)
    for dimension in modeling["dimensions"]:
        add_table("gold", dimension["table_name"], dimension["columns"])
    for fact in modeling["facts"]:
        names = {column["name"] for column in fact["columns"]}
        partition = fact["partition_column"]
        suffix = f"\nPARTITIONED BY ({target.quote(partition)})" if partition in names else ""
        add_table("gold", fact["table_name"], fact["columns"], suffix)

    statements += _masked_views(target, architect, engineering)
    statements += _semantic_views(target, engineering)
    return statements


_HEADINGS = {
    "schema": "SCHEMAS",
    "bronze": "BRONZE LAYER - raw ingestion",
    "silver": "SILVER LAYER - cleansed and conformed",
    "gold": "GOLD LAYER - dimensional model",
    "masked_view": "MASKED VIEWS - flagged columns hidden",
    "semantic_view": "SEMANTIC LAYER VIEWS",
}


def _section(statement: Statement) -> str:
    return statement.name.split(".")[0] if statement.kind == "table" else statement.kind


def render_script(
    target: Target, use_case_id: str, use_case_name: str, statements: list[Statement]
) -> str:
    """The statements as one script, with a header and a banner per section."""
    rule = "-- " + "=" * 72
    lines = [
        rule,
        f"-- DDL Script: {use_case_name}",
        f"-- Use Case ID: {use_case_id}",
        f"-- Dialect: {target.dialect.value}",
        rule,
    ]
    current = None
    for statement in statements:
        section = _section(statement)
        if section != current:
            current = section
            lines += ["", rule, f"-- {_HEADINGS[section]}", rule]
        lines += ["", statement.sql + ";"]
    return "\n".join(lines) + "\n"
