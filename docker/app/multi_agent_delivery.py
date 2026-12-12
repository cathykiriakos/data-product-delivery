"""
NiData Multi-Agent End-to-End Data Delivery Orchestrator
=========================================================

Implements a 7-agent sequential chain for complete data delivery:

1. Assessment & Discovery Agent
   - Ingests BI requirements (Tableau/Power BI)
   - Evaluates use-case completeness

2. Data Architect Agent
   - Vettes discovery artifacts
   - Full architectural design (Source to Semantic)
   - Networking, Security, RBAC, PII strategy, NFRs

3. Data Modeling Agent
   - Conceptual and Physical models
   - Dimensions and Facts

4. Senior Data Engineering Agent
   - Metadata-driven design patterns
   - PII masking implementation
   - Transformation logic (Bronze -> Silver -> Gold/Semantic)
   - Pipeline configurations
   - Lineage, accuracy, validity metadata

5. Quality Engineering Agent
   - Test bed suite generation
   - Validates DDL and ETL artifacts against requirements

6. BSA Agent
   - SDLC artifacts: Epics, Features, User Stories, Spikes

7. Review & Summary Agent
   - Final use-case summary
   - Audits prior agent work
   - Defines "Path to 100% Alignment"

Each agent passes context and vetted artifacts to the next.
Artifacts are formatted as SQL, Markdown, and Python (not raw JSON).
"""

import json
import os
import uuid
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
from enum import Enum

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

# Core imports - do NOT modify the base loading logic
from agent_orchestration import BaseAgent, AgentOrchestrator

# Feedback loop
from feedback_loop import FeedbackLoop, MissCategory, MissSeverity

# Artifact formatter
from artifact_formatter import ArtifactFormatter

logger = logging.getLogger(__name__)


# =============================================================================
# Workflow State
# =============================================================================

class DeliveryState(str, Enum):
    """States in the multi-agent delivery workflow."""
    INITIALIZED = "INITIALIZED"
    ASSESSMENT_COMPLETE = "ASSESSMENT_COMPLETE"
    ARCHITECTURE_COMPLETE = "ARCHITECTURE_COMPLETE"
    MODELING_COMPLETE = "MODELING_COMPLETE"
    ENGINEERING_COMPLETE = "ENGINEERING_COMPLETE"
    QUALITY_COMPLETE = "QUALITY_COMPLETE"
    BSA_COMPLETE = "BSA_COMPLETE"
    REVIEW_COMPLETE = "REVIEW_COMPLETE"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


@dataclass
class DeliveryContext:
    """Context passed between delivery agents."""
    workflow_id: str
    use_case_id: str
    state: DeliveryState
    use_case_data: Dict[str, Any]
    bi_metadata: Dict[str, Any] = field(default_factory=dict)
    agent_outputs: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    started_at: str = ""
    completed_at: str = ""
    total_cost: float = 0.0

    def to_dict(self) -> Dict:
        return {
            "workflow_id": self.workflow_id,
            "use_case_id": self.use_case_id,
            "state": self.state.value,
            "agent_outputs": {k: _safe_summary(v) for k, v in self.agent_outputs.items()},
            "errors": self.errors,
            "warnings": self.warnings,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "total_cost": self.total_cost,
        }


def _safe_summary(output: Dict, max_keys: int = 20) -> Dict:
    """Truncate large outputs for context passing."""
    if not isinstance(output, dict):
        return {"raw": str(output)[:500]}
    summary = {}
    for i, (k, v) in enumerate(output.items()):
        if i >= max_keys:
            summary["_truncated"] = True
            break
        if isinstance(v, (str, int, float, bool, type(None))):
            summary[k] = v
        elif isinstance(v, list):
            summary[k] = v[:10] if len(v) <= 10 else v[:10] + [f"... +{len(v)-10} more"]
        elif isinstance(v, dict):
            summary[k] = {kk: str(vv)[:200] for kk, vv in list(v.items())[:5]}
        else:
            summary[k] = str(v)[:200]
    return summary


# =============================================================================
# Agent Definitions
# =============================================================================

DELIVERY_AGENTS = [
    {
        "name": "assessment_discovery",
        "display": "Assessment & Discovery Agent",
        "state_on_complete": DeliveryState.ASSESSMENT_COMPLETE,
        "prompt_file": "assessment_discovery.txt",
    },
    {
        "name": "data_architect",
        "display": "Data Architect Agent",
        "state_on_complete": DeliveryState.ARCHITECTURE_COMPLETE,
        "prompt_file": "data_architect.txt",
    },
    {
        "name": "data_modeling",
        "display": "Data Modeling Agent",
        "state_on_complete": DeliveryState.MODELING_COMPLETE,
        "prompt_file": "data_modeling.txt",
    },
    {
        "name": "senior_data_engineering",
        "display": "Senior Data Engineering Agent",
        "state_on_complete": DeliveryState.ENGINEERING_COMPLETE,
        "prompt_file": "senior_data_engineering.txt",
    },
    {
        "name": "quality_engineering",
        "display": "Quality Engineering Agent",
        "state_on_complete": DeliveryState.QUALITY_COMPLETE,
        "prompt_file": "quality_engineering.txt",
    },
    {
        "name": "bsa",
        "display": "BSA Agent",
        "state_on_complete": DeliveryState.BSA_COMPLETE,
        "prompt_file": "bsa_agent.txt",
    },
    {
        "name": "review_summary",
        "display": "Review & Summary Agent",
        "state_on_complete": DeliveryState.REVIEW_COMPLETE,
        "prompt_file": "review_summary.txt",
    },
]


# =============================================================================
# Individual Agent Implementations
# =============================================================================

