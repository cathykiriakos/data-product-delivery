#!/usr/bin/env python3
"""
NiData DDL Generator
====================

Generate Database Definition Language (DDL) scripts for NiData use cases.

This module provides:
- Multi-platform DDL generation (Databricks, PostgreSQL, Generic SQL)
- Bronze/Silver/Gold layer schema generation
- Data Quality validation views
- Command-line interface for easy use

Usage Examples:
---------------

1. Generate DDL for a use case (CLI):
   python ddl_generator.py --use-case-id UC-2026-001 --format databricks

2. Generate all formats:
   python ddl_generator.py --use-case-id UC-2026-001 --all-formats

3. From a JSON definition file:
   python ddl_generator.py --from-file use_case_def.json --format postgresql

4. Programmatic usage:
   from ddl_generator import DDLGenerator
   gen = DDLGenerator(output_format='databricks')
   script = gen.generate_full_script(use_case_data)

Author: NiData Team
Version: 1.0.0
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path


class DDLGenerator:
    """
    Generate DDL scripts for NiData use cases.

    Supports multiple output formats:
    - Databricks (Delta Lake + Unity Catalog)
    - PostgreSQL
    - Generic ANSI SQL
    """

    # Type mappings between platforms
    TYPE_MAPPINGS = {
        'databricks': {
            'string': 'STRING',
            'varchar': 'STRING',
            'text': 'STRING',
            'char': 'STRING',
            'integer': 'INT',
            'int': 'INT',
            'smallint': 'SMALLINT',
            'bigint': 'BIGINT',
            'decimal': 'DECIMAL',
            'numeric': 'DECIMAL',
            'float': 'DOUBLE',
            'double': 'DOUBLE',
            'real': 'DOUBLE',
            'boolean': 'BOOLEAN',
            'bool': 'BOOLEAN',
            'date': 'DATE',
            'timestamp': 'TIMESTAMP',
            'datetime': 'TIMESTAMP',
            'time': 'STRING',
            'json': 'STRING',
            'jsonb': 'STRING',
            'array': 'ARRAY<STRING>',
            'map': 'MAP<STRING, STRING>',
            'binary': 'BINARY',
            'blob': 'BINARY',
            'clob': 'STRING'
        },
        'postgresql': {
            'string': 'VARCHAR(255)',
            'varchar': 'VARCHAR(255)',
            'text': 'TEXT',
            'char': 'CHAR(1)',
            'integer': 'INTEGER',
            'int': 'INTEGER',
            'smallint': 'SMALLINT',
            'bigint': 'BIGINT',
            'decimal': 'DECIMAL(18,2)',
            'numeric': 'NUMERIC(18,2)',
            'float': 'REAL',
            'double': 'DOUBLE PRECISION',
            'real': 'REAL',
            'boolean': 'BOOLEAN',
            'bool': 'BOOLEAN',
            'date': 'DATE',
            'timestamp': 'TIMESTAMP',
            'datetime': 'TIMESTAMP',
            'time': 'TIME',
            'json': 'JSONB',
            'jsonb': 'JSONB',
            'array': 'TEXT[]',
            'map': 'JSONB',
            'binary': 'BYTEA',
            'blob': 'BYTEA',
            'clob': 'TEXT'
        },
        'generic': {
            'string': 'VARCHAR(255)',
            'varchar': 'VARCHAR(255)',
            'text': 'TEXT',
            'char': 'CHAR(1)',
            'integer': 'INTEGER',
            'int': 'INTEGER',
            'smallint': 'SMALLINT',
            'bigint': 'BIGINT',
            'decimal': 'DECIMAL(18,2)',
            'numeric': 'NUMERIC(18,2)',
            'float': 'FLOAT',
            'double': 'DOUBLE',
            'real': 'REAL',
            'boolean': 'BOOLEAN',
            'bool': 'BOOLEAN',
            'date': 'DATE',
            'timestamp': 'TIMESTAMP',
            'datetime': 'TIMESTAMP',
            'time': 'TIME',
            'json': 'TEXT',
            'jsonb': 'TEXT',
            'array': 'TEXT',
            'map': 'TEXT',
            'binary': 'BLOB',
            'blob': 'BLOB',
            'clob': 'TEXT'
        }
    }

    def __init__(
        self,
        output_format: str = 'databricks',
        catalog: str = 'nidata_dev',
        include_comments: bool = True,
        include_timestamps: bool = True
    ):
        """
        Initialize the DDL generator.

        Args:
            output_format: Target platform ('databricks', 'postgresql', 'generic')
            catalog: Catalog/database name
            include_comments: Whether to include documentation comments
            include_timestamps: Whether to include timestamp metadata columns
        """
        self.output_format = output_format.lower()
        self.catalog = catalog
        self.include_comments = include_comments
        self.include_timestamps = include_timestamps
        self.type_map = self.TYPE_MAPPINGS.get(
            self.output_format,
            self.TYPE_MAPPINGS['generic']
        )

    def map_type(self, source_type: str, precision: int = None, scale: int = None) -> str:
        """
        Map a source data type to the target platform type.

        Args:
            source_type: Source data type name
            precision: Optional precision for numeric types
            scale: Optional scale for numeric types

        Returns:
            Target platform data type
        """
        source_type_lower = source_type.lower().strip()

        # Handle types with parameters
        if '(' in source_type_lower:
            base_type = source_type_lower.split('(')[0]
        else:
            base_type = source_type_lower

        mapped = self.type_map.get(
            base_type,
            'STRING' if self.output_format == 'databricks' else 'VARCHAR(255)'
        )

        # Handle precision/scale for decimal types
        if base_type in ('decimal', 'numeric') and precision:
            if self.output_format == 'databricks':
                mapped = f"DECIMAL({precision},{scale or 0})"
            else:
                mapped = f"DECIMAL({precision},{scale or 0})"

        return mapped

    def sanitize_name(self, name: str) -> str:
        """
        Sanitize a name for use in SQL identifiers.

        Args:
            name: Original name

        Returns:
            Safe SQL identifier
        """
        # Replace non-alphanumeric with underscore
        safe = re.sub(r'[^a-zA-Z0-9]', '_', str(name))
        # Remove leading numbers
        safe = re.sub(r'^[0-9]+', '', safe)
        # Collapse multiple underscores
        safe = re.sub(r'_+', '_', safe)
        # Limit length and clean up
        return safe[:60].lower().strip('_')

    def generate_header(self, use_case_name: str, use_case_id: str) -> str:
        """Generate script header with metadata."""
        return f"""-- ============================================================================
