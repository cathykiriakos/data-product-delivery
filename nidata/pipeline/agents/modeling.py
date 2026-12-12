"""Data modeling: dimensions, facts and grain.

Moved unchanged from docker/app/multi_agent_delivery.py in slice U3."""

from typing import Any

from nidata.pipeline.state import PipelineState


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
        source_columns = use_case.get("source_columns", [])

        # Infer dimensions and facts
        dimensions = self._infer_dimensions(source_tables, source_columns, target_tables)
        facts = self._infer_facts(source_tables, source_columns, target_tables)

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

    def _infer_dimensions(self, source_tables, source_columns, target_tables) -> list[dict]:
        dims = []
        dim_patterns = ["customer", "product", "location", "time", "date", "employee", "account", "org", "department", "category", "status", "region"]
        seen = set()

        for tbl in target_tables + source_tables:
            tname = tbl.get("table_name", "").lower()
            for pattern in dim_patterns:
                if pattern in tname and tname not in seen:
                    seen.add(tname)
                    cols = [c for c in source_columns if c.get("source_table_id") == tbl.get("source_table_id")]
                    dims.append({
                        "table_name": f"dim_{tname.replace('dim_', '')}",
                        "scd_type": "Type 2" if any(p in tname for p in ["customer", "employee", "account"]) else "Type 1",
                        "description": f"Dimension table for {tname}",
                        "columns": self._build_dim_columns(tname, cols),
                    })
                    break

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

    def _infer_facts(self, source_tables, source_columns, target_tables) -> list[dict]:
        facts = []
        fact_patterns = ["transaction", "event", "order", "sale", "payment", "claim", "trade", "metric", "activity", "log"]

        for tbl in target_tables + source_tables:
            tname = tbl.get("table_name", "").lower()
            for pattern in fact_patterns:
                if pattern in tname:
                    cols = [c for c in source_columns if c.get("source_table_id") == tbl.get("source_table_id")]
                    facts.append({
                        "table_name": f"fact_{tname.replace('fact_', '')}",
                        "grain": f"One row per {pattern}",
                        "description": f"Fact table for {tname}",
                        "partition_column": "event_date",
                        "columns": self._build_fact_columns(tname, cols),
                    })
                    break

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
        for col in source_cols[:15]:
            cname = col.get("column_name", "unknown").lower()
            ctype = col.get("data_type", "STRING").upper()
            columns.append({
                "name": cname,
                "type": ctype if ctype in ("STRING", "INT", "BIGINT", "DATE", "TIMESTAMP", "BOOLEAN", "DECIMAL(18,2)", "DOUBLE") else "STRING",
                "nullable": True,
                "comment": col.get("description", ""),
            })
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
        numeric_types = {"int", "integer", "bigint", "decimal", "numeric", "float", "double", "real"}
        for col in source_cols[:20]:
            cname = col.get("column_name", "unknown").lower()
            ctype = col.get("data_type", "string").lower()
            is_measure = any(t in ctype for t in numeric_types)
            columns.append({
                "name": cname,
                "type": ctype.upper() if ctype.upper() in ("STRING", "INT", "BIGINT", "DATE", "TIMESTAMP", "BOOLEAN", "DECIMAL(18,2)", "DOUBLE") else "STRING",
                "nullable": True,
                "comment": col.get("description", ""),
                "is_measure": is_measure,
            })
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