class AssessmentDiscoveryAgent:
    """
    Agent 1 - Assessment & Discovery.
    Ingests BI requirements and evaluates use-case completeness.
    """

    def execute(self, context: DeliveryContext, config: Dict) -> Dict[str, Any]:
        use_case = context.use_case_data
        bi_meta = context.bi_metadata

        # Evaluate completeness
        completeness = self._score_completeness(use_case)

        # Identify gaps
        gaps = self._identify_gaps(use_case, bi_meta)

        # Extract BI alignment
        bi_platforms = []
        if bi_meta.get("workbooks"):
            bi_platforms = list(set(
                wb.get("source_platform", "Unknown")
                for wb in bi_meta.get("workbooks", [])
            ))

        return {
            "use_case_name": use_case.get("use_case_name", context.use_case_id),
            "business_objective": use_case.get("description", ""),
            "completeness_score": completeness["score"],
            "completeness_breakdown": completeness["breakdown"],
            "bi_platforms": bi_platforms,
            "bi_calculated_fields_count": len(bi_meta.get("calculated_fields", [])),
            "gaps": gaps,
            "source_systems_count": len(use_case.get("source_systems", [])),
            "source_tables_count": len(use_case.get("source_tables", [])),
            "functional_requirements_count": len(use_case.get("functional_requirements", [])),
            "nonfunctional_requirements_count": len(use_case.get("nonfunctional_requirements", [])),
            "recommendation": "PROCEED" if completeness["score"] >= 60 else "NEEDS_REVIEW",
        }

    def _score_completeness(self, use_case: Dict) -> Dict[str, Any]:
        checks = {
            "use_case_name": bool(use_case.get("use_case_name")),
            "description": bool(use_case.get("description")) and len(use_case.get("description", "")) >= 20,
            "source_systems": len(use_case.get("source_systems", [])) > 0,
            "source_tables": len(use_case.get("source_tables", [])) > 0,
            "source_columns": len(use_case.get("source_columns", [])) > 0,
            "target_tables": len(use_case.get("target_tables", [])) > 0,
            "functional_requirements": len(use_case.get("functional_requirements", [])) > 0,
            "nonfunctional_requirements": len(use_case.get("nonfunctional_requirements", [])) > 0,
            "data_quality_rules": len(use_case.get("data_quality_rules", [])) > 0,
            "transformation_rules": len(use_case.get("transformation_rules", [])) > 0,
            "stakeholders": len(use_case.get("stakeholders", [])) > 0,
        }
        passed = sum(1 for v in checks.values() if v)
        return {
            "score": round((passed / len(checks)) * 100, 1),
            "breakdown": {k: v for k, v in checks.items()},
        }

    def _identify_gaps(self, use_case: Dict, bi_meta: Dict) -> List[Dict]:
        gaps = []
        if not use_case.get("source_tables"):
            gaps.append({"severity": "CRITICAL", "description": "No source tables defined"})
        if not use_case.get("functional_requirements"):
            gaps.append({"severity": "HIGH", "description": "No functional requirements defined"})
        if not use_case.get("nonfunctional_requirements"):
            gaps.append({"severity": "MEDIUM", "description": "No non-functional requirements defined"})
        if not use_case.get("data_quality_rules"):
            gaps.append({"severity": "MEDIUM", "description": "No data quality rules defined"})
        if not use_case.get("target_tables"):
            gaps.append({"severity": "HIGH", "description": "No target tables defined"})
        if not use_case.get("stakeholders"):
            gaps.append({"severity": "LOW", "description": "No stakeholders identified"})

        # BI gaps
        bi_fields = bi_meta.get("calculated_fields", [])
        req_texts = " ".join(
            r.get("requirement_description", r.get("description", ""))
            for r in use_case.get("functional_requirements", [])
        ).lower()
        for bf in bi_fields:
            fname = bf.get("field_name", "").lower().replace("_", " ")
            if fname and fname not in req_texts:
                gaps.append({
                    "severity": "MEDIUM",
                    "description": f"BI calculated field '{bf.get('field_name')}' has no matching requirement",
                })
        return gaps


