"""A repository over any DB-API connection.

The SQL is built from the table manifest and the dialect target, so the same
class serves PostgreSQL and, from slice U9, Unity Catalog. It uses only
statements both support: INSERT, DELETE and SELECT with positional parameters,
written with the marker the dialect's driver expects (``Target.placeholder``).
An upsert is a delete followed by an insert in one transaction, which avoids
``ON CONFLICT`` and ``MERGE``.

A subclass supplies ``connect``. Each public method opens one connection, does
its work in one transaction, and closes it.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from datetime import date, datetime
from typing import Any

from delivery.artifacts.dialect import Target
from delivery.contracts import QuarantineItem, UseCaseIntake
from delivery.persistence import render
from delivery.persistence.manifest import load_manifest
from delivery.persistence.port import (
    ReferenceValue,
    RunSnapshot,
    SchemaVersionMismatch,
    UseCaseNotFound,
    UseCaseSummary,
)

# Tables that hold rows belonging to a use case, children first.
_RUN_TABLES = ("artifact", "sensitive_column", "lineage_node", "lineage_edge", "run")
_USE_CASE_TABLES = (*_RUN_TABLES, "feedback", "quarantine_item")

_FEEDBACK_DEFAULTS = {"resolved": False}


def _date_fact(governance: Any, fact_id: str) -> date | None:
    """A domain fact projected into a column, when the active pack records it as a date."""
    value = governance.fact(fact_id)
    return value if isinstance(value, date) else None


class SqlRepository:
    def __init__(self, target: Target, clock: Callable[[], datetime] = datetime.now):
        self.target = target
        self.manifest = load_manifest()
        self._clock = clock

    # --- for subclasses ------------------------------------------------------
    def connect(self) -> Any:
        """Open a DB-API connection. It must not be in autocommit mode."""
        raise NotImplementedError

    # --- plumbing --------------------------------------------------------------
    @contextmanager
    def _transaction(self) -> Iterator[Any]:
        connection = self.connect()
        cursor = connection.cursor()
        try:
            yield cursor
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def _table(self, name: str) -> str:
        return self.target.table(self.manifest.schema, name)

    def _columns(self, table: str, names: Sequence[str] | None = None) -> str:
        names = names or self.manifest.table(table).column_names
        return ", ".join(self.target.quote(name) for name in names)

    def _insert(self, cursor: Any, table: str, row: dict[str, Any]) -> None:
        names = self.manifest.table(table).column_names
        marks = ", ".join([self.target.placeholder] * len(names))
        sql = f"INSERT INTO {self._table(table)} ({self._columns(table)}) VALUES ({marks})"
        cursor.execute(sql, tuple(row.get(name) for name in names))

    def _delete(self, cursor: Any, table: str, column: str, value: Any) -> None:
        sql = f"DELETE FROM {self._table(table)} WHERE {self._eq(column)}"
        cursor.execute(sql, (value,))

    def _select(
        self, cursor: Any, table: str, where: str = "", params: tuple = (), order: str = ""
    ) -> list[dict[str, Any]]:
        names = self.manifest.table(table).column_names
        sql = f"SELECT {self._columns(table)} FROM {self._table(table)}"
        if where:
            sql += f" WHERE {where}"
        if order:
            sql += f" ORDER BY {order}"
        cursor.execute(sql, params)
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]

    def _eq(self, column: str) -> str:
        return f"{self.target.quote(column)} = {self.target.placeholder}"

    # --- schema ------------------------------------------------------------------
    def apply_schema(self, recreate: bool = False) -> None:
        """Create the schema if it is missing. Never changes an existing one.

        With ``recreate``, the platform schema is dropped first, with everything
        stored in it. Without it, a database set up from a different manifest
        version is refused, because this code would read it wrongly.
        """
        schema = self.target.schema(self.manifest.schema)
        with self._transaction() as cursor:
            if recreate:
                cursor.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            for statement in render.statements(self.target, self.manifest):
                cursor.execute(statement)
            versions = [row["version"] for row in self._select(cursor, "schema_version")]
            if not versions:
                self._insert(
                    cursor,
                    "schema_version",
                    {"version": self.manifest.version, "applied_at": self._clock()},
                )
            elif versions != [self.manifest.version]:
                raise SchemaVersionMismatch(
                    f"the database is at schema version {versions}, and this code needs "
                    f"{self.manifest.version}. Run schema setup with --recreate to drop the "
                    f"{self.manifest.schema} schema and everything stored in it."
                )

    # --- use cases -----------------------------------------------------------------
    def save_use_case(self, intake: UseCaseIntake) -> None:
        governance = intake.governance
        now = self._clock()
        with self._transaction() as cursor:
            existing = self._select(
                cursor, "use_case", self._eq("use_case_id"), (intake.use_case_id,)
            )
            self._delete(cursor, "use_case", "use_case_id", intake.use_case_id)
            self._insert(
                cursor,
                "use_case",
                {
                    "use_case_id": intake.use_case_id,
                    "use_case_name": intake.use_case_name,
                    "tier": governance.tier.value,
                    "owner_name": governance.owner.name if governance.owner else None,
                    "classification": (
                        governance.classification.value if governance.classification else None
                    ),
                    "submitted_on": governance.submitted_on,
                    "irb_expiry": _date_fact(governance, "irb_expiry"),
                    "contract_version": intake.contract_version,
                    "intake_json": intake.model_dump_json(),
                    "created_at": existing[0]["created_at"] if existing else now,
                    "updated_at": now,
                },
            )

    def load_use_case(self, use_case_id: str) -> UseCaseIntake:
        with self._transaction() as cursor:
            rows = self._select(cursor, "use_case", self._eq("use_case_id"), (use_case_id,))
        if not rows:
            raise UseCaseNotFound(use_case_id)
        return UseCaseIntake.model_validate_json(rows[0]["intake_json"])

    def list_use_cases(self) -> list[UseCaseSummary]:
        order = f"{self.target.quote('updated_at')} DESC, {self.target.quote('use_case_id')} DESC"
        with self._transaction() as cursor:
            rows = self._select(cursor, "use_case", order=order)
        return [
            UseCaseSummary(
                use_case_id=row["use_case_id"],
                use_case_name=row["use_case_name"],
                tier=row["tier"],
                owner_name=row["owner_name"],
                classification=row["classification"],
                submitted_on=row["submitted_on"],
                updated_at=row["updated_at"].isoformat(),
            )
            for row in rows
        ]

    def delete_use_case(self, use_case_id: str) -> None:
        with self._transaction() as cursor:
            for table in (*_USE_CASE_TABLES, "use_case"):
                self._delete(cursor, table, "use_case_id", use_case_id)

    # --- runs ------------------------------------------------------------------------
    def save_run(self, run: RunSnapshot) -> None:
        ids = {"run_id": run.run_id, "use_case_id": run.use_case_id}
        with self._transaction() as cursor:
            for table in _RUN_TABLES:
                self._delete(cursor, table, "run_id", run.run_id)
            self._insert(
                cursor,
                "run",
                {
                    **ids,
                    "platform": run.platform,
                    "status": run.status,
                    "started_at": run.started_at,
                    "completed_at": run.completed_at,
                    "error_count": len(run.errors),
                    "errors_json": json.dumps(list(run.errors)),
                    "run_record_json": json.dumps(run.run_record) if run.run_record else None,
                },
            )
            for name, path, size in run.artifacts:
                row = {**ids, "name": name, "path": path, "size_bytes": size}
                self._insert(cursor, "artifact", row)
            for flag in run.sensitive_columns:
                self._insert(cursor, "sensitive_column", {**ids, **flag})
            for node in run.lineage_nodes:
                layer, _, table_name = node.partition(".")
                row = {**ids, "node_id": node, "layer": layer, "table_name": table_name}
                self._insert(cursor, "lineage_node", row)
            for source, target in run.lineage_edges:
                row = {**ids, "source_node_id": source, "target_node_id": target}
                self._insert(cursor, "lineage_edge", row)

    def list_runs(self, use_case_id: str) -> list[RunSnapshot]:
        order = f"{self.target.quote('started_at')} DESC, {self.target.quote('run_id')} DESC"
        by_run = self._eq("run_id")
        runs = []
        with self._transaction() as cursor:
            for row in self._select(cursor, "run", self._eq("use_case_id"), (use_case_id,), order):
                key = (row["run_id"],)
                artifacts = self._select(cursor, "artifact", by_run, key, self.target.quote("name"))
                flags = self._select(
                    cursor,
                    "sensitive_column",
                    by_run,
                    key,
                    f"{self.target.quote('table_name')}, {self.target.quote('column_name')}",
                )
                nodes = self._select(cursor, "lineage_node", by_run, key)
                edges = self._select(cursor, "lineage_edge", by_run, key)
                runs.append(
                    RunSnapshot(
                        run_id=row["run_id"],
                        use_case_id=row["use_case_id"],
                        platform=row["platform"],
                        status=row["status"],
                        started_at=row["started_at"],
                        completed_at=row["completed_at"],
                        errors=tuple(json.loads(row["errors_json"])),
                        run_record=(
                            json.loads(row["run_record_json"]) if row["run_record_json"] else None
                        ),
                        artifacts=tuple((a["name"], a["path"], a["size_bytes"]) for a in artifacts),
                        sensitive_columns=tuple(
                            {k: v for k, v in f.items() if k not in ("run_id", "use_case_id")}
                            for f in flags
                        ),
                        lineage_nodes=tuple(sorted(n["node_id"] for n in nodes)),
                        lineage_edges=tuple(
                            sorted((e["source_node_id"], e["target_node_id"]) for e in edges)
                        ),
                    )
                )
        return runs

    # --- feedback ----------------------------------------------------------------------
    def save_feedback(self, record: dict[str, Any]) -> None:
        with self._transaction() as cursor:
            self._delete(cursor, "feedback", "miss_id", record["miss_id"])
            self._insert(cursor, "feedback", {**_FEEDBACK_DEFAULTS, **record})

    def load_feedback(self, use_case_id: str) -> list[dict[str, Any]]:
        order = f"{self.target.quote('created_at')}, {self.target.quote('miss_id')}"
        with self._transaction() as cursor:
            return self._select(cursor, "feedback", self._eq("use_case_id"), (use_case_id,), order)

    # --- quarantine ----------------------------------------------------------------------
    def save_quarantine(self, items: list[QuarantineItem]) -> None:
        with self._transaction() as cursor:
            for item in items:
                self._delete(cursor, "quarantine_item", "item_id", item.item_id)
                self._insert(
                    cursor,
                    "quarantine_item",
                    {
                        "item_id": item.item_id,
                        "use_case_id": item.use_case_id,
                        "table_name": item.table_name,
                        "column_name": item.column_name,
                        "status": item.status.value,
                        "opened_on": item.opened_on,
                        "acknowledge_by": item.acknowledge_by,
                        "resolve_by": item.resolve_by,
                        "item_json": item.model_dump_json(),
                    },
                )

    def list_quarantine(self, use_case_id: str | None = None) -> list[QuarantineItem]:
        where, params = (self._eq("use_case_id"), (use_case_id,)) if use_case_id else ("", ())
        order = f"{self.target.quote('resolve_by')}, {self.target.quote('item_id')}"
        with self._transaction() as cursor:
            rows = self._select(cursor, "quarantine_item", where, params, order)
        return [QuarantineItem.model_validate_json(row["item_json"]) for row in rows]

    # --- reference lists -----------------------------------------------------------------
    def replace_reference_list(self, list_name: str, values: list[ReferenceValue]) -> None:
        with self._transaction() as cursor:
            self._delete(cursor, "reference_value", "list_name", list_name)
            for value in values:
                self._insert(
                    cursor,
                    "reference_value",
                    {
                        "list_name": list_name,
                        "code": value.code,
                        "label": value.label,
                        "sort_order": value.sort_order,
                        "is_active": True,
                    },
                )

    def list_reference(self, list_name: str) -> list[ReferenceValue]:
        where = f"{self._eq('list_name')} AND {self._eq('is_active')}"
        order = f"{self.target.quote('sort_order')}, {self.target.quote('label')}"
        with self._transaction() as cursor:
            rows = self._select(cursor, "reference_value", where, (list_name, True), order)
        return [ReferenceValue(row["code"], row["label"], row["sort_order"]) for row in rows]
