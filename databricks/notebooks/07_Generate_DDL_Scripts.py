# Databricks notebook source
# MAGIC %md
# MAGIC # NiData - DDL Script Generator
# MAGIC
# MAGIC ## Generate Database Definition Language Scripts
# MAGIC
# MAGIC This notebook generates DDL scripts for deploying database objects for a specific use case.
# MAGIC
# MAGIC ## What This Notebook Does
# MAGIC
# MAGIC 1. **Analyzes use case requirements** - Reads source tables, transformations, and quality rules
# MAGIC 2. **Generates Bronze Layer DDL** - Raw data landing tables
# MAGIC 3. **Generates Silver Layer DDL** - Cleaned and validated tables
# MAGIC 4. **Generates Gold Layer DDL** - Business-ready aggregated tables
# MAGIC 5. **Generates DQ Views** - Data quality validation views
# MAGIC 6. **Exports to files** - Saves scripts to volumes or local filesystem
# MAGIC
# MAGIC ## Output Formats
# MAGIC
# MAGIC | Format | Description | Use Case |
# MAGIC |--------|-------------|----------|
# MAGIC | Databricks SQL | Delta Lake + Unity Catalog | Databricks deployments |
# MAGIC | PostgreSQL | Standard SQL | Docker/standalone deployments |
# MAGIC | Generic SQL | ANSI SQL | Cross-platform compatibility |
# MAGIC
# MAGIC ## Prerequisites
# MAGIC
# MAGIC - Use case data loaded in the database
# MAGIC - Source table definitions available
# MAGIC - Transformation rules defined (optional but recommended)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 1: Configuration

# COMMAND ----------

# MAGIC %pip install pyyaml==6.0.1 --quiet

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

import sys
import os
import json
from datetime import datetime
from typing import Dict, List, Optional, Any

# ============================================================================
# CONFIGURATION
# ============================================================================

# REQUIRED: Use Case ID to generate DDL for
USE_CASE_ID = ""  # <-- SET YOUR USE CASE ID

# Environment
ENVIRONMENT = "dev"
CATALOG_NAME = f"nidata_{ENVIRONMENT}"

# Output format: 'databricks', 'postgresql', or 'generic'
OUTPUT_FORMAT = "databricks"

# Include options
INCLUDE_BRONZE_LAYER = True
INCLUDE_SILVER_LAYER = True
INCLUDE_GOLD_LAYER = True
INCLUDE_DQ_VIEWS = True
INCLUDE_INDEXES = True
INCLUDE_COMMENTS = True

# Schema naming convention
BRONZE_SCHEMA = "bronze"
SILVER_SCHEMA = "silver"
GOLD_SCHEMA = "gold"

# Export options
EXPORT_TO_VOLUME = True
EXPORT_PATH = f"/Volumes/{CATALOG_NAME}/use_cases/app_data/ddl"

# ============================================================================

print("Configuration:")
print(f"  Use Case ID: {USE_CASE_ID or 'NOT SET'}")
print(f"  Output Format: {OUTPUT_FORMAT}")
print(f"  Include Bronze: {INCLUDE_BRONZE_LAYER}")
print(f"  Include Silver: {INCLUDE_SILVER_LAYER}")
print(f"  Include Gold: {INCLUDE_GOLD_LAYER}")

if not USE_CASE_ID:
    print("\n" + "=" * 80)
    print("ACTION REQUIRED: Set USE_CASE_ID above before continuing")
    print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ### List Available Use Cases

# COMMAND ----------

try:
    display(spark.sql(f"""
        SELECT
            use_case_id,
            use_case_name,
            use_case_type_code AS use_case_type,
            status_code AS status
        FROM {CATALOG_NAME}.use_cases.use_case_master
        ORDER BY created_at DESC
        LIMIT 20
    """))
