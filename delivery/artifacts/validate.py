"""Checks every artifact passes before it is written.

Each check returns a ``Check`` with a pass or fail and a short detail. The
writer runs them all on the rendered text, in memory. If any check fails,
nothing but the validation report is written, and the run fails.
"""

from __future__ import annotations

import logging
import re
from dataclasses import asdict, dataclass
from typing import Any

import sqlglot
from pydantic import ValidationError
from sqlglot import exp
from sqlglot.errors import SqlglotError

from delivery.artifacts.assertions import GENERATED, Assertion
from delivery.artifacts.ddl import Statement
from delivery.artifacts.dialect import Dialect, Target
from delivery.artifacts.lineage import LineageGraph, parse_graph_json, parse_mermaid
from delivery.contracts import RunRecord
from delivery.governance import MASKING, MaskStrategy, disclaimer

# Tokens that are valid on Databricks and wrong in PostgreSQL. The parser
# accepts some of them for PostgreSQL, so they are checked by name.
_NOT_POSTGRES = (r"\bSTRING\b", r"\bUSING\s+DELTA\b", r"\bTBLPROPERTIES\b", r"\bPARTITIONED\s+BY\b")


@dataclass(frozen=True)
class Check:
    name: str
    artifact: str
    passed: bool
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse_error(sql: str, dialect: Dialect) -> str | None:
    """Why a statement does not parse in a dialect, or None when it does."""
    logger = logging.getLogger("sqlglot")
    previous = logger.level
    logger.setLevel(logging.ERROR)  # the fallback to Command is reported below, not logged
    try:
        tree = sqlglot.parse_one(sql, read=dialect.value)
    except SqlglotError as error:
        return " ".join(str(error).split())[:300]
    finally:
        logger.setLevel(previous)
    if isinstance(tree, exp.Command):
        return "not recognized as a complete statement"
    return None


def check_ddl_parses(statements: list[Statement], target: Target) -> Check:
    failures = [
        f"{statement.name}: {problem}"
        for statement in statements
        if (problem := parse_error(statement.sql, target.dialect))
    ]
    detail = "; ".join(failures) or f"{len(statements)} statements parse as {target.dialect.value}"
    return Check("ddl_parses", "sql/ddl_complete.sql", not failures, detail)


def check_ddl_dialect(statements: list[Statement], target: Target) -> Check:
    """PostgreSQL DDL holds no Databricks-only type or clause."""
    if target.dialect is not Dialect.POSTGRES:
        return Check("ddl_dialect", "sql/ddl_complete.sql", True, "not applicable to databricks")
    failures = [
        f"{statement.name}: {pattern}"
        for statement in statements
        for pattern in _NOT_POSTGRES
        if re.search(pattern, statement.sql, flags=re.IGNORECASE)
    ]
    detail = "; ".join(failures) or "no Databricks-only type or clause"
    return Check("ddl_dialect", "sql/ddl_complete.sql", not failures, detail)


def check_assertions_parse(assertions: list[Assertion], target: Target) -> Check:
    generated = [a for a in assertions if a.status == GENERATED]
    failures = [
        f"{assertion.name}: {problem}"
        for assertion in generated
        if (problem := parse_error(assertion.sql, target.dialect))
    ]
    detail = "; ".join(failures) or (
        f"{len(generated)} of {len(assertions)} rules have an assertion, all parse"
    )
    return Check("assertions_parse", "tests/dq_assertions.sql", not failures, detail)


def check_masking(
    statements: list[Statement], engineering: dict[str, Any], target: Target
) -> Check:
    """Each flagged column is masked in its view, or absent if it was removed."""
    views = {s.name: s.sql for s in statements if s.kind == "masked_view"}
    tables = {s.name: s.sql for s in statements if s.kind == "table"}
    failures = []
    flags = engineering["sensitive_columns"]
    masked = [f for f in flags if f["strategy"] in MASKING]
    removed = [f for f in flags if f["strategy"] == MaskStrategy.REMOVE]
    kept = len(flags) - len(masked) - len(removed)
    for flag in removed:
        if f"    {target.quote(flag['column_name'])} " in tables.get(
            f"silver.{flag['table_name']}", ""
        ):
            failures.append(f"{flag['table_name']}.{flag['column_name']}: removed but present")
    for flag in masked:
        view = views.get(f"silver.{flag['table_name']}_masked")
        quoted = target.quote(flag["column_name"])
        if view is None:
            failures.append(f"{flag['table_name']}.{flag['column_name']}: no masked view")
        elif f" AS {quoted}" not in view:
            failures.append(f"{flag['table_name']}.{flag['column_name']}: selected unmasked")
    summary = f"{len(masked)} flagged columns masked in {len(views)} views"
    if removed:
        summary += f"; {len(removed)} left out of the design"
    if kept:
        summary += f"; {kept} kept in clear on a recorded decision"
    detail = "; ".join(failures) or summary
    return Check("masking_complete", "sql/ddl_complete.sql", not failures, detail)


def check_lineage(graph: LineageGraph, graph_json: str, diagram: str) -> Check:
    """graph.json and the diagram in the spec describe the same nodes and edges."""
    expected = (set(graph.nodes), graph.edge_set())
    problems = []
    if parse_graph_json(graph_json) != expected:
        problems.append("graph.json differs from the lineage graph")
    if parse_mermaid(diagram) != expected:
        problems.append("the diagram in delivery_summary.md differs from the lineage graph")
    detail = "; ".join(problems) or f"{len(graph.nodes)} nodes and {len(graph.edges)} edges agree"
    return Check("lineage_consistent", "graph.json", not problems, detail)


def check_disclaimer(summary: str) -> Check:
    passed = disclaimer() in summary
    detail = "the sensitivity disclaimer is present" if passed else "the disclaimer is missing"
    return Check("sensitivity_disclaimer", "delivery_summary.md", passed, detail)


def check_run_record(run_record_json: str) -> Check:
    try:
        record = RunRecord.model_validate_json(run_record_json)
    except ValidationError as error:
        return Check("run_record_valid", "run_record.json", False, str(error)[:300])
    passed = len(record.input_hash) == 64
    detail = "satisfies the run record contract" if passed else "input_hash is not a SHA-256"
    return Check("run_record_valid", "run_record.json", passed, detail)
