"""Senior data engineering: sensitive columns, pipelines, lineage and views.

The agent describes what to build as data. It writes no SQL. The artifact layer
renders SQL for the target dialect from this output, so the same run can
produce valid PostgreSQL or valid Databricks SQL.
"""

import re
from typing import Any

from delivery.governance import flag_column
from delivery.pipeline.intake_rows import columns_of, table_name
from delivery.pipeline.state import PipelineState


class SeniorDataEngineeringAgent:
    """
    Agent 4 - Senior Data Engineering.
    Metadata-driven patterns, sensitive-column masking, transformation logic, pipeline configs.
    Ensures lineage, accuracy, and validity metadata are captured.
    """

    def execute(self, context: PipelineState, config: dict) -> dict[str, Any]:
        use_case = context.use_case_data
        modeling = context.agent_outputs.get("data_modeling", {})
        transformations = use_case.get("transformation_rules", [])

        return {
            "sensitive_columns": self._flag_sensitive_columns(use_case),
            "layer_transforms": self._build_layer_transforms(transformations),
            "pipelines": self._build_pipeline_configs(),
            "lineage_chains": self._build_lineage(use_case, modeling),
            "file_origins": self._build_file_origins(use_case),
            "semantic_views": self._build_semantic_views(modeling),
            "accuracy_metadata": {
                "validation_approach": "Row count reconciliation + checksum",
                "tolerance_percent": 0.01,
                "automated_checks": True,
            },
            "validity_metadata": {
                "schema_validation": "Enforce NOT NULL / type checks at Silver",
                "business_rule_validation": "Apply DQ rules before Gold promotion",
                "freshness_check": "Monitor ingestion lag against the agreed refresh window",
            },
        }

    def _flag_sensitive_columns(self, use_case: dict) -> list[dict]:
        """Flagged columns, with what the design does to each and who decided.

        Each flag names the silver table the column lands in, so the artifact
        layer can build one masked view per table.
        """
        flagged = []
        for table in use_case.get("source_tables", []):
            silver_table = f"{table_name(table)}_cleaned"
            seen: set[str] = set()
            for column in columns_of(use_case, table):
                flag = flag_column(column)
                if flag is None or flag.column_name in seen:
                    continue
                seen.add(flag.column_name)
                flagged.append({
                    "column_name": flag.column_name,
                    "table_name": silver_table,
                    "sensitivity_type": flag.code,
                    "label": flag.label,
                    "sensitivity": flag.sensitivity.value,
                    "strategy": flag.strategy.value,
                    "source": flag.source,
                    "decided": flag.decided,
                    "decided_by": flag.decided_by,
                    "reason": flag.reason,
                })
        return flagged

    def _build_layer_transforms(self, transformations: list[dict]) -> dict[str, Any]:
        return {
            "bronze_to_silver": {
                "pattern": "Metadata-driven schema enforcement + DQ validation",
                "steps": [
                    "Parse raw JSON/CSV payload",
                    "Apply schema enforcement (cast types)",
                    "Null handling and default values",
                    "Deduplication by natural key",
                    "Mask sensitive columns in the shared views",
                    "Set _is_valid flag based on DQ rules",
                ],
            },
            "silver_to_gold": {
                "pattern": "Dimensional modeling with SCD support",
                "steps": [
                    "Load dimension tables with SCD Type 1/2 merge",
                    "Surrogate key generation",
                    "Fact table aggregation and enrichment",
                    "FK integrity validation",
                    "Partition management",
                ],
            },
            "gold_to_semantic": {
                "pattern": "Reader-friendly views for analysis",
                "steps": [
                    "Create denormalized views joining dims to facts",
                    "Pre-aggregate common metrics",
                    "Apply plain naming conventions",
                    "Register the views in the catalog with documentation",
                ],
            },
            "transformation_count": len(transformations),
        }

    def _build_pipeline_configs(self) -> list[dict]:
        return [
            {
                "name": "bronze_ingestion",
                "description": "Ingest raw data from source systems to Bronze layer",
                "schedule": "0 */4 * * *",
                "trigger": "scheduled",
                "source": "Source Systems",
                "target": "Bronze Layer",
                "cluster_type": "serverless",
            },
            {
                "name": "silver_transformation",
                "description": "Cleanse, validate, and conform data in Silver layer",
                "schedule": "triggered_by_bronze",
                "trigger": "dependency",
                "source": "Bronze Layer",
                "target": "Silver Layer",
                "cluster_type": "serverless",
            },
            {
                "name": "gold_aggregation",
                "description": "Build dimensional model and aggregations in Gold layer",
                "schedule": "triggered_by_silver",
                "trigger": "dependency",
                "source": "Silver Layer",
                "target": "Gold Layer",
                "cluster_type": "serverless",
            },
        ]

    def _build_file_origins(self, use_case: dict) -> list[dict]:
        """Each uploaded file and the source tables read from it."""
        return [
            {
                # Kept to characters that are safe in a diagram label.
                "file": "file." + re.sub(r"[^A-Za-z0-9._ -]", "_", str(file["file_name"])),
                "source": f"source.{str(table).lower()}",
                "sha256": str(file["sha256"]),
            }
            for file in use_case.get("source_files", [])
            for table in file.get("tables", [])
        ]

    def _build_lineage(self, use_case: dict, modeling: dict) -> list[dict]:
        chains = []
        for st in use_case.get("source_tables", []):
            sname = table_name(st)
            for dim in modeling.get("dimensions", []):
                chains.append({
                    "source": f"source.{sname}",
                    "bronze": f"bronze.{sname}_raw",
                    "silver": f"silver.{sname}_cleaned",
                    "gold": f"gold.{dim['table_name']}",
                    "type": "dimension_load",
                })
            for fact in modeling.get("facts", []):
                chains.append({
                    "source": f"source.{sname}",
                    "bronze": f"bronze.{sname}_raw",
                    "silver": f"silver.{sname}_cleaned",
                    "gold": f"gold.{fact['table_name']}",
                    "type": "fact_load",
                })
        return chains

    def _build_semantic_views(self, modeling: dict) -> list[dict]:
        """One detail view per fact, joined to each dimension it can reach.

        A join is listed only when the key column exists on both the fact and
        the dimension. A view that names a missing column would not run.
        """
        views = []
        for fact in modeling.get("facts", []):
            fact_columns = {column["name"] for column in fact.get("columns", [])}
            joins = []
            for dim in modeling.get("dimensions", []):
                key = dim["table_name"].replace("dim_", "") + "_key"
                dim_columns = {column["name"] for column in dim.get("columns", [])}
                if key in fact_columns and key in dim_columns:
                    joins.append({"dimension": dim["table_name"], "key": key})
            views.append({
                "view_name": f"vw_{fact['table_name']}_detail",
                "fact_table": fact["table_name"],
                "joins": joins,
            })
        return views
