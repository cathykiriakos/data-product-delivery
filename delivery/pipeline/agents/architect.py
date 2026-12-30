"""Data architect: layers, security and requirements.

Moved unchanged from docker/app/multi_agent_delivery.py in slice U3."""

from typing import Any

from delivery.pipeline.intake_rows import column_specs, table_name
from delivery.pipeline.state import PipelineState


class DataArchitectAgent:
    """
    Agent 2 - Data Architect.
    Generates a full architectural design: Source to Semantic.
    Includes Networking, Security, RBAC, sensitive-data strategy, NFRs.
    """

    def execute(self, context: PipelineState, config: dict) -> dict[str, Any]:
        use_case = context.use_case_data
        discovery = context.agent_outputs.get("assessment_discovery", {})
        source_tables = use_case.get("source_tables", [])
        target_tables = use_case.get("target_tables", [])

        return {
            "use_case_name": discovery.get("use_case_name", context.use_case_id),
            "pattern": "Medallion Architecture (Bronze / Silver / Gold / Semantic)",
            "bronze_tables": [
                {
                    "table_name": f"{table_name(t)}_raw",
                    "columns": column_specs(use_case, t),
                    "source_system": str(t.get("system_id") or t.get("source_system_id") or ""),
                }
                for t in source_tables
            ],
            "silver_tables": [
                {"table_name": f"{table_name(t)}_cleaned", "columns": column_specs(use_case, t)}
                for t in source_tables
            ],
            "gold_tables": [t.get("table_name", "unknown") for t in target_tables],
            "networking": [
                {"name": "Private Link", "description": "Use Azure Private Link / AWS PrivateLink for source connectivity"},
                {"name": "Network Isolation", "description": "Database and compute in a private network or VNet/VPC"},
                {"name": "IP Allowlisting", "description": "Restrict access to known CIDR ranges"},
            ],
            "security": [
                {"name": "Encryption at Rest", "description": "AES-256 encryption for all stored data"},
                {"name": "Encryption in Transit", "description": "TLS 1.2+ for all data movement"},
                {"name": "Catalog Governance", "description": "Centralized access control in the platform catalog (Unity Catalog or PostgreSQL roles)"},
                {"name": "Secret Management", "description": "Platform secret store (Databricks secret scope, cloud key vault, or environment secrets)"},
            ],
            "rbac": [
                {"name": "data_engineer", "description": "Read/write Bronze & Silver, read Gold"},
                {"name": "data_analyst", "description": "Read Silver & Gold (masked views)"},
                {"name": "business_user", "description": "Read Gold semantic views only"},
                {"name": "privileged_user", "description": "Read unmasked sensitive columns, with access logged"},
                {"name": "admin", "description": "Full access, logged"},
            ],
            "sensitive_data_strategy": {
                "detection": "Column-name suggestions at intake, confirmed by the data owner",
                "masking": "Column-level masking views per access role",
                "governance": "Catalog tags on flagged columns",
                "access_logging": "Access to unmasked columns is logged",
            },
            "nfrs": [
                {"name": "Latency", "description": f"Bronze ingestion within {self._get_nfr(use_case, 'latency', '15 minutes')} of source availability"},
                {"name": "Throughput", "description": f"Support {self._get_nfr(use_case, 'throughput', '1M rows/hour')} throughput"},
                {"name": "Availability", "description": f"{self._get_nfr(use_case, 'availability', '99.5%')} pipeline uptime SLA"},
                {"name": "Recovery", "description": f"RPO: {self._get_nfr(use_case, 'rpo', '1 hour')}, RTO: {self._get_nfr(use_case, 'rto', '4 hours')}"},
                {"name": "Data Retention", "description": f"{self._get_nfr(use_case, 'retention', 'the project period')}, per the data management plan"},
                {"name": "Scalability", "description": "Compute that scales with load (serverless SQL or horizontally scaled PostgreSQL)"},
            ],
        }

    def _get_nfr(self, use_case: dict, key: str, default: str) -> str:
        for nfr in use_case.get("nonfunctional_requirements", []):
            desc = nfr.get("requirement_description", nfr.get("description", "")).lower()
            if key in desc:
                return nfr.get("target_value", default)
        return default