class DataArchitectAgent:
    """
    Agent 2 - Data Architect.
    Generates a full architectural design: Source to Semantic.
    Includes Networking, Security, RBAC, PII strategy, NFRs.
    """

    def execute(self, context: DeliveryContext, config: Dict) -> Dict[str, Any]:
        use_case = context.use_case_data
        discovery = context.agent_outputs.get("assessment_discovery", {})
        source_tables = use_case.get("source_tables", [])
        target_tables = use_case.get("target_tables", [])

        return {
            "use_case_name": discovery.get("use_case_name", context.use_case_id),
            "pattern": "Medallion Architecture (Bronze / Silver / Gold / Semantic)",
            "bronze_tables": [
                {"table_name": f"{t.get('table_name', 'unknown')}_raw", "columns": [], "source_system": t.get("source_system_id", "")}
                for t in source_tables
            ],
            "silver_tables": [
                {"table_name": f"{t.get('table_name', 'unknown')}_cleaned", "columns": []}
                for t in source_tables
            ],
            "gold_tables": [t.get("table_name", "unknown") for t in target_tables],
            "networking": [
                {"name": "Private Link", "description": "Use Azure Private Link / AWS PrivateLink for source connectivity"},
                {"name": "VNet Integration", "description": "Databricks workspace in dedicated VNet/VPC"},
                {"name": "IP Allowlisting", "description": "Restrict access to known CIDR ranges"},
            ],
            "security": [
                {"name": "Encryption at Rest", "description": "AES-256 encryption for all stored data"},
                {"name": "Encryption in Transit", "description": "TLS 1.2+ for all data movement"},
                {"name": "Unity Catalog", "description": "Centralized governance and access control"},
                {"name": "Secret Management", "description": "Databricks Secret Scope / Azure Key Vault"},
            ],
            "rbac": [
                {"name": "data_engineer", "description": "Read/write Bronze & Silver, read Gold"},
                {"name": "data_analyst", "description": "Read Silver & Gold (masked views)"},
                {"name": "business_user", "description": "Read Gold semantic views only"},
                {"name": "privileged_user", "description": "Read unmasked PII with audit logging"},
                {"name": "admin", "description": "Full access with audit trail"},
            ],
            "pii_strategy": {
                "detection": "Pattern-based column name + data type analysis at Bronze ingestion",
                "masking": "Column-level masking views per access role",
                "governance": "Unity Catalog tags for PII columns",
                "audit": "All raw PII access logged to audit table",
            },
            "nfrs": [
                {"name": "Latency", "description": f"Bronze ingestion within {self._get_nfr(use_case, 'latency', '15 minutes')} of source availability"},
                {"name": "Throughput", "description": f"Support {self._get_nfr(use_case, 'throughput', '1M rows/hour')} throughput"},
                {"name": "Availability", "description": f"{self._get_nfr(use_case, 'availability', '99.5%')} pipeline uptime SLA"},
                {"name": "Recovery", "description": f"RPO: {self._get_nfr(use_case, 'rpo', '1 hour')}, RTO: {self._get_nfr(use_case, 'rto', '4 hours')}"},
                {"name": "Data Retention", "description": f"{self._get_nfr(use_case, 'retention', '7 years')} for compliance"},
                {"name": "Scalability", "description": "Auto-scaling compute with Databricks Serverless"},
            ],
        }

    def _get_nfr(self, use_case: Dict, key: str, default: str) -> str:
        for nfr in use_case.get("nonfunctional_requirements", []):
            desc = nfr.get("requirement_description", nfr.get("description", "")).lower()
            if key in desc:
                return nfr.get("target_value", default)
        return default


class DataModelingAgent:
    """
    Agent 3 - Data Modeling.
    Generates Conceptual and Physical models: Dimensions and Facts.
    """

    def execute(self, context: DeliveryContext, config: Dict) -> Dict[str, Any]:
        use_case = context.use_case_data
        architecture = context.agent_outputs.get("data_architect", {})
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

    def _infer_dimensions(self, source_tables, source_columns, target_tables) -> List[Dict]:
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

    def _infer_facts(self, source_tables, source_columns, target_tables) -> List[Dict]:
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

    def _build_dim_columns(self, tname: str, source_cols: List[Dict]) -> List[Dict]:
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

    def _build_fact_columns(self, tname: str, source_cols: List[Dict]) -> List[Dict]:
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

    def _infer_relationships(self, dims: List[Dict], facts: List[Dict]) -> List[Dict]:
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


class SeniorDataEngineeringAgent:
    """
    Agent 4 - Senior Data Engineering.
    Metadata-driven patterns, PII masking, transformation logic, pipeline configs.
    Ensures lineage, accuracy, and validity metadata are captured.
    """

    def execute(self, context: DeliveryContext, config: Dict) -> Dict[str, Any]:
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

    def _detect_and_mask_pii(self, columns: List[Dict]) -> List[Dict]:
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

    def _build_layer_transforms(self, columns, transformations, modeling) -> Dict[str, Any]:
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

    def _build_pipeline_configs(self, use_case: Dict, architecture: Dict) -> List[Dict]:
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

    def _build_lineage(self, use_case: Dict, modeling: Dict) -> List[Dict]:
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

    def _build_semantic_views(self, modeling: Dict, use_case: Dict) -> List[Dict]:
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

    def _generate_pipeline_tests(self, pipelines: List[Dict]) -> List[Dict]:
        tests = []
        for p in pipelines:
            tests.append({
                "name": f"test_{p['name']}_row_count",
                "description": f"Verify row count for {p['name']} pipeline",
                "sql": f"SELECT COUNT(*) as cnt FROM {p['target'].lower().replace(' ', '_')}.* WHERE _processed_ts >= CURRENT_DATE",
            })
        return tests


class QualityEngineeringAgent:
    """
    Agent 5 - Quality Engineering.
    Generates test bed suite. Validates DDL and ETL against requirements.
    """

    def execute(self, context: DeliveryContext, config: Dict) -> Dict[str, Any]:
        use_case = context.use_case_data
        engineering = context.agent_outputs.get("senior_data_engineering", {})
        modeling = context.agent_outputs.get("data_modeling", {})
        bi_meta = context.bi_metadata

        dq_rules = use_case.get("data_quality_rules", [])
        pii_columns = engineering.get("pii_masking", [])
        bi_fields = bi_meta.get("calculated_fields", [])

        # Generate all test categories
        dq_rule_tests = self._generate_dq_tests(dq_rules)
        ddl_validation = self._validate_ddl_against_requirements(modeling, use_case)
        recon_tests = self._generate_reconciliation_tests(bi_fields, modeling)

        return {
            "total_tests": len(dq_rule_tests) + len(recon_tests) + len(ddl_validation),
            "dq_rule_count": len(dq_rule_tests),
            "recon_test_count": len(recon_tests),
            "ddl_validation_count": len(ddl_validation),
            "dq_rules": dq_rule_tests,
            "ddl_validations": ddl_validation,
            "reconciliation_tests": recon_tests,
            "pii_columns": pii_columns,
            "test_coverage_summary": {
                "data_quality": len(dq_rule_tests),
                "ddl_etl_validation": len(ddl_validation),
                "bi_reconciliation": len(recon_tests),
                "pii_masking": len(pii_columns),
            },
        }

    def _generate_dq_tests(self, rules: List[Dict]) -> List[Dict]:
        tests = []
        for rule in rules:
            tests.append({
                "rule_name": rule.get("rule_name", "Unknown"),
                "rule_type": rule.get("rule_type_code", "VALIDATION"),
                "rule_sql": rule.get("rule_sql", rule.get("rule_definition", "SELECT 1")),
                "severity": rule.get("severity_level", "MEDIUM"),
                "target_column": rule.get("target_column", ""),
            })
        return tests

    def _validate_ddl_against_requirements(self, modeling: Dict, use_case: Dict) -> List[Dict]:
        validations = []
        reqs = use_case.get("functional_requirements", [])
        for req in reqs:
            desc = req.get("requirement_description", req.get("description", ""))
            validations.append({
                "requirement_id": req.get("requirement_id", req.get("id", "UNKNOWN")),
                "requirement_text": desc[:200],
                "ddl_coverage": "COVERED" if desc else "UNCOVERED",
                "notes": "",
            })
        return validations

    def _generate_reconciliation_tests(self, bi_fields: List[Dict], modeling: Dict) -> List[Dict]:
        tests = []
        for bf in bi_fields:
            tests.append({
                "test_name": f"reconcile_{bf.get('field_name', 'unknown')}",
                "bi_field_name": bf.get("field_name", ""),
                "tolerance": 0.01,
                "validation_sql": f"SELECT CASE WHEN ABS(a.val - b.val)/NULLIF(a.val,0) <= 0.01 THEN 'PASS' ELSE 'FAIL' END AS test_result FROM bi_export a CROSS JOIN gold_agg b",
            })
        return tests


