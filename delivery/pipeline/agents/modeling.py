"""Data modeling: dimensions, facts and grain.

Moved unchanged from docker/app/multi_agent_delivery.py in slice U3."""

from typing import Any

from delivery.logical_types import is_numeric
from delivery.pipeline.intake_rows import column_spec, design_columns_of
from delivery.pipeline.state import PipelineState


class DataModelingAgent:
    """
    Agent 3 - Data Modeling.
    Generates Conceptual and Physical models: Dimensions and Facts.
    """

    def execute(self, context: PipelineState, config: dict) -> dict[str, Any]:
        use_case = context.use_case_data
        context.agent_outputs.get("data_architect", {})
        source_tables = use_case.get("source_tables", [])
        target_tables = use_case.get("target_tables", [])

        # Infer dimensions and facts
        dimensions = self._infer_dimensions(use_case, source_tables, target_tables)
        dimension_sources = {d["description"].removeprefix("Dimension table for ") for d in dimensions}
        facts = self._infer_facts(use_case, source_tables, target_tables, dimension_sources)

        return {
            "conceptual_model": {
                "entities": [d["table_name"] for d in dimensions] + [f["table_name"] for f in facts],
                "relationships": self._infer_relationships(dimensions, facts),
            },
            "dimensions": dimensions,
            "facts": facts,
            "grain_definitions": [
                {"fact_table": f["table_name"], "grain": f["grain"]} for f in facts
            ],
        }

    DIM_PATTERNS = ("customer", "product", "location", "time", "date", "employee", "account", "org", "department", "category", "status", "region", "student", "course", "term", "program", "instructor", "advisor")
    FACT_PATTERNS = ("transaction", "event", "order", "sale", "payment", "claim", "trade", "metric", "activity", "log", "enrollment", "registration", "grade", "attendance", "response", "submission")

    def _infer_dimensions(self, use_case: dict, source_tables, target_tables) -> list[dict]:
        """Dimensions: tables named dim_*, then tables whose name suggests one."""
        dims = []
        seen = set()

        for tbl in target_tables + source_tables:
            tname = tbl.get("table_name", "").lower()
            if tname in seen or tname.startswith("fact_"):
                continue
            if tname.startswith("dim_") or any(pattern in tname for pattern in self.DIM_PATTERNS):
                seen.add(tname)
                base = tname.removeprefix("dim_")
                dims.append({
                    "table_name": f"dim_{base}",
                    "scd_type": "Type 2" if any(p in tname for p in ["customer", "employee", "account", "student"]) else "Type 1",
                    "description": f"Dimension table for {tname}",
                    "columns": self._build_dim_columns(base, design_columns_of(use_case, tbl)),
                })

        # Always include a date dimension
        if not any("date" in d["table_name"] or "time" in d["table_name"] for d in dims):
            dims.append({
                "table_name": "dim_date",
                "scd_type": "Type 0",
                "description": "Standard date dimension",
                "columns": [
                    {"name": "date_key", "type": "INT", "nullable": False, "comment": "Surrogate key YYYYMMDD"},
                    {"name": "full_date", "type": "DATE", "nullable": False, "comment": "Calendar date"},
                    {"name": "year", "type": "INT", "nullable": False, "comment": "Calendar year"},
                    {"name": "quarter", "type": "INT", "nullable": False, "comment": "Quarter 1-4"},
                    {"name": "month", "type": "INT", "nullable": False, "comment": "Month 1-12"},
                    {"name": "day_of_week", "type": "INT", "nullable": False, "comment": "Day of week 1-7"},
                    {"name": "is_weekend", "type": "BOOLEAN", "nullable": False, "comment": "Weekend flag"},
                    {"name": "fiscal_year", "type": "INT", "nullable": True, "comment": "Fiscal year"},
                    {"name": "fiscal_quarter", "type": "INT", "nullable": True, "comment": "Fiscal quarter"},
                ],
            })
        return dims

    def _infer_facts(self, use_case: dict, source_tables, target_tables, dimension_sources: set) -> list[dict]:
        """Facts: tables named fact_*, then tables whose name suggests one.

        A table already modeled as a dimension is not also modeled as a fact.
        """
        facts = []
        seen = set()

        for tbl in target_tables + source_tables:
            tname = tbl.get("table_name", "").lower()
            if tname in seen or tname.startswith("dim_") or tname in dimension_sources:
                continue
            pattern = next((p for p in self.FACT_PATTERNS if p in tname), None)
            if tname.startswith("fact_") or pattern:
                seen.add(tname)
                base = tname.removeprefix("fact_")
                facts.append({
                    "table_name": f"fact_{base}",
                    "grain": f"One row per {pattern}" if pattern else f"One row per {base} record",
                    "description": f"Fact table for {tname}",
                    "partition_column": "event_date",
                    "columns": self._build_fact_columns(base, design_columns_of(use_case, tbl)),
                })

        # Default fact if none inferred
        if not facts:
            uc_name = "use_case_summary"
            facts.append({
                "table_name": f"fact_{uc_name}",
                "grain": "One row per source record per day",
                "description": "Default fact table",
                "partition_column": "event_date",
                "columns": [
                    {"name": "fact_id", "type": "STRING", "nullable": False, "comment": "Surrogate key", "is_measure": False},
                    {"name": "event_date", "type": "DATE", "nullable": False, "comment": "Event date", "is_measure": False},
                    {"name": "dim_key_1", "type": "STRING", "nullable": True, "comment": "FK to dimension", "is_measure": False},
                    {"name": "measure_amount", "type": "DECIMAL(18,4)", "nullable": True, "comment": "Primary measure", "is_measure": True},
                    {"name": "measure_count", "type": "BIGINT", "nullable": True, "comment": "Count measure", "is_measure": True},
                ],
            })
        return facts

    def _build_dim_columns(self, tname: str, source_cols: list[dict]) -> list[dict]:
        columns = [
            {"name": f"{tname}_key", "type": "STRING", "nullable": False, "comment": "Surrogate key"},
            {"name": f"{tname}_id", "type": "STRING", "nullable": False, "comment": "Natural key"},
        ]
        taken = {column["name"] for column in columns}
        for col in source_cols[:15]:
            spec = column_spec(col)
            if spec["name"] in taken:
                continue
            taken.add(spec["name"])
            columns.append({**spec, "nullable": True})
        # SCD columns
        columns.extend([
            {"name": "_effective_from", "type": "TIMESTAMP", "nullable": False, "comment": "SCD effective start"},
            {"name": "_effective_to", "type": "TIMESTAMP", "nullable": True, "comment": "SCD effective end"},
            {"name": "_is_current", "type": "BOOLEAN", "nullable": False, "comment": "Current record flag"},
        ])
        return columns

    def _build_fact_columns(self, tname: str, source_cols: list[dict]) -> list[dict]:
        columns = [
            {"name": "fact_id", "type": "STRING", "nullable": False, "comment": "Surrogate key", "is_measure": False},
            {"name": "event_date", "type": "DATE", "nullable": False, "comment": "Event date", "is_measure": False},
            {"name": "event_timestamp", "type": "TIMESTAMP", "nullable": True, "comment": "Event timestamp", "is_measure": False},
        ]
        taken = {column["name"] for column in columns}
        for col in source_cols[:20]:
            spec = column_spec(col)
            if spec["name"] in taken:
                continue
            taken.add(spec["name"])
            columns.append({**spec, "nullable": True, "is_measure": is_numeric(spec["type"])})
        return columns

    def _infer_relationships(self, dims: list[dict], facts: list[dict]) -> list[dict]:
        rels = []
        for fact in facts:
            for dim in dims:
                rels.append({
                    "from": fact["table_name"],
                    "to": dim["table_name"],
                    "type": "many-to-one",
                    "join_key": f"{dim['table_name'].replace('dim_', '')}_key",
                })
        return rels