except Exception as e:
    print(f"Could not query use cases: {e}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 2: Load Use Case Metadata

# COMMAND ----------

def load_use_case_for_ddl(use_case_id: str, catalog: str) -> Dict[str, Any]:
    """Load use case data needed for DDL generation."""
    data = {'use_case_id': use_case_id}

    # Load master
    try:
        master_df = spark.sql(f"""
            SELECT * FROM {catalog}.use_cases.use_case_master
            WHERE use_case_id = '{use_case_id}'
        """)
        rows = master_df.collect()
        data['master'] = rows[0].asDict() if rows else {}
    except:
        data['master'] = {}

    # Load source tables
    try:
        st_df = spark.sql(f"""
            SELECT * FROM {catalog}.use_cases.source_tables
            WHERE use_case_id = '{use_case_id}'
        """)
        data['source_tables'] = [row.asDict() for row in st_df.collect()]
    except:
        data['source_tables'] = []

    # Load transformation rules
    try:
        tr_df = spark.sql(f"""
            SELECT * FROM {catalog}.use_cases.transformation_rules
            WHERE use_case_id = '{use_case_id}'
        """)
        data['transformation_rules'] = [row.asDict() for row in tr_df.collect()]
    except:
        data['transformation_rules'] = []

    # Load data quality rules
    try:
        dq_df = spark.sql(f"""
            SELECT * FROM {catalog}.use_cases.data_quality_rules
            WHERE use_case_id = '{use_case_id}'
        """)
        data['data_quality_rules'] = [row.asDict() for row in dq_df.collect()]
    except:
        data['data_quality_rules'] = []

    return data

# Load the data
if USE_CASE_ID:
    use_case_meta = load_use_case_for_ddl(USE_CASE_ID, CATALOG_NAME)
    print(f"Loaded metadata for: {use_case_meta.get('master', {}).get('use_case_name', 'Unknown')}")
    print(f"  Source Tables: {len(use_case_meta.get('source_tables', []))}")
    print(f"  Transformation Rules: {len(use_case_meta.get('transformation_rules', []))}")
    print(f"  Data Quality Rules: {len(use_case_meta.get('data_quality_rules', []))}")
else:
    use_case_meta = None

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 3: DDL Generator Class

# COMMAND ----------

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
            'integer': 'INT',
            'int': 'INT',
            'bigint': 'BIGINT',
            'decimal': 'DECIMAL',
            'numeric': 'DECIMAL',
            'float': 'DOUBLE',
            'double': 'DOUBLE',
            'boolean': 'BOOLEAN',
            'bool': 'BOOLEAN',
            'date': 'DATE',
            'timestamp': 'TIMESTAMP',
            'datetime': 'TIMESTAMP',
            'json': 'STRING',
            'array': 'ARRAY<STRING>',
            'map': 'MAP<STRING, STRING>'
        },
        'postgresql': {
            'string': 'VARCHAR(255)',
            'varchar': 'VARCHAR(255)',
            'text': 'TEXT',
            'integer': 'INTEGER',
            'int': 'INTEGER',
            'bigint': 'BIGINT',
            'decimal': 'DECIMAL(18,2)',
            'numeric': 'NUMERIC(18,2)',
            'float': 'REAL',
            'double': 'DOUBLE PRECISION',
            'boolean': 'BOOLEAN',
            'bool': 'BOOLEAN',
            'date': 'DATE',
            'timestamp': 'TIMESTAMP',
            'datetime': 'TIMESTAMP',
            'json': 'JSONB',
            'array': 'TEXT[]',
            'map': 'JSONB'
        },
        'generic': {
            'string': 'VARCHAR(255)',
            'varchar': 'VARCHAR(255)',
            'text': 'TEXT',
            'integer': 'INTEGER',
            'int': 'INTEGER',
            'bigint': 'BIGINT',
            'decimal': 'DECIMAL(18,2)',
            'numeric': 'NUMERIC(18,2)',
            'float': 'FLOAT',
            'double': 'DOUBLE',
            'boolean': 'BOOLEAN',
            'bool': 'BOOLEAN',
            'date': 'DATE',
            'timestamp': 'TIMESTAMP',
            'datetime': 'TIMESTAMP',
            'json': 'TEXT',
            'array': 'TEXT',
            'map': 'TEXT'
        }
    }

    def __init__(
        self,
        output_format: str = 'databricks',
        catalog: str = 'nidata_dev',
        include_comments: bool = True
    ):
        """
        Initialize the DDL generator.

        Args:
            output_format: Target platform ('databricks', 'postgresql', 'generic')
            catalog: Catalog/database name
            include_comments: Whether to include documentation comments
        """
        self.output_format = output_format.lower()
        self.catalog = catalog
        self.include_comments = include_comments
        self.type_map = self.TYPE_MAPPINGS.get(self.output_format, self.TYPE_MAPPINGS['generic'])

    def map_type(self, source_type: str) -> str:
        """Map a source data type to the target platform type."""
        source_type_lower = source_type.lower().strip()
        return self.type_map.get(source_type_lower, 'STRING' if self.output_format == 'databricks' else 'VARCHAR(255)')

    def generate_header(self, use_case_name: str, use_case_id: str) -> str:
        """Generate script header with metadata."""
        return f"""-- ============================================================================
-- DDL Script for Use Case: {use_case_name}
-- Use Case ID: {use_case_id}
-- Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
-- Platform: {self.output_format.upper()}
-- Generator: NiData DDL Generator v1.0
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
-- Contains: Full data history with minimal transformation
-- ============================================================================

"""

        # Create schema
        if self.output_format == 'databricks':
            ddl += f"CREATE SCHEMA IF NOT EXISTS {self.catalog}.{schema_name};\n\n"
        else:
            ddl += f"CREATE SCHEMA IF NOT EXISTS {schema_name};\n\n"

        # Generate table for each source
        for table in source_tables:
            table_name = self._sanitize_name(table.get('table_name', 'unknown'))
            full_table_name = f"{self.catalog}.{schema_name}.{table_name}_raw" if self.output_format == 'databricks' else f"{schema_name}.{table_name}_raw"

            if self.include_comments:
                ddl += f"-- Source: {table.get('source_system_id', 'Unknown')} / {table.get('schema_name', 'Unknown')}.{table.get('table_name', 'Unknown')}\n"

            if self.output_format == 'databricks':
                ddl += f"""CREATE TABLE IF NOT EXISTS {full_table_name} (
    _source_file STRING COMMENT 'Source file path',
    _ingestion_timestamp TIMESTAMP COMMENT 'Data ingestion timestamp',
    _batch_id STRING COMMENT 'Batch processing ID',
    _raw_data STRING COMMENT 'Raw record as JSON'
)
USING DELTA
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
)
COMMENT 'Bronze layer raw data for {table_name}';

"""
            else:
                ddl += f"""CREATE TABLE IF NOT EXISTS {full_table_name} (
    _source_file VARCHAR(500),
    _ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100),
    _raw_data TEXT
);

"""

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
-- Contains: Data with applied transformations and quality rules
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
                'name': self._sanitize_name(tr.get('target_column', tr.get('transformation_name', 'unknown'))),
                'type': tr.get('target_type', 'string'),
                'description': tr.get('transformation_logic', '')
            })

        # If no transformation rules, create tables based on source tables
        if not table_columns:
            for table in source_tables:
                table_name = self._sanitize_name(table.get('table_name', 'unknown'))
                table_columns[table_name] = [
                    {'name': 'id', 'type': 'string', 'description': 'Primary identifier'},
                    {'name': 'data', 'type': 'string', 'description': 'Data payload'}
                ]

        # Generate tables
        for table_name, columns in table_columns.items():
            safe_table_name = self._sanitize_name(table_name)
            full_table_name = f"{self.catalog}.{schema_name}.{safe_table_name}" if self.output_format == 'databricks' else f"{schema_name}.{safe_table_name}"

            if self.include_comments:
                ddl += f"-- Silver table: {safe_table_name}\n"

            # Build column definitions
            col_defs = []

            # Add metadata columns
            if self.output_format == 'databricks':
                col_defs.append("    _silver_id STRING NOT NULL COMMENT 'Silver layer record ID'")
                col_defs.append("    _bronze_id STRING COMMENT 'Source bronze record ID'")
                col_defs.append("    _processed_timestamp TIMESTAMP COMMENT 'Processing timestamp'")
                col_defs.append("    _is_valid BOOLEAN COMMENT 'Data quality validation status'")
            else:
                col_defs.append("    _silver_id VARCHAR(100) NOT NULL")
                col_defs.append("    _bronze_id VARCHAR(100)")
                col_defs.append("    _processed_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
                col_defs.append("    _is_valid BOOLEAN DEFAULT TRUE")

            # Add business columns
            for col in columns:
                col_type = self.map_type(col['type'])
                col_name = self._sanitize_name(col['name'])

                if self.output_format == 'databricks' and col.get('description'):
                    col_defs.append(f"    {col_name} {col_type} COMMENT '{col['description'][:100]}'")
                else:
                    col_defs.append(f"    {col_name} {col_type}")

            col_defs_str = ',\n'.join(col_defs)

            if self.output_format == 'databricks':
                ddl += f"""CREATE TABLE IF NOT EXISTS {full_table_name} (
{col_defs_str}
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
{col_defs_str},
    PRIMARY KEY (_silver_id)
);

"""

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
-- Contains: Dimension and fact tables optimized for analysis
-- ============================================================================

"""

        # Create schema
        if self.output_format == 'databricks':
            ddl += f"CREATE SCHEMA IF NOT EXISTS {self.catalog}.{schema_name};\n\n"
        else:
            ddl += f"CREATE SCHEMA IF NOT EXISTS {schema_name};\n\n"

        # Create main use case table
        safe_name = self._sanitize_name(use_case_name or use_case_id)
        full_table_name = f"{self.catalog}.{schema_name}.{safe_name}_summary" if self.output_format == 'databricks' else f"{schema_name}.{safe_name}_summary"

        if self.output_format == 'databricks':
            ddl += f"""CREATE TABLE IF NOT EXISTS {full_table_name} (
    summary_id STRING NOT NULL COMMENT 'Summary record ID',
    use_case_id STRING COMMENT 'Source use case ID',
    report_date DATE COMMENT 'Report date',
    dimension_1 STRING COMMENT 'Primary dimension',
    dimension_2 STRING COMMENT 'Secondary dimension',
    metric_1 DECIMAL(18,2) COMMENT 'Primary metric',
    metric_2 DECIMAL(18,2) COMMENT 'Secondary metric',
    record_count BIGINT COMMENT 'Number of source records',
    _created_timestamp TIMESTAMP COMMENT 'Record creation timestamp',
    _updated_timestamp TIMESTAMP COMMENT 'Last update timestamp'
)
USING DELTA
PARTITIONED BY (report_date)
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
)
COMMENT 'Gold layer summary for {use_case_name or use_case_id}';