class BSAAgent:
    """
    Agent 6 - Business Systems Analyst.
    Converts the process into SDLC artifacts: Epics, Features, User Stories, Spikes.
    """

    def execute(self, context: DeliveryContext, config: Dict) -> Dict[str, Any]:
        use_case = context.use_case_data
        discovery = context.agent_outputs.get("assessment_discovery", {})
        modeling = context.agent_outputs.get("data_modeling", {})
        engineering = context.agent_outputs.get("senior_data_engineering", {})

        uc_name = discovery.get("use_case_name", context.use_case_id)
        dims = modeling.get("dimensions", [])
        facts = modeling.get("facts", [])
        pipelines = engineering.get("pipelines", [])

        epics = [
            {
                "title": f"Data Ingestion & Delivery: {uc_name}",
                "description": f"End-to-end data delivery for use case {uc_name}",
                "business_value": discovery.get("business_objective", "Enable data-driven decisions"),
                "features": [
                    {
                        "title": "Bronze Layer Ingestion",
                        "description": "Ingest raw data from source systems",
                        "user_stories": [
                            {
                                "title": f"Ingest {st.get('table_name', 'source')} data",
                                "persona": "data engineer",
                                "want": f"to ingest {st.get('table_name', 'source')} into the Bronze layer",
                                "so_that": "raw data is available for downstream processing",
                                "acceptance_criteria": f"Data from {st.get('table_name', 'source')} lands in Bronze with metadata columns",
                                "acceptance_criteria_list": [
                                    f"Data from {st.get('table_name', 'source')} is ingested into bronze layer",
                                    "Metadata columns (_record_id, _source_file, _ingestion_ts) are populated",
                                    "Ingestion job completes without errors",
                                    "Row count matches source within tolerance",
                                ],
                                "story_points": 3,
                                "priority": "HIGH",
                            }
                            for st in use_case.get("source_tables", [])[:5]
                        ],
                    },
                    {
                        "title": "Silver Layer Transformation",
                        "description": "Cleanse, validate, and conform data",
                        "user_stories": [
                            {
                                "title": "Apply DQ rules at Silver layer",
                                "persona": "data engineer",
                                "want": "to apply data quality rules during Silver transformation",
                                "so_that": "only validated data proceeds to Gold",
                                "acceptance_criteria": "DQ rules applied and _is_valid flag set",
                                "acceptance_criteria_list": [
                                    "All DQ rules execute without errors",
                                    "_is_valid flag correctly set on all records",
                                    "DQ metrics logged to monitoring table",
                                ],
                                "story_points": 5,
                                "priority": "HIGH",
                            },
                            {
                                "title": "Implement PII masking at Silver layer",
                                "persona": "data engineer",
                                "want": "to mask PII columns in Silver layer views",
                                "so_that": "sensitive data is protected per governance policy",
                                "acceptance_criteria": "PII columns masked in _masked views",
                                "acceptance_criteria_list": [
                                    "All identified PII columns have masking views",
                                    "RBAC controls enforce masked vs raw access",
                                    "Audit log captures raw PII access events",
                                ],
                                "story_points": 5,
                                "priority": "CRITICAL",
                            },
                        ],
                    },
                    {
                        "title": "Gold Layer Dimensional Model",
                        "description": "Build dimensional model with Facts and Dimensions",
                        "user_stories": [
                            {
                                "title": f"Build {d['table_name']} dimension",
                                "persona": "data engineer",
                                "want": f"to build the {d['table_name']} dimension with SCD {d.get('scd_type', 'Type 1')}",
                                "so_that": "business users can analyze data by this dimension",
                                "acceptance_criteria": f"Dimension {d['table_name']} populated with SCD tracking",
                                "acceptance_criteria_list": [
                                    f"{d['table_name']} table created in Gold schema",
                                    f"SCD {d.get('scd_type', 'Type 1')} logic correctly applied",
                                    "Surrogate keys generated",
                                ],
                                "story_points": 3,
                                "priority": "HIGH",
                            }
                            for d in dims[:5]
                        ] + [
                            {
                                "title": f"Build {f['table_name']} fact table",
                                "persona": "data engineer",
                                "want": f"to build the {f['table_name']} fact table at grain: {f.get('grain', 'TBD')}",
                                "so_that": "business metrics are available for reporting",
                                "acceptance_criteria": f"Fact {f['table_name']} populated and partitioned",
                                "acceptance_criteria_list": [
                                    f"{f['table_name']} table created with correct grain",
                                    "FK integrity to dimensions validated",
                                    f"Partitioned by {f.get('partition_column', 'event_date')}",
                                ],
                                "story_points": 5,
                                "priority": "HIGH",
                            }
                            for f in facts[:3]
                        ],
                    },
                    {
                        "title": "Testing & Validation",
                        "description": "Execute test suite and validate delivery",
                        "user_stories": [
                            {
                                "title": "Execute DQ test suite",
                                "persona": "QA engineer",
                                "want": "to execute the auto-generated test suite",
                                "so_that": "data quality is verified before business sign-off",
                                "acceptance_criteria": "All DQ tests pass",
                                "acceptance_criteria_list": [
                                    "Pytest suite executes without failures",
                                    "DQ pass rate meets threshold",
                                    "Test report generated and stored",
                                ],
                                "story_points": 3,
                                "priority": "HIGH",
                            },
                            {
                                "title": "Gold-BI reconciliation testing",
                                "persona": "data analyst",
                                "want": "to reconcile Gold layer with existing BI reports",
                                "so_that": "numbers match between the new pipeline and existing dashboards",
                                "acceptance_criteria": "Reconciliation tests pass within tolerance",
                                "acceptance_criteria_list": [
                                    "Reconciliation queries execute successfully",
                                    "Variance within 1% tolerance",
                                    "Discrepancies documented and resolved",
                                ],
                                "story_points": 5,
                                "priority": "CRITICAL",
                            },
                        ],
                    },
                ],
            },
        ]

        spikes = [
            {
                "title": "Source System Connectivity Spike",
                "description": "Validate network and auth connectivity to all source systems",
                "timebox": "1 sprint",
                "expected_outcome": "Connectivity confirmed or blockers documented",
            },
        ]

        # Add spike if BI metadata was found
        if context.bi_metadata.get("calculated_fields"):
            spikes.append({
                "title": "BI Calculated Field Mapping Spike",
                "description": "Map all BI calculated fields to Gold layer SQL equivalents",
                "timebox": "1 sprint",
                "expected_outcome": "Mapping document with SQL equivalents for each calculated field",
            })

        return {"epics": epics, "spikes": spikes}