-- DDL Script for Use Case: {use_case_name}
-- Use Case ID: {use_case_id}
-- Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
-- Platform: {self.output_format.upper()}
-- Catalog/Database: {self.catalog}
-- Generator: NiData DDL Generator v1.0
-- ============================================================================
--
-- DEPLOYMENT INSTRUCTIONS:
-- 1. Review and customize data types as needed
-- 2. Adjust schema names if required
-- 3. Execute against your {self.output_format} database
--
-- ============================================================================

"""

    def generate_bronze_layer(
        self,
        use_case_id: str,
        source_tables: List[Dict],
        schema_name: str = 'bronze'
    ) -> str:
        """
        Generate Bronze Layer DDL for raw data landing.

        The Bronze layer stores data exactly as received from source systems,
        with minimal transformation and full history.

        Args:
            use_case_id: Use case identifier
            source_tables: List of source table definitions
            schema_name: Target schema name

        Returns:
            DDL script string
        """
        ddl = ""

        if self.include_comments:
            ddl += f"""
-- ============================================================================
-- BRONZE LAYER - Raw Data Landing Zone
-- ============================================================================
-- Purpose: Store raw data exactly as received from source systems
-- Pattern: Append-only with full history
-- Key Features:
--   - Metadata columns for tracking (_source_file, _ingestion_timestamp)
--   - No business transformations applied
--   - Preserves source data fidelity
-- ============================================================================

