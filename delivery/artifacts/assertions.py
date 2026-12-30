"""Data quality rules as SQL assertions that run on either backend.

An assertion is a SELECT that returns the rows breaking a rule. Zero rows means
the rule holds. Only rules that can be tied to a table and column in the
generated DDL become assertions, so the assertion file always runs against the
schema it ships with. Every other rule is listed with the reason it was left
out, and nothing is dropped silently.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from delivery.artifacts.dialect import Target

GENERATED = "generated"
NOT_GENERATED = "not_generated"


@dataclass(frozen=True)
class Assertion:
    name: str
    rule_name: str
    rule_type: str
    severity: str
    status: str  # generated | not_generated
    table: str  # schema.table in the generated DDL, or "" when unresolved
    column: str
    sql: str  # the assertion, or "" when not generated
    reason: str  # why it was not generated, or ""
    source_sql: str  # the SQL the requester supplied with the rule, unverified

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _slug(text: str) -> str:
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]", "_", text.lower())).strip("_")[:80] or "rule"


def table_index(architect: dict[str, Any], modeling: dict[str, Any]) -> dict[str, set[str]]:
    """Every table the DDL creates that a rule may target: schema.table -> columns."""
    index: dict[str, set[str]] = {}
    for table in architect["silver_tables"]:
        index[f"silver.{table['table_name']}"] = {c["name"] for c in table["columns"]}
    for table in modeling["dimensions"] + modeling["facts"]:
        index[f"gold.{table['table_name']}"] = {c["name"] for c in table["columns"]}
    return index


def _resolve(target_table: str, column: str, index: dict[str, set[str]]) -> str | None:
    """The generated table a rule's table name refers to, if it has the column."""
    name = target_table.lower()
    candidates = [
        f"gold.fact_{name}",
        f"gold.dim_{name}",
        f"gold.{name}",
        f"silver.{name}_cleaned",
        f"silver.{name}",
    ]
    return next((c for c in candidates if column in index.get(c, ())), None)


def _sql(target: Target, rule_type: str, table: str, column: str) -> str | None:
    schema, name = table.split(".", 1)
    qualified, quoted = target.table(schema, name), target.quote(column)
    kind = rule_type.upper()
    if "NOT_NULL" in kind or kind in {"REQUIRED", "COMPLETENESS"}:
        return f"SELECT * FROM {qualified} WHERE {quoted} IS NULL"
    if "UNIQUE" in kind:
        return (
            f"SELECT {quoted}, COUNT(*) AS occurrences FROM {qualified} "
            f"GROUP BY {quoted} HAVING COUNT(*) > 1"
        )
    return None


def build_assertions(
    target: Target,
    quality: dict[str, Any],
    architect: dict[str, Any],
    modeling: dict[str, Any],
) -> list[Assertion]:
    """One entry per data quality rule: an assertion, or the reason there is none."""
    index = table_index(architect, modeling)
    assertions: list[Assertion] = []
    used: set[str] = set()

    for position, rule in enumerate(quality["dq_rules"], 1):
        base = _slug(rule["rule_name"])
        name = base if base not in used else f"{base}_{position}"
        used.add(name)
        column = rule["target_column"].lower()
        table = _resolve(rule["target_table"], column, index) if column else None

        sql, reason = "", ""
        if not rule["target_table"] or not column:
            reason = "The rule names no target table or column."
        elif table is None:
            reason = (
                f"Column {column!r} of table {rule['target_table']!r} "
                "is not in the generated schema."
            )
        else:
            sql = _sql(target, rule["rule_type"], table, column) or ""
            if not sql:
                reason = (
                    f"Rule type {rule['rule_type']!r} has no generated form. "
                    "The requester's SQL is kept below, unverified."
                )

        assertions.append(
            Assertion(
                name=name,
                rule_name=rule["rule_name"],
                rule_type=rule["rule_type"],
                severity=rule["severity"],
                status=GENERATED if sql else NOT_GENERATED,
                table=table or "",
                column=column,
                sql=sql,
                reason=reason,
                source_sql=rule["rule_sql"],
            )
        )
    return assertions


def render_script(target: Target, use_case_id: str, assertions: list[Assertion]) -> str:
    """The generated assertions as one script. Each SELECT returns failing rows."""
    rule = "-- " + "=" * 72
    generated = [a for a in assertions if a.status == GENERATED]
    lines = [
        rule,
        f"-- Data quality assertions: {use_case_id}",
        f"-- Dialect: {target.dialect.value}",
        "-- Each statement returns the rows that break a rule. No rows means it holds.",
        f"-- {len(generated)} of {len(assertions)} rules have a generated assertion.",
        "-- The rest are listed in dq_assertions.json with the reason.",
        rule,
    ]
    for assertion in generated:
        lines += [
            "",
            f"-- assertion: {assertion.name}",
            f"-- rule: {assertion.rule_name} [{assertion.severity}]",
            assertion.sql + ";",
        ]
    return "\n".join(lines) + "\n"


def run_assertions(connection: Any, assertions: list[Assertion]) -> dict[str, int]:
    """Run each generated assertion on a DB-API connection: name -> failing row count."""
    failures: dict[str, int] = {}
    for assertion in assertions:
        if assertion.status != GENERATED:
            continue
        cursor = connection.cursor()
        try:
            cursor.execute(assertion.sql)
            failures[assertion.name] = len(cursor.fetchall())
        finally:
            cursor.close()
    return failures