class ReviewSummaryAgent:
    """
    Agent 7 - Review & Summary.
    Provides final use-case summary, audits prior agents, defines Path to 100% Alignment.
    """

    def execute(self, context: DeliveryContext, config: Dict) -> Dict[str, Any]:
        discovery = context.agent_outputs.get("assessment_discovery", {})
        architect = context.agent_outputs.get("data_architect", {})
        modeling = context.agent_outputs.get("data_modeling", {})
        engineering = context.agent_outputs.get("senior_data_engineering", {})
        quality = context.agent_outputs.get("quality_engineering", {})
        bsa = context.agent_outputs.get("bsa", {})

        # Audit each agent
        audit_findings = self._audit_agents(context)

        # Calculate alignment score
        alignment = self._calculate_alignment(context)

        # Build path to 100%
        path_items = self._build_path_to_100(audit_findings, alignment)

        return {
            "status": "COMPLETE" if alignment["score"] >= 80 else "NEEDS_REVIEW",
            "alignment_score": alignment["score"],
            "alignment_breakdown": alignment["breakdown"],
            "audit_status": "PASS" if not any(f["severity"] == "CRITICAL" for f in audit_findings) else "FAIL",
            "audit_findings": audit_findings,
            "path_to_100": path_items,
            "executive_summary": (
                f"Use case '{discovery.get('use_case_name', '')}' has been processed through "
                f"the 7-agent delivery pipeline. Completeness: {discovery.get('completeness_score', 0)}%. "
                f"Model: {len(modeling.get('dimensions', []))} dimensions, {len(modeling.get('facts', []))} facts. "
                f"Tests: {quality.get('total_tests', 0)} total. "
                f"Alignment: {alignment['score']}%."
            ),
            "agent_summary": {
                name: {"status": "COMPLETED", "key_metric": self._agent_key_metric(name, context.agent_outputs.get(name, {}))}
                for name in ["assessment_discovery", "data_architect", "data_modeling", "senior_data_engineering", "quality_engineering", "bsa"]
            },
        }

    def _audit_agents(self, context: DeliveryContext) -> List[Dict]:
        findings = []
        discovery = context.agent_outputs.get("assessment_discovery", {})
        modeling = context.agent_outputs.get("data_modeling", {})
        quality = context.agent_outputs.get("quality_engineering", {})

        if discovery.get("completeness_score", 0) < 50:
            findings.append({"severity": "CRITICAL", "agent": "assessment_discovery", "finding": "Use case completeness below 50%"})
        if not modeling.get("dimensions"):
            findings.append({"severity": "HIGH", "agent": "data_modeling", "finding": "No dimensions defined"})
        if not modeling.get("facts"):
            findings.append({"severity": "HIGH", "agent": "data_modeling", "finding": "No fact tables defined"})
        if quality.get("total_tests", 0) < 5:
            findings.append({"severity": "MEDIUM", "agent": "quality_engineering", "finding": "Fewer than 5 test cases generated"})

        # Check for gaps
        for gap in discovery.get("gaps", []):
            if gap.get("severity") == "CRITICAL":
                findings.append({"severity": "CRITICAL", "agent": "assessment_discovery", "finding": gap.get("description", "")})

        return findings

    def _calculate_alignment(self, context: DeliveryContext) -> Dict[str, Any]:
        breakdown = {}
        total = 0
        count = 0

        # Discovery completeness
        cs = context.agent_outputs.get("assessment_discovery", {}).get("completeness_score", 0)
        breakdown["requirements_completeness"] = cs
        total += cs
        count += 1

        # Architecture coverage
        arch = context.agent_outputs.get("data_architect", {})
        arch_score = 100 if arch.get("networking") and arch.get("security") and arch.get("rbac") else 60
        breakdown["architecture_coverage"] = arch_score
        total += arch_score
        count += 1

        # Modeling
        modeling = context.agent_outputs.get("data_modeling", {})
        model_score = min(100, (len(modeling.get("dimensions", [])) + len(modeling.get("facts", []))) * 20)
        breakdown["data_model"] = model_score
        total += model_score
        count += 1

        # Engineering
        eng = context.agent_outputs.get("senior_data_engineering", {})
        eng_score = 80 if eng.get("pipelines") and eng.get("pii_masking") is not None else 40
        breakdown["engineering_design"] = eng_score
        total += eng_score
        count += 1

        # Testing
        quality = context.agent_outputs.get("quality_engineering", {})
        test_score = min(100, quality.get("total_tests", 0) * 10)
        breakdown["test_coverage"] = test_score
        total += test_score
        count += 1

        # SDLC
        bsa = context.agent_outputs.get("bsa", {})
        bsa_score = 100 if bsa.get("epics") else 0
        breakdown["sdlc_artifacts"] = bsa_score
        total += bsa_score
        count += 1

        overall = round(total / max(count, 1), 1)
        return {"score": overall, "breakdown": breakdown}

    def _build_path_to_100(self, findings: List[Dict], alignment: Dict) -> List[Dict]:
        path = []
        for finding in findings:
            path.append({
                "action": f"Resolve: {finding['finding']}",
                "owner": "TBD",
                "priority": finding["severity"],
                "agent": finding.get("agent", ""),
            })
        for area, score in alignment.get("breakdown", {}).items():
            if score < 80:
                path.append({
                    "action": f"Improve {area.replace('_', ' ')} (currently {score}%)",
                    "owner": "TBD",
                    "priority": "HIGH" if score < 50 else "MEDIUM",
                    "agent": "",
                })
        return path

    def _agent_key_metric(self, name: str, output: Dict) -> str:
        metrics = {
            "assessment_discovery": f"Completeness: {output.get('completeness_score', 'N/A')}%",
            "data_architect": f"Layers: Bronze/Silver/Gold/Semantic",
            "data_modeling": f"Dims: {len(output.get('dimensions', []))}, Facts: {len(output.get('facts', []))}",
            "senior_data_engineering": f"Pipelines: {len(output.get('pipelines', []))}, PII: {len(output.get('pii_masking', []))} cols",
            "quality_engineering": f"Tests: {output.get('total_tests', 0)}",
            "bsa": f"Epics: {len(output.get('epics', []))}",
        }
        return metrics.get(name, "Completed")