"""

        # Create schema
        if self.output_format == 'databricks':
            ddl += f"CREATE SCHEMA IF NOT EXISTS {self.catalog}.{schema_name};\n\n"
        else:
            ddl += f"CREATE SCHEMA IF NOT EXISTS {schema_name};\n\n"

        # Generate table for each source
        for table in source_tables:
            table_name = self.sanitize_name(table.get('table_name', 'unknown'))
            source_system = table.get('source_system_id', 'unknown')
            schema = table.get('schema_name', 'unknown')

            full_table_name = (
                f"{self.catalog}.{schema_name}.{table_name}_raw"
                if self.output_format == 'databricks'
                else f"{schema_name}.{table_name}_raw"
            )

            if self.include_comments:
                ddl += f"-- Source: {source_system} / {schema}.{table.get('table_name', 'Unknown')}\n"
                ddl += f"-- Refresh Frequency: {table.get('refresh_frequency', 'Unknown')}\n"
                ddl += f"-- Estimated Rows: {table.get('row_count_estimate', 'Unknown')}\n"

            if self.output_format == 'databricks':
                ddl += f"""CREATE TABLE IF NOT EXISTS {full_table_name} (
    _record_id STRING NOT NULL COMMENT 'Unique record identifier',
    _source_file STRING COMMENT 'Source file path',
    _source_system STRING COMMENT 'Source system identifier',
    _ingestion_timestamp TIMESTAMP COMMENT 'Data ingestion timestamp',
    _batch_id STRING COMMENT 'Batch processing ID',
    _raw_data STRING COMMENT 'Raw record as JSON'
)
USING DELTA
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.deletionVectors.enabled' = 'true'
)
COMMENT 'Bronze layer raw data for {table_name} from {source_system}';

"""
            else:
                ddl += f"""CREATE TABLE IF NOT EXISTS {full_table_name} (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100),
    _raw_data TEXT,
    PRIMARY KEY (_record_id)
);

"""
                if self.output_format == 'postgresql':
                    ddl += f"CREATE INDEX IF NOT EXISTS idx_{table_name}_raw_ingestion ON {full_table_name}(_ingestion_timestamp);\n"
                    ddl += f"CREATE INDEX IF NOT EXISTS idx_{table_name}_raw_batch ON {full_table_name}(_batch_id);\n\n"

        return ddl

    def generate_silver_layer(
        self,
        use_case_id: str,
        source_tables: List[Dict],
        transformation_rules: List[Dict],
        schema_name: str = 'silver'
    ) -> str:
        """
        Generate Silver Layer DDL for cleaned and validated data.

        The Silver layer contains cleaned, validated, and conformed data
        with transformations applied.

        Args:
            use_case_id: Use case identifier
            source_tables: List of source table definitions
            transformation_rules: List of transformation rules
            schema_name: Target schema name

        Returns:
            DDL script string
        """
        ddl = ""

        if self.include_comments:
            ddl += f"""
-- ============================================================================
-- SILVER LAYER - Cleaned and Validated Data
-- ============================================================================
-- Purpose: Store cleaned, validated, and conformed data
-- Pattern: Upsert with change tracking
-- Key Features:
--   - Data quality rules applied
--   - Type conversions and standardizations
--   - Validation flags for tracking data quality
-- ============================================================================