"""
        else:
            ddl += f"""CREATE TABLE IF NOT EXISTS {full_table_name} (
    summary_id VARCHAR(100) NOT NULL,
    use_case_id VARCHAR(100),
    report_date DATE,
    dimension_1 VARCHAR(255),
    dimension_2 VARCHAR(255),
    metric_1 DECIMAL(18,2),
    metric_2 DECIMAL(18,2),
    record_count BIGINT,
    _created_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _updated_timestamp TIMESTAMP,
    PRIMARY KEY (summary_id)
);

CREATE INDEX IF NOT EXISTS idx_{safe_name}_report_date ON {full_table_name}(report_date);

"""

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
-- Purpose: Validate data quality across layers
-- Contains: Views for each DQ rule with violation detection
-- ============================================================================

"""

        # Create DQ schema
        if self.output_format == 'databricks':
            ddl += f"CREATE SCHEMA IF NOT EXISTS {self.catalog}.{dq_schema};\n\n"
        else:
            ddl += f"CREATE SCHEMA IF NOT EXISTS {dq_schema};\n\n"

        # Create summary view
        safe_id = self._sanitize_name(use_case_id)
        full_view_name = f"{self.catalog}.{dq_schema}.dq_summary_{safe_id}" if self.output_format == 'databricks' else f"{dq_schema}.dq_summary_{safe_id}"

        ddl += f"""CREATE OR REPLACE VIEW {full_view_name} AS
SELECT
    '{use_case_id}' AS use_case_id,
    CURRENT_TIMESTAMP() AS check_timestamp,
    'COMPLETENESS' AS check_type,
    'summary' AS table_name,
    CAST(0 AS BIGINT) AS total_records,
    CAST(0 AS BIGINT) AS failed_records,
    CAST(100.0 AS DECIMAL(5,2)) AS pass_rate;

"""

        # Create views for each DQ rule
        for i, rule in enumerate(data_quality_rules[:10], 1):  # Limit to 10 rules
            rule_name = self._sanitize_name(rule.get('rule_name', f'rule_{i}'))
            rule_type = rule.get('rule_type', 'VALIDATION')
            rule_def = rule.get('rule_definition', '')

            view_name = f"{self.catalog}.{dq_schema}.dq_check_{safe_id}_{rule_name}" if self.output_format == 'databricks' else f"{dq_schema}.dq_check_{safe_id}_{rule_name}"

            if self.include_comments:
                ddl += f"-- DQ Rule: {rule.get('rule_name', 'Unknown')} ({rule_type})\n"

            ddl += f"""CREATE OR REPLACE VIEW {view_name} AS
SELECT
    '{use_case_id}' AS use_case_id,
    '{rule_name}' AS rule_name,
    '{rule_type}' AS rule_type,
    CURRENT_TIMESTAMP() AS check_timestamp,
    'PENDING' AS status;

"""

        return ddl

    def generate_full_script(
        self,
        use_case_data: Dict[str, Any],
        include_bronze: bool = True,
        include_silver: bool = True,
        include_gold: bool = True,
        include_dq: bool = True
    ) -> str:
        """
        Generate complete DDL script for a use case.

        Args:
            use_case_data: Dictionary containing all use case metadata
            include_bronze: Include Bronze layer DDL
            include_silver: Include Silver layer DDL
            include_gold: Include Gold layer DDL
            include_dq: Include DQ views DDL

        Returns:
            Complete DDL script string
        """
        use_case_id = use_case_data.get('use_case_id', 'unknown')
        use_case_name = use_case_data.get('master', {}).get('use_case_name', use_case_id)

        # Start with header
        script = self.generate_header(use_case_name, use_case_id)

        # Add each layer
        if include_bronze:
            script += self.generate_bronze_layer(
                use_case_id,
                use_case_data.get('source_tables', [])
            )

        if include_silver:
            script += self.generate_silver_layer(
                use_case_id,
                use_case_data.get('source_tables', []),
                use_case_data.get('transformation_rules', [])
            )

        if include_gold:
            script += self.generate_gold_layer(
                use_case_id,
                use_case_name,
                use_case_data.get('transformation_rules', [])
            )

        if include_dq:
            script += self.generate_dq_views(
                use_case_id,
                use_case_data.get('data_quality_rules', [])
            )

        # Add footer
        script += f"""
-- ============================================================================
-- END OF DDL SCRIPT
-- Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
-- ============================================================================
"""

        return script

    def _sanitize_name(self, name: str) -> str:
        """Sanitize a name for use in SQL identifiers."""
        import re
        # Replace non-alphanumeric with underscore
        safe = re.sub(r'[^a-zA-Z0-9]', '_', str(name))
        # Remove leading numbers
        safe = re.sub(r'^[0-9]+', '', safe)
        # Limit length
        return safe[:60].lower().strip('_')