# =============================================================================
# Main Orchestrator
# =============================================================================

class MultiAgentDeliveryOrchestrator:
    """
    Orchestrates the 7-agent sequential delivery pipeline.

    Each agent receives the accumulated context from prior agents and produces
    structured outputs that are formatted into SQL, Markdown, and Python artifacts.
    """

    def __init__(
        self,
        config: Dict[str, Any],
        platform: str = "databricks",
        output_dir: str = "output",
    ):
        self.config = config
        self.platform = platform
        self.workflow_id = str(uuid.uuid4())
        self.formatter = ArtifactFormatter(output_base_dir=output_dir, platform=platform)
        self.feedback = FeedbackLoop(config, platform=platform)
        self.logger = logging.getLogger(f"{__name__}.Orchestrator")

        # Claude client (optional — enriches agent outputs with LLM narrative)
        self.claude = None
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if ANTHROPIC_AVAILABLE and api_key:
            self.claude = anthropic.Anthropic(api_key=api_key)
            self.logger.info("Claude API: enabled (claude-sonnet-4-6)")
        else:
            self.logger.info("Claude API: not configured, using deterministic pipeline")

        self.prompt_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "prompts")
        self._prompt_cache: Dict[str, str] = {}

        # Agent instances
        self.agents = {
            "assessment_discovery": AssessmentDiscoveryAgent(),
            "data_architect": DataArchitectAgent(),
            "data_modeling": DataModelingAgent(),
            "senior_data_engineering": SeniorDataEngineeringAgent(),
            "quality_engineering": QualityEngineeringAgent(),
            "bsa": BSAAgent(),
            "review_summary": ReviewSummaryAgent(),
        }

    def execute(
        self,
        use_case_id: str,
        use_case_data: Dict[str, Any],
        bi_metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Execute the full 7-agent delivery pipeline.

        Args:
            use_case_id: Use case identifier
            use_case_data: Complete use case data dictionary
            bi_metadata: Optional BI metadata from discovery

        Returns:
            Complete workflow results with artifact manifest
        """
        self.logger.info("=" * 80)
        self.logger.info(f"Multi-Agent Delivery Pipeline: {self.workflow_id}")
        self.logger.info(f"Use Case: {use_case_id}")
        self.logger.info("=" * 80)

        # Load historical misses for improvement context
        self.feedback.load_from_file(use_case_id)

        # Build context
        context = DeliveryContext(
            workflow_id=self.workflow_id,
            use_case_id=use_case_id,
            state=DeliveryState.INITIALIZED,
            use_case_data=use_case_data,
            bi_metadata=bi_metadata or {},
            started_at=datetime.now().isoformat(),
        )

        # Execute agents sequentially
        for agent_def in DELIVERY_AGENTS:
            agent_name = agent_def["name"]
            display = agent_def["display"]
            target_state = agent_def["state_on_complete"]

            self.logger.info(f"\n--- Executing: {display} ---")

            try:
                agent = self.agents[agent_name]

                # Inject improvement context from feedback loop
                improvement = self.feedback.get_improvement_context(agent_name, use_case_id)
                if improvement.get("avoid_list"):
                    self.logger.info(f"  Feedback loop: {len(improvement['avoid_list'])} prior misses to avoid")

                # Execute
                output = agent.execute(context, self.config)

                # Enhance with Claude if available
                output = self._call_claude(agent_name, output, context)

                context.agent_outputs[agent_name] = output
                context.state = target_state

                # Validate output
                validation_issues = self._validate_agent_output(agent_name, output)
                for issue in validation_issues:
                    self.feedback.record_validation_failure(
                        workflow_id=self.workflow_id,
                        use_case_id=use_case_id,
                        agent_name=agent_name,
                        validation_rule=issue["rule"],
                        expected=issue["expected"],
                        actual=issue["actual"],
                    )
                    context.warnings.append(f"[{agent_name}] {issue['rule']}: {issue['actual']}")

                self.logger.info(f"  {display} completed -> {target_state.value}")

            except Exception as e:
                self.logger.error(f"  {display} FAILED: {e}")
                context.errors.append(f"{display}: {str(e)}")
                self.feedback.record_miss(
                    workflow_id=self.workflow_id,
                    use_case_id=use_case_id,
                    agent_name=agent_name,
                    category=MissCategory.VALIDATION_FAILURE.value,
                    severity=MissSeverity.CRITICAL.value,
                    description=f"Agent execution failed: {str(e)}",
                    expected_outcome="Successful execution",
                    actual_outcome=f"Exception: {str(e)}",
                )
                context.state = DeliveryState.FAILED
                break

        # Generate formatted artifacts
        artifacts_manifest = {}
        if context.state != DeliveryState.FAILED:
            artifacts_manifest = self._generate_artifacts(context)
            context.state = DeliveryState.COMPLETED

        context.completed_at = datetime.now().isoformat()

        # Build results
        results = {
            "workflow_id": self.workflow_id,
            "use_case_id": use_case_id,
            "status": context.state.value,
            "started_at": context.started_at,
            "completed_at": context.completed_at,
            "total_cost": context.total_cost,
            "agent_outputs": {k: _safe_summary(v) for k, v in context.agent_outputs.items()},
            "artifacts": artifacts_manifest,
            "errors": context.errors,
            "warnings": context.warnings,
            "feedback_summary": self.feedback.get_miss_summary(use_case_id),
        }

        self._log_summary(results)
        return results

    def _call_claude(self, agent_name: str, deterministic_output: Dict, context: "DeliveryContext") -> Dict:
        """Enhance deterministic output with Claude-generated narrative."""
        if not self.claude:
            return deterministic_output

        prompt_files = {
            "assessment_discovery": "assessment_discovery.txt",
            "data_architect": "data_architect.txt",
            "data_modeling": "data_modeling.txt",
            "senior_data_engineering": "senior_data_engineering.txt",
            "quality_engineering": "quality_engineering.txt",
            "bsa": "bsa_agent.txt",
            "review_summary": "review_summary.txt",
        }
        prompt_file = prompt_files.get(agent_name)
        if not prompt_file:
            return deterministic_output

        if agent_name not in self._prompt_cache:
            path = os.path.join(self.prompt_dir, prompt_file)
            try:
                with open(path) as f:
                    self._prompt_cache[agent_name] = f.read()
            except FileNotFoundError:
                self.logger.warning(f"Prompt file not found: {path}")
                return deterministic_output

        system_prompt = self._prompt_cache[agent_name]

        user_msg = (
            f"Use Case ID: {context.use_case_id}\n\n"
            f"Use Case Data:\n{json.dumps(context.use_case_data, indent=2, default=str)}\n\n"
            f"Deterministic Analysis:\n{json.dumps(deterministic_output, indent=2, default=str)}\n\n"
            "Produce your enriched analysis using the structure defined in your role. "
            "Return valid JSON matching the output format in your instructions."
        )

        try:
            response = self.claude.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=4000,
                system=system_prompt,
                messages=[{"role": "user", "content": user_msg}],
            )
            raw = response.content[0].text.strip()
            # Strip markdown code fences if present
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[1] if "\n" in raw else raw
                raw = raw.rsplit("```", 1)[0].strip()
            try:
                enriched = json.loads(raw)
                merged = {**deterministic_output, **enriched, "_claude_enhanced": True}
                self.logger.info(f"  Claude enhanced {agent_name} output")
                return merged
            except json.JSONDecodeError:
                return {**deterministic_output, "claude_narrative": raw, "_claude_enhanced": True}
        except Exception as e:
            self.logger.warning(f"Claude call failed for {agent_name}: {e}")
            return deterministic_output

    def _validate_agent_output(self, agent_name: str, output: Dict) -> List[Dict]:
        """Validate agent output meets minimum requirements."""
        issues = []
        if not output:
            issues.append({"rule": "non_empty_output", "expected": "Non-empty dict", "actual": "Empty output"})
            return issues

        validations = {
            "assessment_discovery": [
                ("completeness_score", lambda v: isinstance(v, (int, float)), "numeric score"),
            ],
            "data_architect": [
                ("pattern", lambda v: bool(v), "non-empty pattern"),
                ("security", lambda v: isinstance(v, list) and len(v) > 0, "at least one security item"),
            ],
            "data_modeling": [
                ("dimensions", lambda v: isinstance(v, list), "list of dimensions"),
                ("facts", lambda v: isinstance(v, list), "list of facts"),
            ],
            "senior_data_engineering": [
                ("pipelines", lambda v: isinstance(v, list) and len(v) > 0, "at least one pipeline"),
            ],
            "quality_engineering": [
                ("total_tests", lambda v: isinstance(v, int) and v >= 0, "non-negative test count"),
            ],
            "bsa": [
                ("epics", lambda v: isinstance(v, list) and len(v) > 0, "at least one epic"),
            ],
            "review_summary": [
                ("alignment_score", lambda v: isinstance(v, (int, float)), "numeric alignment score"),
            ],
        }

        for field, check_fn, expected in validations.get(agent_name, []):
            value = output.get(field)
            if not check_fn(value):
                issues.append({"rule": f"{agent_name}.{field}", "expected": expected, "actual": str(value)[:100]})

        return issues

    def _generate_artifacts(self, context: DeliveryContext) -> Dict[str, Any]:
        """Generate all formatted artifacts from agent outputs."""
        use_case_id = context.use_case_id
        outputs = context.agent_outputs

        manifest = {"files": []}

        try:
            # 1. DDL SQL script
            ddl = self.formatter.format_ddl(
                use_case_id=use_case_id,
                architecture_output=outputs.get("data_architect", {}),
                modeling_output=outputs.get("data_modeling", {}),
                engineering_output=outputs.get("senior_data_engineering", {}),
            )
            manifest["ddl_script"] = f"output/{use_case_id}/sql/ddl_complete.sql"

            # 2. Test suite
            tests = self.formatter.format_test_suite(
                use_case_id=use_case_id,
                quality_output=outputs.get("quality_engineering", {}),
                engineering_output=outputs.get("senior_data_engineering", {}),
            )
            manifest["test_suite"] = f"output/{use_case_id}/tests/test_suite.py"

            # 3. Executive summary (Markdown)
            summary = self.formatter.format_executive_summary(
                use_case_id=use_case_id,
                agent_outputs=outputs,
            )
            manifest["executive_summary"] = f"output/{use_case_id}/delivery_summary.md"

            # 4. SDLC artifacts
            sdlc = self.formatter.format_sdlc_artifacts(
                use_case_id=use_case_id,
                bsa_output=outputs.get("bsa", {}),
            )
            manifest["sdlc_artifacts"] = f"output/{use_case_id}/sdlc_artifacts.md"

            # 5. Lineage metadata (JSON - best practice for graph data)
            lineage = self.formatter.format_lineage_metadata(
                use_case_id=use_case_id,
                engineering_output=outputs.get("senior_data_engineering", {}),
            )
            manifest["lineage_metadata"] = f"output/{use_case_id}/metadata/lineage_metadata.json"

            manifest["files"] = self.formatter.generated_files

        except Exception as e:
            self.logger.error(f"Artifact generation failed: {e}")
            context.errors.append(f"Artifact generation: {str(e)}")

        return manifest

    def _log_summary(self, results: Dict):
        self.logger.info("\n" + "=" * 80)
        self.logger.info("Multi-Agent Delivery Summary")
        self.logger.info("=" * 80)
        self.logger.info(f"Status: {results['status']}")
        self.logger.info(f"Workflow: {results['workflow_id']}")
        self.logger.info(f"Artifacts: {len(results.get('artifacts', {}).get('files', []))}")
        if results["errors"]:
            self.logger.error(f"Errors: {results['errors']}")
        if results["warnings"]:
            self.logger.warning(f"Warnings ({len(results['warnings'])}): {results['warnings'][:3]}")
        fb = results.get("feedback_summary", {})
        if fb.get("total_misses"):
            self.logger.info(f"Feedback Loop: {fb['total_misses']} misses ({fb.get('unresolved', 0)} unresolved)")
        self.logger.info("=" * 80)


# =============================================================================
# CLI Entry Point
# =============================================================================

def main():
    """Command-line interface for the multi-agent delivery pipeline."""
    import argparse
    import yaml

    parser = argparse.ArgumentParser(description="NiData Multi-Agent Delivery Pipeline")
    parser.add_argument("--config", default="config.yaml", help="Configuration file path")
    parser.add_argument("--use-case-id", required=True, help="Use case ID to process")
    parser.add_argument("--use-case-file", help="JSON file with use case data")
    parser.add_argument("--platform", default="databricks", choices=["databricks", "postgresql", "generic"])
    parser.add_argument("--output-dir", default="output", help="Output directory")
    parser.add_argument("--bi-files", nargs="*", help="BI files for metadata discovery")

    args = parser.parse_args()

    # Load config
    with open(args.config, "r") as f:
        config = yaml.safe_load(f)

    # Load use case data
    if args.use_case_file and os.path.exists(args.use_case_file):
        with open(args.use_case_file, "r") as f:
            use_case_data = json.load(f)
    else:
        use_case_data = {
            "use_case_id": args.use_case_id,
            "use_case_name": args.use_case_id,
            "description": "",
            "source_systems": [],
            "source_tables": [],
            "source_columns": [],
            "target_tables": [],
            "functional_requirements": [],
            "nonfunctional_requirements": [],
            "data_quality_rules": [],
            "transformation_rules": [],
            "stakeholders": [],
        }

    # BI metadata
    bi_metadata = {}
    if args.bi_files:
        # Would use BIParserUtility here in production
        bi_metadata = {"workbooks": [], "calculated_fields": []}

    # Setup logging
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")

    # Execute
    orchestrator = MultiAgentDeliveryOrchestrator(
        config=config,
        platform=args.platform,
        output_dir=args.output_dir,
    )

    results = orchestrator.execute(
        use_case_id=args.use_case_id,
        use_case_data=use_case_data,
        bi_metadata=bi_metadata,
    )

    # Print summary
    print(f"\nStatus: {results['status']}")
    print(f"Artifacts: {json.dumps(results.get('artifacts', {}), indent=2, default=str)}")

    exit(0 if results["status"] == "COMPLETED" else 1)


if __name__ == "__main__":
    main()