"""

        # Create schema
        if self.output_format == 'databricks':
            ddl += f"CREATE SCHEMA IF NOT EXISTS {self.catalog}.{schema_name};\n\n"
        else:
            ddl += f"CREATE SCHEMA IF NOT EXISTS {schema_name};\n\n"

        # Group transformations by target table
        table_columns = {}
        for tr in transformation_rules:
            target_table = tr.get('target_table', 'default')
            if target_table not in table_columns:
                table_columns[target_table] = []

            table_columns[target_table].append({
                'name': self.sanitize_name(
                    tr.get('target_column', tr.get('transformation_name', 'unknown'))
                ),
                'type': tr.get('target_type', 'string'),
                'source_column': tr.get('source_column', ''),
                'transformation': tr.get('transformation_logic', ''),
                'description': tr.get('transformation_name', '')
            })

        # If no transformation rules, create tables based on source tables
        if not table_columns:
            for table in source_tables:
                table_name = self.sanitize_name(table.get('table_name', 'unknown'))
                table_columns[table_name] = [
                    {'name': 'id', 'type': 'string', 'description': 'Primary identifier'},
                    {'name': 'data_payload', 'type': 'string', 'description': 'Parsed data payload'}
                ]

        # Generate tables
        for table_name, columns in table_columns.items():
            safe_table_name = self.sanitize_name(table_name)
            full_table_name = (
                f"{self.catalog}.{schema_name}.{safe_table_name}"
                if self.output_format == 'databricks'
                else f"{schema_name}.{safe_table_name}"
            )

            if self.include_comments:
                ddl += f"-- Silver table: {safe_table_name}\n"
                ddl += f"-- Columns: {len(columns)} business columns\n"

            # Build column definitions
            col_defs = []

            # Add metadata columns
            if self.output_format == 'databricks':
                col_defs.append("    _silver_id STRING NOT NULL COMMENT 'Silver layer record ID'")
                col_defs.append("    _bronze_id STRING COMMENT 'Source bronze record ID'")
                col_defs.append("    _processed_timestamp TIMESTAMP COMMENT 'Processing timestamp'")
                col_defs.append("    _is_valid BOOLEAN COMMENT 'Data quality validation status'")
                col_defs.append("    _validation_errors STRING COMMENT 'DQ validation error details'")
            else:
                col_defs.append("    _silver_id VARCHAR(100) NOT NULL")
                col_defs.append("    _bronze_id VARCHAR(100)")
                col_defs.append("    _processed_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
                col_defs.append("    _is_valid BOOLEAN DEFAULT TRUE")
                col_defs.append("    _validation_errors TEXT")

            # Add business columns
            for col in columns:
                col_type = self.map_type(col['type'])
                col_name = self.sanitize_name(col['name'])

                if self.output_format == 'databricks':
                    comment = col.get('description', '')[:100] if col.get('description') else ''
                    if comment:
                        col_defs.append(f"    {col_name} {col_type} COMMENT '{comment}'")
                    else:
                        col_defs.append(f"    {col_name} {col_type}")
                else:
                    col_defs.append(f"    {col_name} {col_type}")

            if self.output_format == 'databricks':
                ddl += f"""CREATE TABLE IF NOT EXISTS {full_table_name} (
{',\n'.join(col_defs)}
)
USING DELTA
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true'
)
COMMENT 'Silver layer cleaned data for {safe_table_name}';

"""
            else:
                ddl += f"""CREATE TABLE IF NOT EXISTS {full_table_name} (
{',\n'.join(col_defs)},
    PRIMARY KEY (_silver_id)
);

"""
                if self.output_format == 'postgresql':
                    ddl += f"CREATE INDEX IF NOT EXISTS idx_{safe_table_name}_valid ON {full_table_name}(_is_valid);\n"
                    ddl += f"CREATE INDEX IF NOT EXISTS idx_{safe_table_name}_processed ON {full_table_name}(_processed_timestamp);\n\n"

        return ddl

    def generate_gold_layer(
        self,
        use_case_id: str,
        use_case_name: str,
        transformation_rules: List[Dict],
        schema_name: str = 'gold'
    ) -> str:
        """
        Generate Gold Layer DDL for business-ready aggregated data.

        The Gold layer contains aggregated, enriched data optimized for
        BI consumption and analytical queries.

        Args:
            use_case_id: Use case identifier
            use_case_name: Use case name
            transformation_rules: List of transformation rules
            schema_name: Target schema name

        Returns:
            DDL script string
        """
        ddl = ""

        if self.include_comments:
            ddl += f"""
-- ============================================================================
-- GOLD LAYER - Business-Ready Aggregated Data
-- ============================================================================
-- Purpose: Store aggregated, enriched data ready for BI consumption
-- Pattern: Dimension and Fact tables
-- Key Features:
--   - Pre-aggregated metrics for fast queries
--   - Partitioned for query performance
--   - Aligned with BI calculated fields
-- ============================================================================