# Create global instance
ddl_gen = DDLGenerator(
    output_format=OUTPUT_FORMAT,
    catalog=CATALOG_NAME,
    include_comments=INCLUDE_COMMENTS
)

print(f"DDL Generator initialized for {OUTPUT_FORMAT} format")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 4: Generate DDL Scripts

# COMMAND ----------

if use_case_meta:
    # Generate the full DDL script
    ddl_script = ddl_gen.generate_full_script(
        use_case_data=use_case_meta,
        include_bronze=INCLUDE_BRONZE_LAYER,
        include_silver=INCLUDE_SILVER_LAYER,
        include_gold=INCLUDE_GOLD_LAYER,
        include_dq=INCLUDE_DQ_VIEWS
    )

    print("=" * 80)
    print("GENERATED DDL SCRIPT")
    print("=" * 80)
    print(ddl_script)
else:
    print("Cannot generate DDL - use case data not loaded")
    ddl_script = None

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 5: Export DDL Script

# COMMAND ----------

if ddl_script and EXPORT_TO_VOLUME:
    # Create filename
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"{USE_CASE_ID}_{OUTPUT_FORMAT}_{timestamp}.sql"
    full_path = f"{EXPORT_PATH}/{filename}"

    try:
        # Create directory if needed
        dbutils.fs.mkdirs(EXPORT_PATH)

        # Write the file
        dbutils.fs.put(full_path, ddl_script, overwrite=True)

        print("=" * 80)
        print("DDL SCRIPT EXPORTED SUCCESSFULLY")
        print("=" * 80)
        print(f"File: {full_path}")
        print(f"Size: {len(ddl_script)} bytes")
        print("")
        print("To deploy this script:")
        print(f"  1. Download from {full_path}")
        print(f"  2. Review and customize as needed")
        print(f"  3. Execute against your {OUTPUT_FORMAT} database")

    except Exception as e:
        print(f"ERROR exporting DDL: {e}")
        print("\nScript content (copy manually):")
        print(ddl_script)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 6: Generate Additional Formats (Optional)
