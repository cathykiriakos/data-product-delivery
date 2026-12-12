"""Senior data engineering: masking, pipelines, lineage.

Moved unchanged from docker/app/multi_agent_delivery.py in slice U3."""

from typing import Any

from nidata.pipeline.state import PipelineState


class SeniorDataEngineeringAgent:
    """
    Agent 4 - Senior Data Engineering.
    Metadata-driven patterns, PII masking, transformation logic, pipeline configs.
    Ensures lineage, accuracy, and validity metadata are captured.
    """

    def execute(self, context: PipelineState, config: dict) -> dict[str, Any]:
        use_case = context.use_case_data
        architecture = context.agent_outputs.get("data_architect", {})
        modeling = context.agent_outputs.get("data_modeling", {})

        source_columns = use_case.get("source_columns", [])
        transformations = use_case.get("transformation_rules", [])

        # PII detection and masking
        pii_masking = self._detect_and_mask_pii(source_columns)

        # Transformation logic across layers
        layer_transforms = self._build_layer_transforms(source_columns, transformations, modeling)

        # Pipeline configurations
        pipelines = self._build_pipeline_configs(use_case, architecture)

        # Lineage chains
        lineage_chains = self._build_lineage(use_case, modeling)

        # Semantic views
        semantic_views = self._build_semantic_views(modeling, use_case)

        return {
            "pii_masking": pii_masking,
            "layer_transforms": layer_transforms,
            "pipelines": pipelines,
            "lineage_chains": lineage_chains,
            "semantic_views": semantic_views,
            "accuracy_metadata": {
                "validation_approach": "Row count reconciliation + checksum",
                "tolerance_percent": 0.01,
                "automated_checks": True,
            },
            "validity_metadata": {
                "schema_validation": "Enforce NOT NULL / type checks at Silver",
                "business_rule_validation": "Apply DQ rules before Gold promotion",
                "freshness_check": "Monitor ingestion lag vs SLA",
            },
            "pipeline_tests": self._generate_pipeline_tests(pipelines),
        }

    PII_PATTERNS = {
        "SSN": ["ssn", "social_security", "social_sec"],
        "EMAIL": ["email", "e_mail", "email_address"],
        "PHONE": ["phone", "telephone", "mobile", "cell"],
        "ADDRESS": ["address", "addr", "street", "zip", "postal"],
        "CREDIT_CARD": ["credit_card", "cc_num", "card_number"],
        "BANK_ACCOUNT": ["bank_account", "account_num", "acct_num", "routing", "iban"],
        "DATE_OF_BIRTH": ["dob", "date_of_birth", "birth_date", "birthdate"],
        "NAME": ["first_name", "last_name", "full_name", "customer_name", "fname", "lname"],
        "HEALTH_INFO": ["diagnosis", "patient", "medical", "health", "prescription"],
        "FINANCIAL": ["salary", "income", "tax_id", "wage", "compensation"],
    }

    MASKING_SQL = {
        "SSN": ("HASH", "SHA2({col} || current_timestamp(), 256)"),
        "EMAIL": ("TOKENIZE", "MD5({col})"),
        "PHONE": ("TRUNCATE", "CONCAT('***-***-', RIGHT({col}, 4))"),
        "ADDRESS": ("GENERALIZE", "'[GENERALIZED]'"),
        "CREDIT_CARD": ("HASH", "SHA2({col}, 256)"),
        "BANK_ACCOUNT": ("ENCRYPT", "AES_ENCRYPT({col}, secret('pii_key'))"),
        "DATE_OF_BIRTH": ("GENERALIZE", "YEAR({col})"),
        "NAME": ("TOKENIZE", "MD5({col})"),
        "HEALTH_INFO": ("REDACT", "'[REDACTED]'"),
        "FINANCIAL": ("GENERALIZE", "CASE WHEN {col} < 50000 THEN 'Under 50K' WHEN {col} < 100000 THEN '50K-100K' ELSE 'Over 100K' END"),
    }

    def _detect_and_mask_pii(self, columns: list[dict]) -> list[dict]:
        results = []
        for col in columns:
            cname = col.get("column_name", "").lower()
            for pii_type, patterns in self.PII_PATTERNS.items():
                if any(p in cname for p in patterns):
                    strategy, sql_template = self.MASKING_SQL.get(pii_type, ("REDACT", "'[REDACTED]'"))
                    masking_sql = sql_template.format(col=col.get("column_name", ""))
                    results.append({
                        "column_name": col.get("column_name", ""),
                        "table_name": col.get("table_name", col.get("source_table_id", "unknown")),
                        "pii_type": pii_type,
                        "strategy": strategy,
                        "masking_sql": masking_sql,
                        "access_level": "RESTRICTED" if pii_type in ("SSN", "CREDIT_CARD", "HEALTH_INFO") else "PRIVILEGED",
                    })

                    # Generate masked view SQL
                    tbl = col.get("table_name", col.get("source_table_id", "unknown"))
                    results[-1]["view_sql"] = (
                        f"-- Masked view for {tbl}.{col.get('column_name', '')}\n"
                        f"-- PII Type: {pii_type} | Strategy: {strategy}\n"
                        f"CREATE OR REPLACE VIEW silver.{tbl}_masked AS\n"
                        f"SELECT\n"
                        f"    * EXCEPT ({col.get('column_name', '')}),\n"
                        f"    {masking_sql} AS {col.get('column_name', '')}_masked\n"
                        f"FROM silver.{tbl};\n"
                    )
                    break
        return results

    def _build_layer_transforms(self, columns, transformations, modeling) -> dict[str, Any]:
        return {
            "bronze_to_silver": {
                "pattern": "Metadata-driven schema enforcement + DQ validation",
                "steps": [
                    "Parse raw JSON/CSV payload",
                    "Apply schema enforcement (cast types)",
                    "Null handling and default values",
                    "Deduplication by natural key",
                    "PII column masking for restricted views",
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
                "pattern": "Business-friendly views for BI consumption",
                "steps": [
                    "Create denormalized views joining dims to facts",
                    "Pre-aggregate common metrics",
                    "Apply business naming conventions",
                    "Register in Unity Catalog with documentation",
                ],
            },
            "transformation_count": len(transformations),
        }

    def _build_pipeline_configs(self, use_case: dict, architecture: dict) -> list[dict]:
        pipelines = [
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
        return pipelines

    def _build_lineage(self, use_case: dict, modeling: dict) -> list[dict]:
        chains = []
        for st in use_case.get("source_tables", []):
            sname = st.get("table_name", "unknown")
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

    def _build_semantic_views(self, modeling: dict, use_case: dict) -> list[dict]:
        views = []
        for fact in modeling.get("facts", []):
            dims = modeling.get("dimensions", [])
            join_clauses = []
            for dim in dims:
                dk = dim["table_name"].replace("dim_", "") + "_key"
                join_clauses.append(f"LEFT JOIN gold.{dim['table_name']} {dim['table_name']} ON f.{dk} = {dim['table_name']}.{dk}")
            joins = "\n    ".join(join_clauses) if join_clauses else "-- No dimension joins"
            views.append({
                "view_name": f"semantic.vw_{fact['table_name']}_detail",
                "view_sql": (
                    f"CREATE OR REPLACE VIEW semantic.vw_{fact['table_name']}_detail AS\n"
                    f"SELECT f.*\n"
                    f"    {joins}\n"
                    f"FROM gold.{fact['table_name']} f\n;"
                ),
            })
        return views

    def _generate_pipeline_tests(self, pipelines: list[dict]) -> list[dict]:
        tests = []
        for p in pipelines:
            tests.append({
                "name": f"test_{p['name']}_row_count",
                "description": f"Verify row count for {p['name']} pipeline",
                "sql": f"SELECT COUNT(*) as cnt FROM {p['target'].lower().replace(' ', '_')}.* WHERE _processed_ts >= CURRENT_DATE",
            })
        return tests