"""

        # Create schema
        if self.output_format == 'databricks':
            ddl += f"CREATE SCHEMA IF NOT EXISTS {self.catalog}.{schema_name};\n\n"
        else:
            ddl += f"CREATE SCHEMA IF NOT EXISTS {schema_name};\n\n"

        # Create main summary table
        safe_name = self.sanitize_name(use_case_name or use_case_id)
        full_table_name = (
            f"{self.catalog}.{schema_name}.{safe_name}_summary"
            if self.output_format == 'databricks'
            else f"{schema_name}.{safe_name}_summary"
        )

        if self.include_comments:
            ddl += f"-- Main summary table for {use_case_name or use_case_id}\n"

        if self.output_format == 'databricks':
            ddl += f"""CREATE TABLE IF NOT EXISTS {full_table_name} (
    summary_id STRING NOT NULL COMMENT 'Summary record unique ID',
    use_case_id STRING COMMENT 'Source use case identifier',
    report_date DATE COMMENT 'Report/snapshot date',
    period_type STRING COMMENT 'Aggregation period (DAILY, WEEKLY, MONTHLY)',
    dimension_1 STRING COMMENT 'Primary grouping dimension',
    dimension_2 STRING COMMENT 'Secondary grouping dimension',
    dimension_3 STRING COMMENT 'Tertiary grouping dimension',
    metric_sum DECIMAL(18,2) COMMENT 'Sum metric',
    metric_avg DECIMAL(18,4) COMMENT 'Average metric',
    metric_min DECIMAL(18,2) COMMENT 'Minimum metric',
    metric_max DECIMAL(18,2) COMMENT 'Maximum metric',
    record_count BIGINT COMMENT 'Number of source records',
    distinct_count BIGINT COMMENT 'Distinct value count',
    _created_timestamp TIMESTAMP COMMENT 'Record creation timestamp',
    _updated_timestamp TIMESTAMP COMMENT 'Last update timestamp',
    _version INT COMMENT 'Record version for SCD tracking'
)
USING DELTA
PARTITIONED BY (report_date, period_type)
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
)
COMMENT 'Gold layer business summary for {use_case_name or use_case_id}';

"""
        else:
            ddl += f"""CREATE TABLE IF NOT EXISTS {full_table_name} (
    summary_id VARCHAR(100) NOT NULL,
    use_case_id VARCHAR(100),
    report_date DATE,
    period_type VARCHAR(20),
    dimension_1 VARCHAR(255),
    dimension_2 VARCHAR(255),
    dimension_3 VARCHAR(255),
    metric_sum DECIMAL(18,2),
    metric_avg DECIMAL(18,4),
    metric_min DECIMAL(18,2),
    metric_max DECIMAL(18,2),
    record_count BIGINT,
    distinct_count BIGINT,
    _created_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _updated_timestamp TIMESTAMP,
    _version INTEGER DEFAULT 1,
    PRIMARY KEY (summary_id)
);

"""
            if self.output_format == 'postgresql':
                ddl += f"CREATE INDEX IF NOT EXISTS idx_{safe_name}_summary_date ON {full_table_name}(report_date);\n"
                ddl += f"CREATE INDEX IF NOT EXISTS idx_{safe_name}_summary_dims ON {full_table_name}(dimension_1, dimension_2);\n\n"

        # Create fact table
        fact_table_name = (
            f"{self.catalog}.{schema_name}.{safe_name}_fact"
            if self.output_format == 'databricks'
            else f"{schema_name}.{safe_name}_fact"
        )

        if self.include_comments:
            ddl += f"-- Fact table for detailed records\n"

        if self.output_format == 'databricks':
            ddl += f"""CREATE TABLE IF NOT EXISTS {fact_table_name} (
    fact_id STRING NOT NULL COMMENT 'Fact record unique ID',
    silver_id STRING COMMENT 'Source silver record ID',
    event_date DATE COMMENT 'Event/transaction date',
    event_timestamp TIMESTAMP COMMENT 'Event/transaction timestamp',
    dim_key_1 STRING COMMENT 'Dimension 1 foreign key',
    dim_key_2 STRING COMMENT 'Dimension 2 foreign key',
    measure_1 DECIMAL(18,4) COMMENT 'Primary measure',
    measure_2 DECIMAL(18,4) COMMENT 'Secondary measure',
    measure_3 DECIMAL(18,4) COMMENT 'Tertiary measure',
    _processed_timestamp TIMESTAMP COMMENT 'Processing timestamp'
)
USING DELTA
PARTITIONED BY (event_date)
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true'
)
COMMENT 'Gold layer fact table for {use_case_name or use_case_id}';