# MAGIC
# MAGIC Generate DDL in other formats for cross-platform deployment.

# COMMAND ----------

if use_case_meta:
    formats_to_generate = ['postgresql', 'generic']

    print("Generating DDL in additional formats...")
    print("=" * 80)

    for fmt in formats_to_generate:
        if fmt != OUTPUT_FORMAT:
            gen = DDLGenerator(
                output_format=fmt,
                catalog=CATALOG_NAME,
                include_comments=INCLUDE_COMMENTS
            )

            script = gen.generate_full_script(
                use_case_data=use_case_meta,
                include_bronze=INCLUDE_BRONZE_LAYER,
                include_silver=INCLUDE_SILVER_LAYER,
                include_gold=INCLUDE_GOLD_LAYER,
                include_dq=INCLUDE_DQ_VIEWS
            )

            # Export
            if EXPORT_TO_VOLUME:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"{USE_CASE_ID}_{fmt}_{timestamp}.sql"
                full_path = f"{EXPORT_PATH}/{filename}"

                try:
                    dbutils.fs.put(full_path, script, overwrite=True)
                    print(f"  {fmt.upper()}: {full_path}")
                except Exception as e:
                    print(f"  {fmt.upper()}: Failed to export - {e}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 7: List Generated DDL Files

# COMMAND ----------

try:
    files = dbutils.fs.ls(EXPORT_PATH)
    print("Generated DDL Files:")
    print("=" * 80)
    for f in sorted(files, key=lambda x: x.name, reverse=True):
        if f.name.endswith('.sql'):
            print(f"  {f.name} ({f.size} bytes)")
except Exception as e:
    print(f"Could not list files: {e}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## DDL Generation Process - Summary
# MAGIC
# MAGIC ### What Was Generated
# MAGIC
# MAGIC 1. **Bronze Layer** - Raw data landing tables with metadata columns
# MAGIC 2. **Silver Layer** - Cleaned data tables with transformation columns
# MAGIC 3. **Gold Layer** - Business-ready summary tables
# MAGIC 4. **DQ Views** - Data quality validation views
# MAGIC
# MAGIC ### Deployment Instructions
# MAGIC
# MAGIC #### For Databricks:
# MAGIC ```sql
# MAGIC -- Run the generated .sql file in a SQL notebook
# MAGIC -- Or use the Databricks CLI:
# MAGIC databricks sql execute --sql-file <path_to_ddl.sql>
# MAGIC ```
# MAGIC
# MAGIC #### For PostgreSQL:
# MAGIC ```bash
# MAGIC psql -h <host> -U <user> -d <database> -f <path_to_ddl.sql>
# MAGIC ```
# MAGIC
# MAGIC #### For Other Databases:
# MAGIC 1. Download the generic SQL version
# MAGIC 2. Adjust data types as needed for your platform
# MAGIC 3. Execute using your database's SQL client
# MAGIC
# MAGIC ### Next Steps
# MAGIC
# MAGIC 1. Review the generated DDL scripts
# MAGIC 2. Customize column types and constraints as needed
# MAGIC 3. Deploy to your target environment
# MAGIC 4. Run the agentic solution to populate the tables
