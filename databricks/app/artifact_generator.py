"""
NiData Artifact Generator for Databricks
Generates DDL, notebooks, pipelines, and configuration artifacts for use cases

This module provides:
- DDL generation for staging and target tables
- Notebook templates for ETL workflows
- Delta Live Tables pipeline definitions
- Configuration file generation
- Data quality expectation templates

Designed for Databricks environments with Unity Catalog and Delta Lake.
"""

import yaml
import json
from typing import Dict, List, Optional, Any
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
import re


class TableType(str, Enum):
    """Target table types"""
    FACT = "FACT"
    DIMENSION = "DIMENSION"
    BRIDGE = "BRIDGE"
    LOOKUP = "LOOKUP"
    AGGREGATE = "AGGREGATE"
    STAGING = "STAGING"


class SCDType(str, Enum):
    """Slowly Changing Dimension types"""
    TYPE_1 = "TYPE_1"
    TYPE_2 = "TYPE_2"
    TYPE_3 = "TYPE_3"
    TYPE_4 = "TYPE_4"
    TYPE_6 = "TYPE_6"


@dataclass
class ColumnDefinition:
    """Column definition for DDL generation"""
    name: str
    data_type: str
    nullable: bool = True
    comment: str = ""
    is_primary_key: bool = False
    is_partition_key: bool = False
    default_value: str = None


@dataclass
class TableDefinition:
    """Table definition for DDL generation"""
    table_name: str
    table_type: TableType
    columns: List[ColumnDefinition] = field(default_factory=list)
    partition_columns: List[str] = field(default_factory=list)
    clustering_columns: List[str] = field(default_factory=list)
    comment: str = ""
    scd_type: SCDType = None
    properties: Dict[str, str] = field(default_factory=dict)