"""
        else:
            ddl += f"""CREATE TABLE IF NOT EXISTS {fact_table_name} (
    fact_id VARCHAR(100) NOT NULL,
    silver_id VARCHAR(100),
    event_date DATE,
    event_timestamp TIMESTAMP,
    dim_key_1 VARCHAR(100),
    dim_key_2 VARCHAR(100),
    measure_1 DECIMAL(18,4),
    measure_2 DECIMAL(18,4),
    measure_3 DECIMAL(18,4),
    _processed_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (fact_id)
);

"""
            if self.output_format == 'postgresql':
                ddl += f"CREATE INDEX IF NOT EXISTS idx_{safe_name}_fact_date ON {fact_table_name}(event_date);\n\n"

        return ddl

    def generate_dq_views(
        self,
        use_case_id: str,
        data_quality_rules: List[Dict],
        silver_schema: str = 'silver',
        dq_schema: str = 'data_quality'
    ) -> str:
        """
        Generate Data Quality validation views.

        Creates views for monitoring data quality across the medallion architecture.

        Args:
            use_case_id: Use case identifier
            data_quality_rules: List of DQ rule definitions
            silver_schema: Source silver schema
            dq_schema: Target DQ schema

        Returns:
            DDL script string
        """
        ddl = ""

        if self.include_comments:
            ddl += f"""
-- ============================================================================
-- DATA QUALITY VIEWS
-- ============================================================================
-- Purpose: Monitor and validate data quality across layers
-- Pattern: Views for each DQ rule with violation detection
-- Key Features:
--   - Automated quality checks
--   - Threshold-based alerting
--   - Historical trend tracking
-- ============================================================================

"""

        # Create DQ schema
        if self.output_format == 'databricks':
            ddl += f"CREATE SCHEMA IF NOT EXISTS {self.catalog}.{dq_schema};\n\n"
        else:
            ddl += f"CREATE SCHEMA IF NOT EXISTS {dq_schema};\n\n"

        # Create DQ results table
        safe_id = self.sanitize_name(use_case_id)
        results_table = (
            f"{self.catalog}.{dq_schema}.dq_results_{safe_id}"
            if self.output_format == 'databricks'
            else f"{dq_schema}.dq_results_{safe_id}"
        )

        if self.output_format == 'databricks':
            ddl += f"""CREATE TABLE IF NOT EXISTS {results_table} (
    check_id STRING NOT NULL COMMENT 'DQ check unique ID',
    use_case_id STRING COMMENT 'Use case identifier',
    rule_name STRING COMMENT 'DQ rule name',
    rule_type STRING COMMENT 'Rule type (COMPLETENESS, VALIDITY, etc.)',
    table_name STRING COMMENT 'Target table name',
    column_name STRING COMMENT 'Target column name',
    check_timestamp TIMESTAMP COMMENT 'Check execution timestamp',
    total_records BIGINT COMMENT 'Total records checked',
    passed_records BIGINT COMMENT 'Records passing validation',
    failed_records BIGINT COMMENT 'Records failing validation',
    pass_rate DECIMAL(5,2) COMMENT 'Pass rate percentage',
    threshold DECIMAL(5,2) COMMENT 'Minimum pass rate threshold',
    status STRING COMMENT 'Check status (PASS, FAIL, WARNING)'
)
USING DELTA
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true'
)
COMMENT 'Data quality check results for {use_case_id}';

