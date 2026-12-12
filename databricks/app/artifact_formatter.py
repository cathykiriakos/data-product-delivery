"""
NiData Artifact Formatter
=========================

Transforms agent outputs from raw JSON into actionable, user-centric formats:
- SQL DDL scripts ready for execution
- Executable pytest-based test suites
- Human-readable Markdown summaries (Streamlit-ready)
- SDLC artifacts (Epics, Features, User Stories)

Output is written to a structured /output/{use_case_id}/ directory.
"""

import json
import os
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class ArtifactFormatter:
    """
    Formats agent outputs into actionable deliverables.

    Supported output types:
    - SQL (.sql)   - DDL and DML scripts
    - Python (.py) - Pytest test suites
    - Markdown (.md) - Human-readable summaries
    - JSON (.json) - Structured metadata (where JSON is best practice)
    """

    def __init__(self, output_base_dir: str = "output", platform: str = "databricks"):
        self.output_base_dir = output_base_dir
        self.platform = platform
        self.generated_files: List[Dict[str, str]] = []

    def get_output_dir(self, use_case_id: str) -> str:
        """Get or create the output directory for a use case."""
        output_dir = os.path.join(self.output_base_dir, use_case_id)
        os.makedirs(output_dir, exist_ok=True)
        return output_dir

    def write_artifact(
        self,
        use_case_id: str,
        filename: str,
        content: str,
        subfolder: Optional[str] = None,
    ) -> str:
        """Write an artifact file and track it."""
        output_dir = self.get_output_dir(use_case_id)
        if subfolder:
            output_dir = os.path.join(output_dir, subfolder)
            os.makedirs(output_dir, exist_ok=True)
        filepath = os.path.join(output_dir, filename)
        with open(filepath, "w") as f:
            f.write(content)
        self.generated_files.append({"filename": filename, "path": filepath, "type": Path(filename).suffix})
        logger.info(f"Artifact written: {filepath}")
        return filepath

    # -------------------------------------------------------------------------
    # DDL Formatting
    # -------------------------------------------------------------------------

    def format_ddl(
        self,
        use_case_id: str,
        architecture_output: Dict[str, Any],
        modeling_output: Dict[str, Any],
        engineering_output: Dict[str, Any],
        catalog: str = "nidata_dev",
    ) -> str:
        """Generate a complete, executable DDL SQL script from agent outputs."""
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        use_case_name = architecture_output.get("use_case_name", use_case_id)
        is_databricks = self.platform == "databricks"

        lines: List[str] = []
        lines.append(f"-- ==========================================================================")
        lines.append(f"-- DDL Script: {use_case_name}")
        lines.append(f"-- Use Case ID: {use_case_id}")
        lines.append(f"-- Generated: {ts}")
        lines.append(f"-- Platform: {self.platform.upper()}")
        lines.append(f"-- ==========================================================================")
        lines.append("")

        # Schemas
        for layer in ["bronze", "silver", "gold", "semantic"]:
            if is_databricks:
                lines.append(f"CREATE SCHEMA IF NOT EXISTS {catalog}.{layer};")
            else:
                lines.append(f"CREATE SCHEMA IF NOT EXISTS {layer};")
        lines.append("")

        # Bronze tables from architecture
        lines.append("-- " + "=" * 72)
        lines.append("-- BRONZE LAYER - Raw Ingestion")
        lines.append("-- " + "=" * 72)
        for tbl in architecture_output.get("bronze_tables", []):
            tname = tbl.get("table_name", "unknown")
            fqn = f"{catalog}.bronze.{tname}" if is_databricks else f"bronze.{tname}"
            cols = tbl.get("columns", [])
            col_lines = self._format_columns(cols, is_databricks)
            # Add metadata columns
            meta = self._bronze_meta_columns(is_databricks)
            all_cols = meta + col_lines
            lines.append(f"CREATE TABLE IF NOT EXISTS {fqn} (")
            lines.append(",\n".join(f"    {c}" for c in all_cols))
            lines.append(")")
            if is_databricks:
                lines.append("USING DELTA")
                lines.append("TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true');")
            else:
                lines.append(";")
            lines.append("")

        # Silver tables
        lines.append("-- " + "=" * 72)
        lines.append("-- SILVER LAYER - Cleansed & Conformed")
        lines.append("-- " + "=" * 72)
        for tbl in architecture_output.get("silver_tables", []):
            tname = tbl.get("table_name", "unknown")
            fqn = f"{catalog}.silver.{tname}" if is_databricks else f"silver.{tname}"
            cols = tbl.get("columns", [])
            col_lines = self._format_columns(cols, is_databricks)
            meta = self._silver_meta_columns(is_databricks)
            all_cols = meta + col_lines
            lines.append(f"CREATE TABLE IF NOT EXISTS {fqn} (")
            lines.append(",\n".join(f"    {c}" for c in all_cols))
            lines.append(")")
            if is_databricks:
                lines.append("USING DELTA")
                lines.append("TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true');")
            else:
                lines.append(";")
            lines.append("")

        # Gold layer - Dimensions and Facts from modeling agent
        lines.append("-- " + "=" * 72)
        lines.append("-- GOLD LAYER - Dimensional Model")
        lines.append("-- " + "=" * 72)
        for dim in modeling_output.get("dimensions", []):
            tname = dim.get("table_name", "unknown")
            fqn = f"{catalog}.gold.{tname}" if is_databricks else f"gold.{tname}"
            cols = dim.get("columns", [])
            col_lines = self._format_columns(cols, is_databricks)
            scd = dim.get("scd_type", "Type 1")
            lines.append(f"-- Dimension: {tname} (SCD {scd})")
            lines.append(f"CREATE TABLE IF NOT EXISTS {fqn} (")
            lines.append(",\n".join(f"    {c}" for c in col_lines))
            lines.append(")")
            if is_databricks:
                lines.append("USING DELTA;")
            else:
                lines.append(";")
            lines.append("")

        for fact in modeling_output.get("facts", []):
            tname = fact.get("table_name", "unknown")
            fqn = f"{catalog}.gold.{tname}" if is_databricks else f"gold.{tname}"
            cols = fact.get("columns", [])
            col_lines = self._format_columns(cols, is_databricks)
            grain = fact.get("grain", "N/A")
            lines.append(f"-- Fact: {tname} (Grain: {grain})")
            lines.append(f"CREATE TABLE IF NOT EXISTS {fqn} (")
            lines.append(",\n".join(f"    {c}" for c in col_lines))
            lines.append(")")
            if is_databricks:
                part_col = fact.get("partition_column", "event_date")
                lines.append(f"USING DELTA")
                lines.append(f"PARTITIONED BY ({part_col});")
            else:
                lines.append(";")
            lines.append("")

        # PII masking views from engineering agent
        pii_masks = engineering_output.get("pii_masking", [])
        if pii_masks:
            lines.append("-- " + "=" * 72)
            lines.append("-- PII MASKING VIEWS")
            lines.append("-- " + "=" * 72)
            for mask in pii_masks:
                lines.append(mask.get("view_sql", ""))
                lines.append("")

        # Semantic layer views
        semantic_views = engineering_output.get("semantic_views", [])
        if semantic_views:
            lines.append("-- " + "=" * 72)
            lines.append("-- SEMANTIC LAYER VIEWS")
            lines.append("-- " + "=" * 72)
            for view in semantic_views:
                lines.append(view.get("view_sql", ""))
                lines.append("")

        script = "\n".join(lines)
        filepath = self.write_artifact(use_case_id, "ddl_complete.sql", script, subfolder="sql")
        return script

    def _format_columns(self, columns: List[Dict], is_databricks: bool) -> List[str]:
        col_lines = []
        for col in columns:
            cname = col.get("name", "unknown")
            ctype = col.get("type", "STRING" if is_databricks else "VARCHAR(255)")
            nullable = col.get("nullable", True)
            comment = col.get("comment", "")
            line = f"{cname} {ctype}"
            if not nullable:
                line += " NOT NULL"
            if is_databricks and comment:
                line += f" COMMENT '{comment}'"
            col_lines.append(line)
        return col_lines

    def _bronze_meta_columns(self, is_databricks: bool) -> List[str]:
        if is_databricks:
            return [
                "_record_id STRING NOT NULL COMMENT 'Unique record ID'",
                "_source_file STRING COMMENT 'Source file path'",
                "_source_system STRING COMMENT 'Source system ID'",
                "_ingestion_ts TIMESTAMP COMMENT 'Ingestion timestamp'",
                "_batch_id STRING COMMENT 'Batch ID'",
            ]
        return [
            "_record_id VARCHAR(100) NOT NULL",
            "_source_file VARCHAR(500)",
            "_source_system VARCHAR(100)",
            "_ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
            "_batch_id VARCHAR(100)",
        ]

    def _silver_meta_columns(self, is_databricks: bool) -> List[str]:
        if is_databricks:
            return [
                "_silver_id STRING NOT NULL COMMENT 'Silver record ID'",
                "_bronze_id STRING COMMENT 'Source bronze ID'",
                "_processed_ts TIMESTAMP COMMENT 'Processing timestamp'",
                "_is_valid BOOLEAN COMMENT 'DQ validation flag'",
            ]
        return [
            "_silver_id VARCHAR(100) NOT NULL",
            "_bronze_id VARCHAR(100)",
            "_processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
            "_is_valid BOOLEAN DEFAULT TRUE",
        ]

    # -------------------------------------------------------------------------
    # Test Suite Formatting
    # -------------------------------------------------------------------------

    def format_test_suite(
        self,
        use_case_id: str,
        quality_output: Dict[str, Any],
        engineering_output: Dict[str, Any],
    ) -> str:
        """Generate an executable pytest test suite from quality and engineering outputs."""
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lines: List[str] = []
        lines.append('"""')
        lines.append(f"Auto-Generated Test Suite for Use Case: {use_case_id}")
        lines.append(f"Generated: {ts}")
        lines.append(f"Framework: pytest")
        lines.append('"""')
        lines.append("")
        lines.append("import pytest")
        lines.append("from datetime import datetime, date")
        lines.append("from decimal import Decimal")
        lines.append("")
        lines.append("")
        lines.append("# ---------------------------------------------------------------------------")
        lines.append("# Fixtures")
        lines.append("# ---------------------------------------------------------------------------")
        lines.append("")
        lines.append("@pytest.fixture")
        lines.append("def spark_session():")
        lines.append('    """Create or get a Spark session for testing."""')
        lines.append("    try:")
        lines.append("        from pyspark.sql import SparkSession")
        lines.append('        return SparkSession.builder.appName("test").getOrCreate()')
        lines.append("    except ImportError:")
        lines.append("        pytest.skip('PySpark not available')")
        lines.append("")
        lines.append("")

        # DQ validation tests
        dq_rules = quality_output.get("dq_rules", [])
        if dq_rules:
            lines.append("# ---------------------------------------------------------------------------")
            lines.append("# Data Quality Tests")
            lines.append("# ---------------------------------------------------------------------------")
            lines.append("")
            lines.append("class TestDataQuality:")
            lines.append(f'    """Data quality tests for {use_case_id}."""')
            lines.append("")
            for rule in dq_rules:
                test_name = self._sanitize_test_name(rule.get("rule_name", "unknown"))
                rule_sql = rule.get("rule_sql", rule.get("rule_definition", "SELECT 1"))
                severity = rule.get("severity", "MEDIUM")
                lines.append(f"    def test_{test_name}(self, spark_session):")
                lines.append(f'        """DQ Rule: {rule.get("rule_name", "")} [{severity}]"""')
                lines.append(f"        sql = '''{rule_sql}'''")
                lines.append(f"        result = spark_session.sql(sql)")
                lines.append(f"        violations = result.count()")
                lines.append(f'        assert violations == 0, (')
                lines.append(f'            f"DQ rule \\"{rule.get("rule_name", "")}\\": '
                             f'{{violations}} violations found"')
                lines.append(f'        )')
                lines.append("")

        # PII detection tests
        pii_columns = quality_output.get("pii_columns", [])
        if pii_columns:
            lines.append("")
            lines.append("# ---------------------------------------------------------------------------")
            lines.append("# PII Masking Tests")
            lines.append("# ---------------------------------------------------------------------------")
            lines.append("")
            lines.append("class TestPIIMasking:")
            lines.append(f'    """Verify PII columns are masked in Silver/Gold layers."""')
            lines.append("")
            for pii in pii_columns:
                col_name = pii.get("column_name", "unknown")
                table_name = pii.get("table_name", "unknown")
                test_name = self._sanitize_test_name(f"{table_name}_{col_name}_masked")
                lines.append(f"    def test_{test_name}(self, spark_session):")
                lines.append(f'        """Verify {col_name} is masked in silver view."""')
                lines.append(f"        sql = '''")
                lines.append(f"            SELECT {col_name}")
                lines.append(f"            FROM silver.{table_name}_masked")
                lines.append(f"            WHERE {col_name} NOT LIKE '%REDACTED%'")
                lines.append(f"              AND {col_name} NOT LIKE '%MASKED%'")
                lines.append(f"            LIMIT 1")
                lines.append(f"        '''")
                lines.append(f"        result = spark_session.sql(sql)")
                lines.append(f"        assert result.count() == 0, (")
                lines.append(f'            "Unmasked PII found in {table_name}.{col_name}"')
                lines.append(f"        )")
                lines.append("")

        # Reconciliation tests
        recon_tests = quality_output.get("reconciliation_tests", [])
        if recon_tests:
            lines.append("")
            lines.append("# ---------------------------------------------------------------------------")
            lines.append("# Gold Layer Reconciliation Tests")
            lines.append("# ---------------------------------------------------------------------------")
            lines.append("")
            lines.append("class TestGoldLayerReconciliation:")
            lines.append(f'    """Reconcile Gold layer with BI calculated fields."""')
            lines.append("")
            for test in recon_tests:
                test_name = self._sanitize_test_name(test.get("test_name", "unknown"))
                bi_field = test.get("bi_field_name", "")
                tolerance = test.get("tolerance", 0.01)
                validation_sql = test.get("validation_sql", "SELECT 1 AS test_result")
                lines.append(f"    def test_{test_name}(self, spark_session):")
                lines.append(f'        """Reconcile BI field: {bi_field}"""')
                lines.append(f"        sql = '''{validation_sql}'''")
                lines.append(f"        result = spark_session.sql(sql).collect()")
                lines.append(f"        if result:")
                lines.append(f"            row = result[0]")
                lines.append(f"            assert row['test_result'] == 'PASS', (")
                lines.append(f'                f"Reconciliation failed for {bi_field}: '
                             f'diff={{row.get(\'percentage_difference\', \'N/A\')}}%"')
                lines.append(f"            )")
                lines.append("")

        # Pipeline tests
        pipeline_tests = engineering_output.get("pipeline_tests", [])
        if pipeline_tests:
            lines.append("")
            lines.append("# ---------------------------------------------------------------------------")
            lines.append("# Pipeline Validation Tests")
            lines.append("# ---------------------------------------------------------------------------")
            lines.append("")
            lines.append("class TestPipelineValidation:")
            lines.append(f'    """Validate ETL pipeline transformations."""')
            lines.append("")
            for pt in pipeline_tests:
                test_name = self._sanitize_test_name(pt.get("name", "unknown"))
                lines.append(f"    def test_{test_name}(self, spark_session):")
                lines.append(f'        """{pt.get("description", "")}"""')
                lines.append(f"        sql = '''{pt.get('sql', 'SELECT 1')}'''")
                lines.append(f"        result = spark_session.sql(sql)")
                lines.append(f"        assert result.count() > 0")
                lines.append("")

        script = "\n".join(lines)
        filepath = self.write_artifact(use_case_id, "test_suite.py", script, subfolder="tests")
        return script

    def _sanitize_test_name(self, name: str) -> str:
        import re
        safe = re.sub(r"[^a-zA-Z0-9]", "_", name)
        safe = re.sub(r"_+", "_", safe).strip("_").lower()
        return safe[:80] or "unnamed"

    # -------------------------------------------------------------------------
    # Markdown Summary Formatting
    # -------------------------------------------------------------------------

    def format_executive_summary(
        self,
        use_case_id: str,
        agent_outputs: Dict[str, Dict[str, Any]],
    ) -> str:
        """Generate a comprehensive Markdown summary from all agent outputs."""
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        discovery = agent_outputs.get("assessment_discovery", {})
        architect = agent_outputs.get("data_architect", {})
        modeling = agent_outputs.get("data_modeling", {})
        engineering = agent_outputs.get("senior_data_engineering", {})
        quality = agent_outputs.get("quality_engineering", {})
        bsa = agent_outputs.get("bsa", {})
        review = agent_outputs.get("review_summary", {})

        md: List[str] = []
        md.append(f"# Use Case Delivery Summary: {discovery.get('use_case_name', use_case_id)}")
        md.append(f"")
        md.append(f"**Use Case ID:** {use_case_id}  ")
        md.append(f"**Generated:** {ts}  ")
        md.append(f"**Status:** {review.get('status', 'PENDING REVIEW')}  ")
        md.append(f"**Alignment Score:** {review.get('alignment_score', 'N/A')}%  ")
        md.append(f"")
        md.append(f"---")
        md.append(f"")

        # Assessment & Discovery
        md.append(f"## 1. Assessment & Discovery")
        md.append(f"")
        md.append(f"**Business Objective:** {discovery.get('business_objective', 'N/A')}  ")
        md.append(f"**Completeness Score:** {discovery.get('completeness_score', 'N/A')}%  ")
        md.append(f"**BI Platforms:** {', '.join(discovery.get('bi_platforms', ['N/A']))}  ")
        md.append(f"")
        gaps = discovery.get("gaps", [])
        if gaps:
            md.append(f"### Identified Gaps")
            for g in gaps:
                md.append(f"- **{g.get('severity', 'INFO')}**: {g.get('description', '')}")
            md.append(f"")

        # Architecture
        md.append(f"## 2. Data Architecture")
        md.append(f"")
        md.append(f"**Pattern:** {architect.get('pattern', 'Medallion (Bronze/Silver/Gold)')}  ")
        md.append(f"")
        for section in ["networking", "security", "rbac", "nfrs"]:
            items = architect.get(section, [])
            if items:
                md.append(f"### {section.replace('_', ' ').title()}")
                for item in items:
                    if isinstance(item, dict):
                        md.append(f"- **{item.get('name', '')}**: {item.get('description', '')}")
                    else:
                        md.append(f"- {item}")
                md.append(f"")

        # Modeling
        md.append(f"## 3. Data Model")
        md.append(f"")
        dims = modeling.get("dimensions", [])
        facts = modeling.get("facts", [])
        if dims:
            md.append(f"### Dimensions ({len(dims)})")
            md.append(f"| Table | SCD Type | Columns | Description |")
            md.append(f"|-------|----------|---------|-------------|")
            for d in dims:
                ncols = len(d.get("columns", []))
                md.append(f"| {d.get('table_name', '')} | {d.get('scd_type', 'Type 1')} | {ncols} | {d.get('description', '')} |")
            md.append(f"")
        if facts:
            md.append(f"### Facts ({len(facts)})")
            md.append(f"| Table | Grain | Measures | Partition |")
            md.append(f"|-------|-------|----------|-----------|")
            for f in facts:
                measures = len([c for c in f.get("columns", []) if c.get("is_measure")])
                md.append(f"| {f.get('table_name', '')} | {f.get('grain', '')} | {measures} | {f.get('partition_column', '')} |")
            md.append(f"")

        # Engineering
        md.append(f"## 4. Data Engineering Design")
        md.append(f"")
        pii = engineering.get("pii_masking", [])
        if pii:
            md.append(f"### PII Masking Strategy ({len(pii)} columns)")
            md.append(f"| Column | PII Type | Strategy | Access Level |")
            md.append(f"|--------|----------|----------|--------------|")
            for p in pii:
                md.append(f"| {p.get('column_name', '')} | {p.get('pii_type', '')} | {p.get('strategy', '')} | {p.get('access_level', '')} |")
            md.append(f"")
        pipelines = engineering.get("pipelines", [])
        if pipelines:
            md.append(f"### Pipeline Configurations ({len(pipelines)})")
            for p in pipelines:
                md.append(f"- **{p.get('name', '')}**: {p.get('description', '')} ({p.get('schedule', 'manual')})")
            md.append(f"")

        # Quality Engineering
        md.append(f"## 5. Quality Engineering")
        md.append(f"")
        md.append(f"**Total Test Cases:** {quality.get('total_tests', 0)}  ")
        md.append(f"**DQ Rules:** {quality.get('dq_rule_count', 0)}  ")
        md.append(f"**Reconciliation Tests:** {quality.get('recon_test_count', 0)}  ")
        md.append(f"")

        # BSA / SDLC
        md.append(f"## 6. SDLC Artifacts (BSA)")
        md.append(f"")
        epics = bsa.get("epics", [])
        for epic in epics:
            md.append(f"### Epic: {epic.get('title', '')}")
            md.append(f"")
            for feat in epic.get("features", []):
                md.append(f"#### Feature: {feat.get('title', '')}")
                stories = feat.get("user_stories", [])
                for story in stories:
                    md.append(f"- **Story**: {story.get('title', '')}  ")
                    md.append(f"  Acceptance: {story.get('acceptance_criteria', 'TBD')}  ")
                    md.append(f"  Points: {story.get('story_points', 'TBD')}  ")
                md.append(f"")
        spikes = bsa.get("spikes", [])
        if spikes:
            md.append(f"### Spikes")
            for spike in spikes:
                md.append(f"- **{spike.get('title', '')}**: {spike.get('description', '')}")
            md.append(f"")

        # Review & Path to 100%
        md.append(f"## 7. Review & Path to 100% Alignment")
        md.append(f"")
        md.append(f"**Overall Alignment:** {review.get('alignment_score', 'N/A')}%  ")
        md.append(f"**Audit Status:** {review.get('audit_status', 'PENDING')}  ")
        md.append(f"")
        audit_items = review.get("audit_findings", [])
        if audit_items:
            md.append(f"### Audit Findings")
            for item in audit_items:
                md.append(f"- [{item.get('severity', 'INFO')}] {item.get('finding', '')}")
            md.append(f"")
        path_items = review.get("path_to_100", [])
        if path_items:
            md.append(f"### Path to 100% Alignment")
            md.append(f"| # | Action Item | Owner | Priority |")
            md.append(f"|---|------------|-------|----------|")
            for i, item in enumerate(path_items, 1):
                md.append(f"| {i} | {item.get('action', '')} | {item.get('owner', 'TBD')} | {item.get('priority', 'MEDIUM')} |")
            md.append(f"")

        md.append(f"---")
        md.append(f"*Generated by NiData Multi-Agent Delivery Framework*")

        content = "\n".join(md)
        self.write_artifact(use_case_id, "delivery_summary.md", content)
        return content

    # -------------------------------------------------------------------------
    # SDLC Artifact Formatting
    # -------------------------------------------------------------------------

    def format_sdlc_artifacts(
        self,
        use_case_id: str,
        bsa_output: Dict[str, Any],
    ) -> str:
        """Format BSA output as structured SDLC Markdown artifacts."""
        md: List[str] = []
        md.append(f"# SDLC Artifacts: {use_case_id}")
        md.append(f"")
        md.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  ")
        md.append(f"**Methodology:** Agile / SAFe  ")
        md.append(f"")

        for epic in bsa_output.get("epics", []):
            md.append(f"## Epic: {epic.get('title', 'Untitled')}")
            md.append(f"")
            md.append(f"**Description:** {epic.get('description', '')}  ")
            md.append(f"**Business Value:** {epic.get('business_value', 'TBD')}  ")
            md.append(f"")
            for feat in epic.get("features", []):
                md.append(f"### Feature: {feat.get('title', '')}")
                md.append(f"")
                md.append(f"**Description:** {feat.get('description', '')}  ")
                md.append(f"")
                md.append(f"#### User Stories")
                md.append(f"")
                for story in feat.get("user_stories", []):
                    md.append(f"##### {story.get('title', '')}")
                    md.append(f"")
                    md.append(f"**As a** {story.get('persona', 'data consumer')},  ")
                    md.append(f"**I want** {story.get('want', 'TBD')},  ")
                    md.append(f"**So that** {story.get('so_that', 'TBD')}.  ")
                    md.append(f"")
                    md.append(f"**Acceptance Criteria:**")
                    for ac in story.get("acceptance_criteria_list", [story.get("acceptance_criteria", "TBD")]):
                        md.append(f"- [ ] {ac}")
                    md.append(f"")
                    md.append(f"**Story Points:** {story.get('story_points', 'TBD')}  ")
                    md.append(f"**Priority:** {story.get('priority', 'MEDIUM')}  ")
                    md.append(f"")

        spikes = bsa_output.get("spikes", [])
        if spikes:
            md.append(f"## Spikes / Research")
            md.append(f"")
            for spike in spikes:
                md.append(f"### {spike.get('title', '')}")
                md.append(f"")
                md.append(f"**Objective:** {spike.get('description', '')}  ")
                md.append(f"**Time-Box:** {spike.get('timebox', '1 sprint')}  ")
                md.append(f"**Outcome:** {spike.get('expected_outcome', 'Decision document')}  ")
                md.append(f"")

        content = "\n".join(md)
        self.write_artifact(use_case_id, "sdlc_artifacts.md", content)
        return content

    # -------------------------------------------------------------------------
    # Lineage Metadata (JSON is best practice for graph data)
    # -------------------------------------------------------------------------

    def format_lineage_metadata(
        self,
        use_case_id: str,
        engineering_output: Dict[str, Any],
    ) -> str:
        """Write lineage metadata as JSON (best practice for graph structures)."""
        lineage = {
            "use_case_id": use_case_id,
            "generated": datetime.now().isoformat(),
            "lineage_chains": engineering_output.get("lineage_chains", []),
            "accuracy_metadata": engineering_output.get("accuracy_metadata", {}),
            "validity_metadata": engineering_output.get("validity_metadata", {}),
        }
        content = json.dumps(lineage, indent=2, default=str)
        self.write_artifact(use_case_id, "lineage_metadata.json", content, subfolder="metadata")
        return content

    def get_manifest(self, use_case_id: str) -> Dict[str, Any]:
        """Return a manifest of all generated artifacts."""
        return {
            "use_case_id": use_case_id,
            "generated": datetime.now().isoformat(),
            "artifacts": self.generated_files,
            "total_files": len(self.generated_files),
        }