@dataclass
class UseCaseContext:
    """Context for artifact generation"""
    use_case_id: str
    use_case_name: str
    catalog: str
    schema: str
    source_systems: List[Dict] = field(default_factory=list)
    target_tables: List[TableDefinition] = field(default_factory=list)
    data_quality_rules: List[Dict] = field(default_factory=list)
    transformations: List[Dict] = field(default_factory=list)
    stakeholders: List[Dict] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class ArtifactGenerator:
    """
    Generates artifacts for use case implementation

    Provides functionality to:
    - Generate DDL for staging and target tables
    - Create notebook templates
    - Generate DLT pipeline definitions
    - Create configuration files
    - Generate data quality expectations
    """

    def __init__(self, catalog: str, schema: str):
        """
        Initialize artifact generator

        Args:
            catalog: Unity Catalog name
            schema: Schema name for the use case
        """
        self.catalog = catalog
        self.schema = schema

    def sanitize_identifier(self, name: str) -> str:
        """Sanitize a name for use as SQL identifier"""
        sanitized = re.sub(r'[^a-zA-Z0-9_]', '_', name)
        sanitized = re.sub(r'_+', '_', sanitized)
        return sanitized.strip('_').lower()

    # ========================================================================
    # DDL GENERATION
    # ========================================================================

    def generate_schema_ddl(self, use_case_id: str, use_case_data: Dict = None) -> str:
        """
        Generate complete schema DDL for a use case

        Args:
            use_case_id: Use case identifier
            use_case_data: Optional use case configuration data

        Returns:
            Complete DDL as string
        """
        timestamp = datetime.now().isoformat()
        target_table = self.sanitize_identifier(
            use_case_data.get('target_table', 'target_table') if use_case_data else 'target_table'
        )

        ddl = f"""-- ============================================================================
-- NiData Use Case DDL
-- Use Case ID: {use_case_id}
-- Catalog: {self.catalog}
-- Schema: {self.schema}
-- Generated: {timestamp}
-- ============================================================================

-- Set context
USE CATALOG {self.catalog};
USE SCHEMA {self.schema};

-- ============================================================================
-- METADATA TABLES
-- ============================================================================

-- Use case execution tracking
CREATE TABLE IF NOT EXISTS _use_case_execution_log (
    execution_id STRING NOT NULL COMMENT 'Unique execution identifier',
    use_case_id STRING NOT NULL COMMENT 'Use case identifier',
    execution_type STRING NOT NULL COMMENT 'FULL, INCREMENTAL, REPROCESS',
    started_at TIMESTAMP NOT NULL COMMENT 'Execution start time',
    completed_at TIMESTAMP COMMENT 'Execution completion time',
    status STRING NOT NULL COMMENT 'RUNNING, SUCCESS, FAILED, CANCELLED',
    rows_read BIGINT COMMENT 'Rows read from source',
    rows_written BIGINT COMMENT 'Rows written to target',
    rows_rejected BIGINT COMMENT 'Rows rejected by quality checks',
    error_message STRING COMMENT 'Error message if failed',
    execution_parameters STRING COMMENT 'JSON parameters',
    executed_by STRING DEFAULT CURRENT_USER() COMMENT 'User who executed',
    CONSTRAINT pk_execution_log PRIMARY KEY (execution_id)
)
USING DELTA
COMMENT 'Tracks use case execution history'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true'
);

-- Data quality results
CREATE TABLE IF NOT EXISTS _data_quality_results (
    result_id STRING NOT NULL COMMENT 'Unique result identifier',
    execution_id STRING NOT NULL COMMENT 'Execution identifier',
    rule_name STRING NOT NULL COMMENT 'Quality rule name',
    rule_type STRING NOT NULL COMMENT 'COMPLETENESS, ACCURACY, etc.',
    column_name STRING COMMENT 'Column being validated',
    total_records BIGINT COMMENT 'Total records checked',
    passed_records BIGINT COMMENT 'Records that passed',
    failed_records BIGINT COMMENT 'Records that failed',
    pass_rate DECIMAL(5,2) COMMENT 'Pass rate percentage',
    severity STRING COMMENT 'CRITICAL, ERROR, WARNING, INFO',
    checked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Check timestamp',
    CONSTRAINT pk_dq_results PRIMARY KEY (result_id)
)
USING DELTA
COMMENT 'Stores data quality check results'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true'
);

-- ============================================================================
-- STAGING TABLES
-- ============================================================================

-- Raw staging table
CREATE TABLE IF NOT EXISTS stg_{target_table}_raw (
    -- Source data columns (schema inferred at load time)
    _raw_data STRING COMMENT 'Raw JSON/CSV data if applicable',

    -- Load metadata
    _load_id STRING NOT NULL COMMENT 'Unique load identifier',
    _load_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Load timestamp',
    _source_file STRING COMMENT 'Source file path',
    _source_system STRING COMMENT 'Source system identifier',
    _row_number BIGINT COMMENT 'Row number in source',
    _is_processed BOOLEAN DEFAULT FALSE COMMENT 'Processing flag',
    _processed_at TIMESTAMP COMMENT 'Processing timestamp'
)
USING DELTA
COMMENT 'Raw staging table for {target_table} - receives unprocessed source data'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.logRetentionDuration' = 'interval 7 days'
);

-- Validated staging table
CREATE TABLE IF NOT EXISTS stg_{target_table}_validated (
    -- Source data columns (to be expanded based on source analysis)
    _validated_data STRING COMMENT 'Validated data as JSON',

    -- Validation metadata
    _load_id STRING NOT NULL COMMENT 'Load identifier',
    _validation_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Validation timestamp',
    _is_valid BOOLEAN COMMENT 'Validation result',
    _validation_errors STRING COMMENT 'JSON array of validation errors',
    _quality_score DECIMAL(5,2) COMMENT 'Overall quality score 0-100'
)
USING DELTA
COMMENT 'Validated staging table for {target_table}'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true'
);

-- ============================================================================
-- TARGET TABLES
-- ============================================================================
"""

        # Add target table based on use case data
        if use_case_data:
            ddl += self._generate_target_table_ddl(target_table, use_case_data)
        else:
            ddl += self._generate_default_target_table_ddl(target_table)

        # Add views
        ddl += self._generate_views_ddl(target_table)

        # Add data quality expectations
        if use_case_data and use_case_data.get('data_quality_rules'):
            ddl += self._generate_dq_expectations_ddl(target_table, use_case_data['data_quality_rules'])

        # Add indexes/optimization
        ddl += self._generate_optimization_ddl(target_table, use_case_data)

        return ddl

    def _generate_target_table_ddl(self, table_name: str, use_case_data: Dict) -> str:
        """Generate target table DDL based on use case configuration"""
        table_type = use_case_data.get('table_type', 'Fact')
        partition_key = use_case_data.get('partition_key', '')
        clustering_keys = use_case_data.get('clustering_keys', '')
        scd_type = use_case_data.get('scd_type', 'Type 1')

        ddl = f"""
-- Target {table_type} table
CREATE TABLE IF NOT EXISTS {table_name} (
    -- Surrogate key
    {table_name}_key BIGINT GENERATED ALWAYS AS IDENTITY COMMENT 'Surrogate key',

    -- Business keys (to be defined based on source analysis)
    business_key STRING COMMENT 'Natural business key',

    -- Business columns placeholder
    -- TODO: Agent will populate based on source system analysis

"""

        # Add SCD columns for dimension tables
        if table_type.lower() == 'dimension' and 'Type 2' in scd_type:
            ddl += """    -- SCD Type 2 columns
    _effective_from TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record effective from date',
    _effective_to TIMESTAMP COMMENT 'Record effective to date',
    _is_current BOOLEAN DEFAULT TRUE COMMENT 'Current record indicator',
    _version INT DEFAULT 1 COMMENT 'Record version number',

"""

        ddl += f"""    -- Audit columns
    _created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    _updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record update timestamp',
    _created_by STRING DEFAULT CURRENT_USER() COMMENT 'Record created by',
    _updated_by STRING DEFAULT CURRENT_USER() COMMENT 'Record updated by',
    _load_id STRING COMMENT 'Load identifier for traceability',
    _source_system STRING COMMENT 'Source system identifier',

    -- Primary key constraint
    CONSTRAINT pk_{table_name} PRIMARY KEY ({table_name}_key)
)
USING DELTA
"""

        # Add partitioning
        if partition_key:
            ddl += f"PARTITIONED BY ({partition_key})\n"

        ddl += f"""COMMENT '{table_type} table: {table_name} - Generated for use case implementation'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.deletedFileRetentionDuration' = 'interval 7 days',
    'delta.logRetentionDuration' = 'interval 30 days'
);

"""

        # Add clustering
        if clustering_keys:
            ddl += f"""-- Apply liquid clustering for query optimization
ALTER TABLE {table_name} CLUSTER BY ({clustering_keys});

"""

        return ddl

    def _generate_default_target_table_ddl(self, table_name: str) -> str:
        """Generate default target table DDL"""
        return f"""
-- Target table (default structure)
CREATE TABLE IF NOT EXISTS {table_name} (
    -- Surrogate key
    {table_name}_key BIGINT GENERATED ALWAYS AS IDENTITY COMMENT 'Surrogate key',

    -- Business key
    business_key STRING NOT NULL COMMENT 'Natural business key',

    -- Placeholder columns - expand based on requirements
    attribute_1 STRING COMMENT 'Attribute 1',
    attribute_2 STRING COMMENT 'Attribute 2',
    metric_1 DECIMAL(18,4) COMMENT 'Metric 1',

    -- Audit columns
    _created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    _updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record update timestamp',
    _created_by STRING DEFAULT CURRENT_USER() COMMENT 'Record created by',
    _load_id STRING COMMENT 'Load identifier',

    -- Primary key constraint
    CONSTRAINT pk_{table_name} PRIMARY KEY ({table_name}_key)
)
USING DELTA
COMMENT 'Target table: {table_name}'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true'
);

"""

    def _generate_views_ddl(self, table_name: str) -> str:
        """Generate view DDL"""
        return f"""
-- ============================================================================
-- VIEWS
-- ============================================================================

-- Current records view
CREATE OR REPLACE VIEW vw_{table_name}_current AS
SELECT *
FROM {table_name}
WHERE COALESCE(_is_current, TRUE) = TRUE;

-- Data quality summary view
CREATE OR REPLACE VIEW vw_{table_name}_quality_summary AS
SELECT
    DATE(checked_at) as check_date,
    rule_name,
    rule_type,
    SUM(total_records) as total_checked,
    SUM(passed_records) as total_passed,
    SUM(failed_records) as total_failed,
    AVG(pass_rate) as avg_pass_rate
FROM _data_quality_results
GROUP BY DATE(checked_at), rule_name, rule_type
ORDER BY check_date DESC, rule_name;

-- Execution history view
CREATE OR REPLACE VIEW vw_execution_history AS
SELECT
    execution_id,
    use_case_id,
    execution_type,
    started_at,
    completed_at,
    TIMESTAMPDIFF(SECOND, started_at, completed_at) as duration_seconds,
    status,
    rows_read,
    rows_written,
    rows_rejected,
    executed_by
FROM _use_case_execution_log
ORDER BY started_at DESC;

"""

    def _generate_dq_expectations_ddl(self, table_name: str, rules: List[Dict]) -> str:
        """Generate data quality expectations as comments/documentation"""
        ddl = f"""
-- ============================================================================
-- DATA QUALITY EXPECTATIONS
-- ============================================================================
-- The following quality rules should be implemented in the ingestion pipeline:

"""
        for i, rule in enumerate(rules, 1):
            ddl += f"""-- Rule {i}: {rule.get('rule_name', f'Rule_{i}')}
--   Type: {rule.get('rule_type', 'UNKNOWN')}
--   Column: {rule.get('field_name', 'N/A')}
--   Logic: {rule.get('rule_logic', 'N/A')}
--   Severity: {rule.get('severity', 'WARNING')}
--   Action: {rule.get('action', 'LOG')}

"""

        return ddl

    def _generate_optimization_ddl(self, table_name: str, use_case_data: Dict = None) -> str:
        """Generate optimization statements"""
        return f"""
-- ============================================================================
-- OPTIMIZATION
-- ============================================================================

-- Optimize staging tables (run periodically)
-- OPTIMIZE stg_{table_name}_raw;
-- OPTIMIZE stg_{table_name}_validated;

-- Optimize target table
-- OPTIMIZE {table_name};

-- Vacuum old files (run in maintenance window)
-- VACUUM stg_{table_name}_raw RETAIN 168 HOURS;
-- VACUUM {table_name} RETAIN 168 HOURS;

-- Analyze table statistics
-- ANALYZE TABLE {table_name} COMPUTE STATISTICS;

"""

    # ========================================================================
    # DLT PIPELINE GENERATION
    # ========================================================================

    def generate_dlt_pipeline(self, use_case_id: str, use_case_data: Dict = None) -> str:
        """Generate Delta Live Tables pipeline definition"""
        target_table = self.sanitize_identifier(
            use_case_data.get('target_table', 'target_table') if use_case_data else 'target_table'
        )

        pipeline = f'''# Databricks notebook source
# MAGIC %md
# MAGIC # Delta Live Tables Pipeline: {use_case_id}
# MAGIC
# MAGIC This notebook defines the DLT pipeline for data ingestion and transformation.

# COMMAND ----------

import dlt
from pyspark.sql import functions as F

# COMMAND ----------

# MAGIC %md
# MAGIC ## Configuration

# COMMAND ----------

# Pipeline configuration
CATALOG = "{self.catalog}"
SCHEMA = "{self.schema}"
USE_CASE_ID = "{use_case_id}"

# COMMAND ----------

# MAGIC %md
# MAGIC ## Bronze Layer - Raw Ingestion

# COMMAND ----------

@dlt.table(
    name="bronze_{target_table}",
    comment="Bronze layer: Raw data from source systems",
    table_properties={{
        "quality": "bronze",
        "pipelines.autoOptimize.managed": "true"
    }}
)
def bronze_{target_table}():
    """
    Ingest raw data from source.
    Customize the source reading logic based on your source system.
    """
    # Example: Read from a staging location or cloud storage
    # return spark.readStream.format("cloudFiles") \\
    #     .option("cloudFiles.format", "json") \\
    #     .load("/path/to/source")

    # Placeholder - return empty DataFrame with schema
    return spark.createDataFrame([], "business_key STRING, data STRING, _load_timestamp TIMESTAMP")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Silver Layer - Validated & Cleaned

# COMMAND ----------

@dlt.table(
    name="silver_{target_table}",
    comment="Silver layer: Validated and cleaned data"
)
@dlt.expect_or_drop("valid_business_key", "business_key IS NOT NULL")
@dlt.expect_or_warn("data_not_empty", "data IS NOT NULL AND LENGTH(data) > 0")
def silver_{target_table}():
    """
    Apply data quality rules and transformations.
    """
    return (
        dlt.read_stream("bronze_{target_table}")
        .withColumn("_validated_at", F.current_timestamp())
        .withColumn("_is_valid", F.lit(True))
    )

# COMMAND ----------

# MAGIC %md
# MAGIC ## Gold Layer - Business Ready

# COMMAND ----------

@dlt.table(
    name="gold_{target_table}",
    comment="Gold layer: Business-ready data"
)
def gold_{target_table}():
    """
    Final transformations for business consumption.
    """
    return (
        dlt.read("silver_{target_table}")
        .withColumn("_created_at", F.current_timestamp())
        .withColumn("_created_by", F.current_user())
    )

# COMMAND ----------

# MAGIC %md
# MAGIC ## Data Quality Expectations

# COMMAND ----------

'''

        # Add DQ expectations from use case data
        if use_case_data and use_case_data.get('data_quality_rules'):
            pipeline += "# Data quality rules from use case definition:\n"
            for rule in use_case_data['data_quality_rules']:
                pipeline += f"# - {rule.get('rule_name')}: {rule.get('rule_logic')}\n"

        return pipeline

    # ========================================================================
    # CONFIGURATION GENERATION
    # ========================================================================

    def generate_pipeline_config(self, use_case_id: str, use_case_data: Dict = None) -> str:
        """Generate pipeline configuration YAML"""
        target_table = self.sanitize_identifier(
            use_case_data.get('target_table', 'target_table') if use_case_data else 'target_table'
        )

        config = {
            'pipeline': {
                'name': f"nidata_{use_case_id}",
                'use_case_id': use_case_id,
                'catalog': self.catalog,
                'schema': self.schema,
                'target_table': target_table
            },
            'source': {
                'type': 'AUTO_DETECT',
                'systems': use_case_data.get('source_systems', []) if use_case_data else []
            },
            'ingestion': {
                'mode': 'INCREMENTAL',
                'frequency': use_case_data.get('ingestion_frequency', 'Daily') if use_case_data else 'Daily',
                'batch_size': 10000
            },
            'data_quality': {
                'enabled': True,
                'fail_on_error': False,
                'rules': use_case_data.get('data_quality_rules', []) if use_case_data else []
            },
            'transformations': use_case_data.get('transformations', []) if use_case_data else [],
            'target': {
                'table_type': use_case_data.get('table_type', 'Fact') if use_case_data else 'Fact',
                'scd_type': use_case_data.get('scd_type', 'Type 1') if use_case_data else 'Type 1',
                'partition_key': use_case_data.get('partition_key', '') if use_case_data else '',
                'clustering_keys': use_case_data.get('clustering_keys', '') if use_case_data else ''
            },
            'performance': {
                'max_latency_minutes': use_case_data.get('max_latency_minutes', 60) if use_case_data else 60,
                'retention_days': use_case_data.get('retention_days', 365) if use_case_data else 365
            },
            'monitoring': {
                'enabled': True,
                'alert_on_failure': True,
                'log_execution': True
            }
        }

        return yaml.dump(config, default_flow_style=False, sort_keys=False)

    # ========================================================================
    # NOTEBOOK GENERATION
    # ========================================================================

    def generate_orchestration_notebook(self, use_case_id: str, use_case_data: Dict = None) -> str:
        """Generate main orchestration notebook"""
        target_table = self.sanitize_identifier(
            use_case_data.get('target_table', 'target_table') if use_case_data else 'target_table'
        )

        return f'''# Databricks notebook source
# MAGIC %md
# MAGIC # Use Case Orchestration: {use_case_id}
# MAGIC
# MAGIC This notebook orchestrates the complete data pipeline for the use case.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Configuration

# COMMAND ----------

# Configuration
USE_CASE_ID = "{use_case_id}"
CATALOG = "{self.catalog}"
SCHEMA = "{self.schema}"
TARGET_TABLE = "{target_table}"

# Set context
spark.sql(f"USE CATALOG {{CATALOG}}")
spark.sql(f"USE SCHEMA {{SCHEMA}}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Initialize Execution

# COMMAND ----------

import uuid
from datetime import datetime

execution_id = str(uuid.uuid4())
started_at = datetime.now()

print(f"Starting execution: {{execution_id}}")
print(f"Use Case: {{USE_CASE_ID}}")
print(f"Started at: {{started_at}}")

# Log execution start
spark.sql(f"""
    INSERT INTO _use_case_execution_log
    (execution_id, use_case_id, execution_type, started_at, status)
    VALUES
    ('{{execution_id}}', '{{USE_CASE_ID}}', 'FULL', CURRENT_TIMESTAMP(), 'RUNNING')
""")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 1: Extract Data

# COMMAND ----------

# MAGIC %run ./notebooks/ingestion/02_Ingestion

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 2: Validate Data

# COMMAND ----------

# MAGIC %run ./notebooks/quality/03_Quality_Checks

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 3: Transform Data

# COMMAND ----------

# MAGIC %run ./notebooks/transformation/04_Transformation

# COMMAND ----------

# MAGIC %md
# MAGIC ## Finalize Execution

# COMMAND ----------

# Update execution log
completed_at = datetime.now()
duration = (completed_at - started_at).total_seconds()

# Get row counts
rows_written = spark.table(TARGET_TABLE).count()

spark.sql(f"""
    UPDATE _use_case_execution_log
    SET
        completed_at = CURRENT_TIMESTAMP(),
        status = 'SUCCESS',
        rows_written = {{rows_written}}
    WHERE execution_id = '{{execution_id}}'
""")

print(f"Execution completed: {{execution_id}}")
print(f"Duration: {{duration:.2f}} seconds")
print(f"Rows written: {{rows_written}}")
'''