"""
        else:
            ddl += f"""CREATE TABLE IF NOT EXISTS {results_table} (
    check_id VARCHAR(100) NOT NULL,
    use_case_id VARCHAR(100),
    rule_name VARCHAR(255),
    rule_type VARCHAR(50),
    table_name VARCHAR(255),
    column_name VARCHAR(255),
    check_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    total_records BIGINT,
    passed_records BIGINT,
    failed_records BIGINT,
    pass_rate DECIMAL(5,2),
    threshold DECIMAL(5,2),
    status VARCHAR(20),
    PRIMARY KEY (check_id)
);

"""

        # Create summary view
        summary_view = (
            f"{self.catalog}.{dq_schema}.dq_summary_{safe_id}"
            if self.output_format == 'databricks'
            else f"{dq_schema}.dq_summary_{safe_id}"
        )

        ddl += f"""CREATE OR REPLACE VIEW {summary_view} AS
SELECT
    use_case_id,
    rule_type,
    COUNT(*) as total_checks,
    SUM(CASE WHEN status = 'PASS' THEN 1 ELSE 0 END) as passed_checks,
    SUM(CASE WHEN status = 'FAIL' THEN 1 ELSE 0 END) as failed_checks,
    AVG(pass_rate) as avg_pass_rate,
    MAX(check_timestamp) as last_check
FROM {results_table}
GROUP BY use_case_id, rule_type;

"""

        # Create views for each DQ rule type
        rule_types = set(r.get('rule_type', 'VALIDATION') for r in data_quality_rules) or ['VALIDATION']

        for rule_type in rule_types:
            safe_rule_type = self.sanitize_name(rule_type)
            view_name = (
                f"{self.catalog}.{dq_schema}.dq_{safe_rule_type}_{safe_id}"
                if self.output_format == 'databricks'
                else f"{dq_schema}.dq_{safe_rule_type}_{safe_id}"
            )

            ddl += f"""CREATE OR REPLACE VIEW {view_name} AS
SELECT
    check_id,
    rule_name,
    table_name,
    column_name,
    check_timestamp,
    total_records,
    failed_records,
    pass_rate,
    status
FROM {results_table}
WHERE rule_type = '{rule_type}'
ORDER BY check_timestamp DESC;

"""

        return ddl

    def generate_full_script(
        self,
        use_case_data: Dict[str, Any],
        include_bronze: bool = True,
        include_silver: bool = True,
        include_gold: bool = True,
        include_dq: bool = True,
        bronze_schema: str = 'bronze',
        silver_schema: str = 'silver',
        gold_schema: str = 'gold'
    ) -> str:
        """
        Generate complete DDL script for a use case.

        Args:
            use_case_data: Dictionary containing all use case metadata
            include_bronze: Include Bronze layer DDL
            include_silver: Include Silver layer DDL
            include_gold: Include Gold layer DDL
            include_dq: Include DQ views DDL
            bronze_schema: Bronze schema name
            silver_schema: Silver schema name
            gold_schema: Gold schema name

        Returns:
            Complete DDL script string
        """
        use_case_id = use_case_data.get('use_case_id', 'unknown')
        use_case_name = use_case_data.get('master', {}).get(
            'use_case_name',
            use_case_data.get('use_case_name', use_case_id)
        )

        # Start with header
        script = self.generate_header(use_case_name, use_case_id)

        # Add each layer
        if include_bronze:
            script += self.generate_bronze_layer(
                use_case_id,
                use_case_data.get('source_tables', []),
                bronze_schema
            )

        if include_silver:
            script += self.generate_silver_layer(
                use_case_id,
                use_case_data.get('source_tables', []),
                use_case_data.get('transformation_rules', []),
                silver_schema
            )

        if include_gold:
            script += self.generate_gold_layer(
                use_case_id,
                use_case_name,
                use_case_data.get('transformation_rules', []),
                gold_schema
            )

        if include_dq:
            script += self.generate_dq_views(
                use_case_id,
                use_case_data.get('data_quality_rules', []),
                silver_schema
            )

        # Add footer
        script += f"""
-- ============================================================================
-- END OF DDL SCRIPT
-- Use Case: {use_case_name}
-- Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
-- Platform: {self.output_format.upper()}
-- ============================================================================
"""

        return script


def main():
    """Command-line interface for DDL generation."""
    parser = argparse.ArgumentParser(
        description='NiData DDL Generator - Generate database scripts for use cases',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate Databricks DDL for a use case
  python ddl_generator.py --use-case-id UC-2026-001 --format databricks

  # Generate PostgreSQL DDL with custom catalog
  python ddl_generator.py --use-case-id UC-2026-001 --format postgresql --catalog mydb

  # Generate all formats at once
  python ddl_generator.py --use-case-id UC-2026-001 --all-formats

  # From a JSON definition file
  python ddl_generator.py --from-file use_case.json --format generic

  # Output to specific directory
  python ddl_generator.py --use-case-id UC-2026-001 --output-dir ./ddl_scripts
        """
    )

    # Input options
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument('--use-case-id', '-u',
                            help='Use case ID to generate DDL for')
    input_group.add_argument('--from-file', '-f',
                            help='JSON file with use case definition')

    # Output options
    parser.add_argument('--format', '-t', default='databricks',
                       choices=['databricks', 'postgresql', 'generic'],
                       help='Output format (default: databricks)')
    parser.add_argument('--all-formats', action='store_true',
                       help='Generate DDL for all supported formats')
    parser.add_argument('--catalog', '-c', default='nidata_dev',
                       help='Catalog/database name (default: nidata_dev)')
    parser.add_argument('--output-dir', '-o', default='.',
                       help='Output directory for DDL files')

    # Layer options
    parser.add_argument('--no-bronze', action='store_true',
                       help='Exclude Bronze layer')
    parser.add_argument('--no-silver', action='store_true',
                       help='Exclude Silver layer')
    parser.add_argument('--no-gold', action='store_true',
                       help='Exclude Gold layer')
    parser.add_argument('--no-dq', action='store_true',
                       help='Exclude DQ views')
    parser.add_argument('--no-comments', action='store_true',
                       help='Exclude documentation comments')

    # Display options
    parser.add_argument('--stdout', action='store_true',
                       help='Print to stdout instead of file')
    parser.add_argument('--quiet', '-q', action='store_true',
                       help='Suppress info messages')

    args = parser.parse_args()

    # Load use case data
    if args.from_file:
        if not os.path.exists(args.from_file):
            print(f"Error: File not found: {args.from_file}")
            sys.exit(1)
        with open(args.from_file, 'r') as f:
            use_case_data = json.load(f)
        use_case_id = use_case_data.get('use_case_id', 'unknown')
    else:
        # Create minimal use case data structure
        use_case_id = args.use_case_id
        use_case_data = {
            'use_case_id': use_case_id,
            'use_case_name': use_case_id,
            'master': {'use_case_name': use_case_id},
            'source_tables': [],
            'transformation_rules': [],
            'data_quality_rules': []
        }

    # Determine formats to generate
    formats = ['databricks', 'postgresql', 'generic'] if args.all_formats else [args.format]

    # Generate DDL for each format
    for fmt in formats:
        generator = DDLGenerator(
            output_format=fmt,
            catalog=args.catalog,
            include_comments=not args.no_comments
        )

        script = generator.generate_full_script(
            use_case_data=use_case_data,
            include_bronze=not args.no_bronze,
            include_silver=not args.no_silver,
            include_gold=not args.no_gold,
            include_dq=not args.no_dq
        )

        if args.stdout:
            print(script)
        else:
            # Create output directory
            os.makedirs(args.output_dir, exist_ok=True)

            # Generate filename
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"{use_case_id}_{fmt}_{timestamp}.sql"
            filepath = os.path.join(args.output_dir, filename)

            # Write file
            with open(filepath, 'w') as f:
                f.write(script)

            if not args.quiet:
                print(f"Generated: {filepath} ({len(script)} bytes)")

    if not args.quiet and not args.stdout:
        print(f"\nDDL generation complete. Files saved to: {args.output_dir}")


if __name__ == "__main__":
    main()