# Convenience function for use in other modules
def generate_use_case_artifacts(
    use_case_id: str,
    catalog: str,
    schema: str,
    use_case_data: Dict = None
) -> Dict[str, str]:
    """
    Generate all artifacts for a use case

    Returns dictionary with artifact names and content.
    """
    generator = ArtifactGenerator(catalog, schema)

    return {
        'schema.sql': generator.generate_schema_ddl(use_case_id, use_case_data),
        'pipeline.py': generator.generate_dlt_pipeline(use_case_id, use_case_data),
        'config.yaml': generator.generate_pipeline_config(use_case_id, use_case_data),
        'orchestration.py': generator.generate_orchestration_notebook(use_case_id, use_case_data)
    }


if __name__ == "__main__":
    # Test generation
    generator = ArtifactGenerator("nidata_dev", "test_schema")

    test_data = {
        'target_table': 'customer_orders',
        'table_type': 'Fact',
        'partition_key': 'order_date',
        'clustering_keys': 'customer_id, order_id',
        'scd_type': 'Type 1',
        'data_quality_rules': [
            {'rule_name': 'not_null_order_id', 'rule_type': 'COMPLETENESS', 'rule_logic': 'order_id IS NOT NULL'}
        ]
    }

    ddl = generator.generate_schema_ddl("UC_TEST_001", test_data)
    print(ddl[:1000])
    print("...")
    print("Artifact generation successful!")
