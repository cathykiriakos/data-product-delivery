-- ============================================================================
-- NiData Databricks Unity Catalog Schema
-- Delta Lake tables with full metadata, PK/FK constraints, and column comments
-- ============================================================================
-- Platform: Databricks with Unity Catalog
-- Format: Delta Lake
-- Features: Change Data Feed, Auto Optimize, Deletion Vectors, PK/FK Constraints
-- ============================================================================
--
-- IMPORTANT: Unity Catalog PK/FK constraints are DECLARATIVE (NOT ENFORCED)
-- They provide metadata for query optimization and documentation purposes.
-- Application-level validation is still required for data integrity.
-- ============================================================================

-- Note: Run 01_create_catalog.sql first to create the catalog and schemas

-- ============================================================================
-- REFERENCE TABLES (Lookup Data)
-- ============================================================================

-- Priority Levels Reference Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.ref_priority_levels (
    priority_code STRING NOT NULL COMMENT 'Unique priority identifier code',
    priority_name STRING NOT NULL COMMENT 'Display name for the priority level',
    priority_order INT NOT NULL COMMENT 'Sort order for display (1=highest)',
    sla_days INT NOT NULL COMMENT 'Service level agreement days for this priority',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this priority level is active',
    display_color STRING COMMENT 'Hex color code for UI display',
    description STRING COMMENT 'Detailed description of the priority level',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_ref_priority_levels PRIMARY KEY (priority_code) NOT ENFORCED
)
USING DELTA
COMMENT 'Reference table for priority levels used across the application'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Status Types Reference Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.ref_status_types (
    status_code STRING NOT NULL COMMENT 'Unique status identifier code',
    status_name STRING NOT NULL COMMENT 'Display name for the status',
    status_category STRING NOT NULL COMMENT 'Category grouping (WORKING, APPROVED, COMPLETED, PAUSED, CANCELLED)',
    next_statuses STRING COMMENT 'JSON array of valid next status codes',
    requires_approval BOOLEAN DEFAULT FALSE COMMENT 'Whether transition requires approval',
    is_terminal BOOLEAN DEFAULT FALSE COMMENT 'Whether this is a final status',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this status is active',
    sort_order INT NOT NULL COMMENT 'Sort order for display',
    display_color STRING COMMENT 'Hex color code for UI display',
    description STRING COMMENT 'Detailed description of the status',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_ref_status_types PRIMARY KEY (status_code) NOT ENFORCED
)
USING DELTA
COMMENT 'Reference table for workflow status types and transitions'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Use Case Types Reference Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.ref_use_case_types (
    type_code STRING NOT NULL COMMENT 'Unique use case type code',
    type_name STRING NOT NULL COMMENT 'Display name for the use case type',
    type_category STRING NOT NULL COMMENT 'Category grouping (ETL, ANALYTICS, MIGRATION, STREAMING, INTEGRATION)',
    description STRING COMMENT 'Detailed description of the use case type',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this type is active',
    complexity_weight DECIMAL(3,1) DEFAULT 1.0 COMMENT 'Complexity multiplier for effort estimation',
    avg_duration_days INT COMMENT 'Average duration in days for this type',
    display_icon STRING COMMENT 'Icon identifier for UI display',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_ref_use_case_types PRIMARY KEY (type_code) NOT ENFORCED
)
USING DELTA
COMMENT 'Reference table for use case types and their characteristics'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Complexity Levels Reference Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.ref_complexity_levels (
    complexity_code STRING NOT NULL COMMENT 'Unique complexity level code',
    complexity_name STRING NOT NULL COMMENT 'Display name for the complexity level',
    complexity_order INT NOT NULL COMMENT 'Sort order (1=simplest)',
    effort_multiplier DECIMAL(3,1) NOT NULL COMMENT 'Effort estimation multiplier',
    description STRING COMMENT 'Detailed description of the complexity level',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this level is active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_ref_complexity_levels PRIMARY KEY (complexity_code) NOT ENFORCED
)
USING DELTA
COMMENT 'Reference table for complexity levels used in effort estimation'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Data Quality Rule Types Reference Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.ref_dq_rule_types (
    rule_type_code STRING NOT NULL COMMENT 'Unique rule type code',
    rule_type_name STRING NOT NULL COMMENT 'Display name for the rule type',
    rule_category STRING NOT NULL COMMENT 'Category (COMPLETENESS, UNIQUENESS, VALIDITY, CONSISTENCY, ACCURACY, TIMELINESS)',
    description STRING COMMENT 'Detailed description of the rule type',
    validation_function STRING COMMENT 'Name of validation function to apply',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this rule type is active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_ref_dq_rule_types PRIMARY KEY (rule_type_code) NOT ENFORCED
)
USING DELTA
COMMENT 'Reference table for data quality rule types and validation functions'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Business Domains Reference Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.ref_business_domains (
    domain_code STRING NOT NULL COMMENT 'Unique business domain code',
    domain_name STRING NOT NULL COMMENT 'Display name for the domain',
    domain_category STRING COMMENT 'Category grouping (REVENUE, CORPORATE, OPERATIONAL)',
    description STRING COMMENT 'Detailed description of the business domain',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this domain is active',
    sort_order INT NOT NULL COMMENT 'Sort order for display',
    is_system BOOLEAN DEFAULT FALSE COMMENT 'System domains cannot be deleted by users',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    created_by STRING COMMENT 'User who created the record',
    updated_by STRING COMMENT 'User who last updated the record',
    CONSTRAINT pk_ref_business_domains PRIMARY KEY (domain_code) NOT ENFORCED
)
USING DELTA
COMMENT 'Reference table for business domains and organizational areas'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- USE CASE MANAGEMENT TABLES
-- ============================================================================

-- Use Case Master Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.use_case_master (
    use_case_id STRING NOT NULL COMMENT 'Unique use case identifier',
    use_case_name STRING NOT NULL COMMENT 'Descriptive name of the use case',
    use_case_type_code STRING COMMENT 'FK to ref_use_case_types.type_code',
    priority_code STRING COMMENT 'FK to ref_priority_levels.priority_code',
    status_code STRING COMMENT 'FK to ref_status_types.status_code',
    complexity_code STRING COMMENT 'FK to ref_complexity_levels.complexity_code',
    business_domain_code STRING COMMENT 'FK to ref_business_domains.domain_code',
    business_unit STRING COMMENT 'Owning business unit or department',
    project_code STRING COMMENT 'Associated project code if applicable',
    estimated_effort_hours DECIMAL(10,2) COMMENT 'Estimated effort in hours',
    actual_effort_hours DECIMAL(10,2) COMMENT 'Actual effort spent in hours',
    estimated_start_date DATE COMMENT 'Planned start date',
    estimated_end_date DATE COMMENT 'Planned end date',
    actual_start_date DATE COMMENT 'Actual start date',
    actual_end_date DATE COMMENT 'Actual completion date',
    business_justification STRING COMMENT 'Business case and justification',
    executive_summary STRING COMMENT 'High-level summary for executives',
    success_criteria STRING COMMENT 'Criteria for measuring success',
    risks_and_dependencies STRING COMMENT 'Known risks and dependencies',
    created_by STRING COMMENT 'User who created the use case',
    updated_by STRING COMMENT 'User who last updated the use case',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_use_case_master PRIMARY KEY (use_case_id) NOT ENFORCED,
    CONSTRAINT fk_ucm_type FOREIGN KEY (use_case_type_code) REFERENCES {catalog}.{use_cases_schema}.ref_use_case_types(type_code) NOT ENFORCED,
    CONSTRAINT fk_ucm_priority FOREIGN KEY (priority_code) REFERENCES {catalog}.{use_cases_schema}.ref_priority_levels(priority_code) NOT ENFORCED,
    CONSTRAINT fk_ucm_status FOREIGN KEY (status_code) REFERENCES {catalog}.{use_cases_schema}.ref_status_types(status_code) NOT ENFORCED,
    CONSTRAINT fk_ucm_complexity FOREIGN KEY (complexity_code) REFERENCES {catalog}.{use_cases_schema}.ref_complexity_levels(complexity_code) NOT ENFORCED,
    CONSTRAINT fk_ucm_domain FOREIGN KEY (business_domain_code) REFERENCES {catalog}.{use_cases_schema}.ref_business_domains(domain_code) NOT ENFORCED
)
USING DELTA
COMMENT 'Master table for all use cases - central entity for data ingestion tracking'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Use Case Details Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.use_case_details (
    detail_id STRING NOT NULL COMMENT 'Unique detail record identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id',
    detail_type STRING NOT NULL COMMENT 'Type of detail (e.g., NOTE, ATTACHMENT, LINK)',
    detail_key STRING NOT NULL COMMENT 'Key identifier within the detail type',
    detail_value STRING COMMENT 'Value or content of the detail',
    display_order INT COMMENT 'Order for display purposes',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this detail is active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_use_case_details PRIMARY KEY (detail_id) NOT ENFORCED,
    CONSTRAINT fk_ucd_use_case FOREIGN KEY (use_case_id) REFERENCES {catalog}.{use_cases_schema}.use_case_master(use_case_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Extended details and metadata for use cases'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- REQUIREMENTS TABLES
-- ============================================================================

-- Functional Requirements Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.functional_requirements (
    requirement_id STRING NOT NULL COMMENT 'Unique requirement identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id',
    requirement_code STRING NOT NULL COMMENT 'Human-readable requirement code (e.g., FR-001)',
    requirement_name STRING NOT NULL COMMENT 'Short name for the requirement',
    requirement_description STRING COMMENT 'Detailed description of the requirement',
    requirement_category STRING COMMENT 'Category (e.g., DATA_EXTRACTION, TRANSFORMATION, LOADING)',
    priority_code STRING COMMENT 'FK to ref_priority_levels.priority_code',
    status_code STRING COMMENT 'FK to ref_status_types.status_code',
    acceptance_criteria STRING COMMENT 'Criteria for accepting the requirement as complete',
    test_scenarios STRING COMMENT 'Test scenarios to validate the requirement',
    dependencies STRING COMMENT 'Dependencies on other requirements or systems',
    is_mandatory BOOLEAN DEFAULT TRUE COMMENT 'Whether this is a mandatory requirement',
    created_by STRING COMMENT 'User who created the requirement',
    updated_by STRING COMMENT 'User who last updated the requirement',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_functional_requirements PRIMARY KEY (requirement_id) NOT ENFORCED,
    CONSTRAINT fk_fr_use_case FOREIGN KEY (use_case_id) REFERENCES {catalog}.{use_cases_schema}.use_case_master(use_case_id) NOT ENFORCED,
    CONSTRAINT fk_fr_priority FOREIGN KEY (priority_code) REFERENCES {catalog}.{use_cases_schema}.ref_priority_levels(priority_code) NOT ENFORCED,
    CONSTRAINT fk_fr_status FOREIGN KEY (status_code) REFERENCES {catalog}.{use_cases_schema}.ref_status_types(status_code) NOT ENFORCED
)
USING DELTA
COMMENT 'Functional requirements for data ingestion use cases'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Non-Functional Requirements Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.nonfunctional_requirements (
    requirement_id STRING NOT NULL COMMENT 'Unique requirement identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id',
    requirement_code STRING NOT NULL COMMENT 'Human-readable requirement code (e.g., NFR-001)',
    requirement_name STRING NOT NULL COMMENT 'Short name for the requirement',
    requirement_description STRING COMMENT 'Detailed description of the requirement',
    requirement_type STRING COMMENT 'Type (PERFORMANCE, SECURITY, SCALABILITY, RELIABILITY, etc.)',
    metric_name STRING COMMENT 'Name of the metric to measure',
    target_value STRING COMMENT 'Target value for the metric',
    current_value STRING COMMENT 'Current measured value',
    measurement_method STRING COMMENT 'How the metric is measured',
    priority_code STRING COMMENT 'FK to ref_priority_levels.priority_code',
    status_code STRING COMMENT 'FK to ref_status_types.status_code',
    created_by STRING COMMENT 'User who created the requirement',
    updated_by STRING COMMENT 'User who last updated the requirement',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_nonfunctional_requirements PRIMARY KEY (requirement_id) NOT ENFORCED,
    CONSTRAINT fk_nfr_use_case FOREIGN KEY (use_case_id) REFERENCES {catalog}.{use_cases_schema}.use_case_master(use_case_id) NOT ENFORCED,
    CONSTRAINT fk_nfr_priority FOREIGN KEY (priority_code) REFERENCES {catalog}.{use_cases_schema}.ref_priority_levels(priority_code) NOT ENFORCED,
    CONSTRAINT fk_nfr_status FOREIGN KEY (status_code) REFERENCES {catalog}.{use_cases_schema}.ref_status_types(status_code) NOT ENFORCED
)
USING DELTA
COMMENT 'Non-functional requirements (performance, security, etc.) for use cases'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- DATA SOURCE TABLES
-- ============================================================================

-- Source Systems Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.source_systems (
    system_id STRING NOT NULL COMMENT 'Unique source system identifier',
    system_name STRING NOT NULL COMMENT 'Name of the source system',
    system_type STRING COMMENT 'Type (DATABASE, FILE_SYSTEM, API, STREAM, etc.)',
    system_vendor STRING COMMENT 'Vendor or provider name',
    system_version STRING COMMENT 'Version of the system',
    connection_type STRING COMMENT 'Connection method (JDBC, ODBC, REST, etc.)',
    host_name STRING COMMENT 'Hostname or endpoint URL',
    port INT COMMENT 'Port number for connection',
    database_name STRING COMMENT 'Database name if applicable',
    schema_name STRING COMMENT 'Schema name if applicable',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this system is active',
    supports_cdc BOOLEAN DEFAULT FALSE COMMENT 'Whether CDC is supported',
    data_owner STRING COMMENT 'Business owner of the data',
    technical_contact STRING COMMENT 'Technical contact person',
    description STRING COMMENT 'Detailed description of the source system',
    created_by STRING COMMENT 'User who created the record',
    updated_by STRING COMMENT 'User who last updated the record',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_source_systems PRIMARY KEY (system_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Registry of source systems for data ingestion'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Source Tables Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.source_tables (
    source_table_id STRING NOT NULL COMMENT 'Unique source table identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id',
    system_id STRING NOT NULL COMMENT 'FK to source_systems.system_id',
    schema_name STRING COMMENT 'Schema containing the table',
    table_name STRING NOT NULL COMMENT 'Name of the source table',
    table_type STRING COMMENT 'Type (TABLE, VIEW, FILE, API_ENDPOINT)',
    estimated_row_count BIGINT COMMENT 'Estimated number of rows',
    estimated_size_gb DECIMAL(10,2) COMMENT 'Estimated size in GB',
    refresh_frequency STRING COMMENT 'How often data is refreshed',
    extraction_method STRING COMMENT 'Extraction method (FULL, INCREMENTAL, CDC)',
    key_columns STRING COMMENT 'JSON array of key column names',
    partition_columns STRING COMMENT 'JSON array of partition column names',
    filter_criteria STRING COMMENT 'Filter criteria for extraction',
    data_retention_days INT COMMENT 'Data retention period in days',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this table is active for ingestion',
    description STRING COMMENT 'Detailed description of the source table',
    created_by STRING COMMENT 'User who created the record',
    updated_by STRING COMMENT 'User who last updated the record',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_source_tables PRIMARY KEY (source_table_id) NOT ENFORCED,
    CONSTRAINT fk_st_use_case FOREIGN KEY (use_case_id) REFERENCES {catalog}.{use_cases_schema}.use_case_master(use_case_id) NOT ENFORCED,
    CONSTRAINT fk_st_system FOREIGN KEY (system_id) REFERENCES {catalog}.{use_cases_schema}.source_systems(system_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Source tables identified for data ingestion'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Source Columns Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.source_columns (
    column_id STRING NOT NULL COMMENT 'Unique column identifier',
    source_table_id STRING NOT NULL COMMENT 'FK to source_tables.source_table_id',
    column_name STRING NOT NULL COMMENT 'Name of the column',
    data_type STRING NOT NULL COMMENT 'Data type of the column',
    max_length INT COMMENT 'Maximum length for string types',
    precision_value INT COMMENT 'Precision for numeric types',
    scale_value INT COMMENT 'Scale for numeric types',
    is_nullable BOOLEAN DEFAULT TRUE COMMENT 'Whether the column allows nulls',
    is_primary_key BOOLEAN DEFAULT FALSE COMMENT 'Whether this is a primary key column',
    is_foreign_key BOOLEAN DEFAULT FALSE COMMENT 'Whether this is a foreign key column',
    default_value STRING COMMENT 'Default value for the column',
    column_description STRING COMMENT 'Business description of the column',
    sample_values STRING COMMENT 'JSON array of sample values',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_source_columns PRIMARY KEY (column_id) NOT ENFORCED,
    CONSTRAINT fk_sc_source_table FOREIGN KEY (source_table_id) REFERENCES {catalog}.{use_cases_schema}.source_tables(source_table_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Column metadata for source tables'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- TARGET SCHEMA TABLES
-- ============================================================================

-- Target Tables Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.target_tables (
    target_table_id STRING NOT NULL COMMENT 'Unique target table identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id',
    catalog_name STRING COMMENT 'Unity Catalog name',
    schema_name STRING COMMENT 'Schema name in Unity Catalog',
    table_name STRING NOT NULL COMMENT 'Name of the target table',
    table_type STRING COMMENT 'Format (DELTA, PARQUET, ICEBERG)',
    storage_location STRING COMMENT 'Storage location path',
    partition_columns STRING COMMENT 'JSON array of partition column names',
    clustering_columns STRING COMMENT 'JSON array of clustering column names (Z-ORDER)',
    table_properties STRING COMMENT 'JSON object of Delta table properties',
    retention_days INT COMMENT 'Data retention period in days',
    enable_cdf BOOLEAN DEFAULT FALSE COMMENT 'Enable Change Data Feed',
    enable_auto_optimize BOOLEAN DEFAULT TRUE COMMENT 'Enable auto optimization',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this table is active',
    description STRING COMMENT 'Detailed description of the target table',
    created_by STRING COMMENT 'User who created the record',
    updated_by STRING COMMENT 'User who last updated the record',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_target_tables PRIMARY KEY (target_table_id) NOT ENFORCED,
    CONSTRAINT fk_tt_use_case FOREIGN KEY (use_case_id) REFERENCES {catalog}.{use_cases_schema}.use_case_master(use_case_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Target tables for data landing and storage'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Target Columns Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.target_columns (
    column_id STRING NOT NULL COMMENT 'Unique column identifier',
    target_table_id STRING NOT NULL COMMENT 'FK to target_tables.target_table_id',
    column_name STRING NOT NULL COMMENT 'Name of the column',
    data_type STRING NOT NULL COMMENT 'Databricks SQL data type',
    max_length INT COMMENT 'Maximum length for string types',
    precision_value INT COMMENT 'Precision for numeric types',
    scale_value INT COMMENT 'Scale for numeric types',
    is_nullable BOOLEAN DEFAULT TRUE COMMENT 'Whether the column allows nulls',
    is_primary_key BOOLEAN DEFAULT FALSE COMMENT 'Whether this is part of primary key',
    default_value STRING COMMENT 'Default value expression',
    column_description STRING COMMENT 'Business description of the column',
    business_definition STRING COMMENT 'Business glossary definition',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_target_columns PRIMARY KEY (column_id) NOT ENFORCED,
    CONSTRAINT fk_tc_target_table FOREIGN KEY (target_table_id) REFERENCES {catalog}.{use_cases_schema}.target_tables(target_table_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Column definitions for target tables'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- DATA QUALITY TABLES
-- ============================================================================

-- Data Quality Rules Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.data_quality_rules (
    rule_id STRING NOT NULL COMMENT 'Unique rule identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id',
    rule_name STRING NOT NULL COMMENT 'Descriptive name for the rule',
    rule_type_code STRING COMMENT 'FK to ref_dq_rule_types.rule_type_code',
    target_table_id STRING COMMENT 'FK to target_tables.target_table_id',
    target_column STRING COMMENT 'Column to validate (if column-level rule)',
    rule_definition STRING NOT NULL COMMENT 'Human-readable rule definition',
    rule_sql STRING COMMENT 'SQL expression for validation',
    threshold_value DECIMAL(10,2) COMMENT 'Threshold for rule pass/fail',
    severity_level STRING COMMENT 'Severity (CRITICAL, HIGH, MEDIUM, LOW)',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this rule is active',
    failure_action STRING COMMENT 'Action on failure (FAIL, WARN, LOG)',
    description STRING COMMENT 'Detailed description of the rule',
    created_by STRING COMMENT 'User who created the rule',
    updated_by STRING COMMENT 'User who last updated the rule',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_data_quality_rules PRIMARY KEY (rule_id) NOT ENFORCED,
    CONSTRAINT fk_dqr_use_case FOREIGN KEY (use_case_id) REFERENCES {catalog}.{use_cases_schema}.use_case_master(use_case_id) NOT ENFORCED,
    CONSTRAINT fk_dqr_rule_type FOREIGN KEY (rule_type_code) REFERENCES {catalog}.{use_cases_schema}.ref_dq_rule_types(rule_type_code) NOT ENFORCED,
    CONSTRAINT fk_dqr_target_table FOREIGN KEY (target_table_id) REFERENCES {catalog}.{use_cases_schema}.target_tables(target_table_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Data quality rules for validation and monitoring'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Data Quality Execution Log Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.dq_execution_log (
    execution_id STRING NOT NULL COMMENT 'Unique execution identifier',
    rule_id STRING NOT NULL COMMENT 'FK to data_quality_rules.rule_id',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id',
    execution_timestamp TIMESTAMP NOT NULL COMMENT 'When the rule was executed',
    records_checked BIGINT COMMENT 'Number of records checked',
    records_passed BIGINT COMMENT 'Number of records that passed',
    records_failed BIGINT COMMENT 'Number of records that failed',
    pass_rate DECIMAL(5,2) COMMENT 'Percentage of records that passed',
    execution_status STRING COMMENT 'Status (SUCCESS, FAILED, ERROR)',
    error_message STRING COMMENT 'Error message if execution failed',
    execution_duration_ms INT COMMENT 'Execution duration in milliseconds',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    CONSTRAINT pk_dq_execution_log PRIMARY KEY (execution_id) NOT ENFORCED,
    CONSTRAINT fk_dqe_rule FOREIGN KEY (rule_id) REFERENCES {catalog}.{use_cases_schema}.data_quality_rules(rule_id) NOT ENFORCED,
    CONSTRAINT fk_dqe_use_case FOREIGN KEY (use_case_id) REFERENCES {catalog}.{use_cases_schema}.use_case_master(use_case_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Execution history for data quality rules'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- TRANSFORMATION TABLES
-- ============================================================================

-- Transformation Rules Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.transformation_rules (
    transformation_id STRING NOT NULL COMMENT 'Unique transformation identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id',
    transformation_name STRING NOT NULL COMMENT 'Descriptive name for the transformation',
    transformation_type STRING COMMENT 'Type (MAPPING, CALCULATION, AGGREGATION, LOOKUP, etc.)',
    source_table_id STRING COMMENT 'FK to source_tables.source_table_id',
    source_column STRING COMMENT 'Source column name',
    target_table_id STRING COMMENT 'FK to target_tables.target_table_id',
    target_column STRING COMMENT 'Target column name',
    transformation_logic STRING NOT NULL COMMENT 'Business logic description',
    transformation_sql STRING COMMENT 'SQL expression for the transformation',
    business_rule STRING COMMENT 'Business rule reference',
    priority_order INT COMMENT 'Order of transformation execution',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this transformation is active',
    description STRING COMMENT 'Detailed description',
    created_by STRING COMMENT 'User who created the transformation',
    updated_by STRING COMMENT 'User who last updated the transformation',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_transformation_rules PRIMARY KEY (transformation_id) NOT ENFORCED,
    CONSTRAINT fk_tr_use_case FOREIGN KEY (use_case_id) REFERENCES {catalog}.{use_cases_schema}.use_case_master(use_case_id) NOT ENFORCED,
    CONSTRAINT fk_tr_source_table FOREIGN KEY (source_table_id) REFERENCES {catalog}.{use_cases_schema}.source_tables(source_table_id) NOT ENFORCED,
    CONSTRAINT fk_tr_target_table FOREIGN KEY (target_table_id) REFERENCES {catalog}.{use_cases_schema}.target_tables(target_table_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Transformation rules for source to target mapping'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- STAKEHOLDER TABLES
-- ============================================================================

-- Stakeholders Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.stakeholders (
    stakeholder_id STRING NOT NULL COMMENT 'Unique stakeholder identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id',
    stakeholder_name STRING NOT NULL COMMENT 'Full name of the stakeholder',
    stakeholder_email STRING NOT NULL COMMENT 'Email address',
    stakeholder_role STRING COMMENT 'Role in the project',
    stakeholder_type STRING COMMENT 'Type (BUSINESS, TECHNICAL, EXECUTIVE)',
    organization STRING COMMENT 'Organization or company',
    department STRING COMMENT 'Department within organization',
    is_primary_contact BOOLEAN DEFAULT FALSE COMMENT 'Whether this is the primary contact',
    is_approver BOOLEAN DEFAULT FALSE COMMENT 'Whether this person can approve',
    notification_preference STRING COMMENT 'Notification preference (EMAIL, TEAMS, SLACK)',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_stakeholders PRIMARY KEY (stakeholder_id) NOT ENFORCED,
    CONSTRAINT fk_sh_use_case FOREIGN KEY (use_case_id) REFERENCES {catalog}.{use_cases_schema}.use_case_master(use_case_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Stakeholders associated with use cases'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- AI AGENT TABLES (in orchestration schema)
-- ============================================================================

-- Agent Executions Table
CREATE TABLE IF NOT EXISTS {catalog}.{orchestration_schema}.agent_executions (
    execution_id STRING NOT NULL COMMENT 'Unique execution identifier',
    use_case_id STRING COMMENT 'FK to use_case_master.use_case_id (cross-schema)',
    agent_name STRING NOT NULL COMMENT 'Name of the agent',
    agent_type STRING NOT NULL COMMENT 'Type of agent (REQUIREMENTS_ANALYZER, CODE_GENERATOR, etc.)',
    execution_status STRING COMMENT 'Status (RUNNING, COMPLETED, FAILED)',
    input_prompt STRING COMMENT 'Input prompt sent to the agent',
    output_result STRING COMMENT 'Output from the agent',
    tokens_used INT COMMENT 'Number of tokens consumed',
    cost_usd DECIMAL(10,4) COMMENT 'Cost in USD',
    execution_start_time TIMESTAMP NOT NULL COMMENT 'Start timestamp',
    execution_end_time TIMESTAMP COMMENT 'End timestamp',
    execution_duration_ms INT COMMENT 'Duration in milliseconds',
    error_message STRING COMMENT 'Error message if failed',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    CONSTRAINT pk_agent_executions PRIMARY KEY (execution_id) NOT ENFORCED
)
USING DELTA
COMMENT 'AI agent execution history and tracking'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Agent Artifacts Table
CREATE TABLE IF NOT EXISTS {catalog}.{orchestration_schema}.agent_artifacts (
    artifact_id STRING NOT NULL COMMENT 'Unique artifact identifier',
    execution_id STRING NOT NULL COMMENT 'FK to agent_executions.execution_id',
    artifact_type STRING NOT NULL COMMENT 'Type (CODE, DOCUMENTATION, TEST, DESIGN, etc.)',
    artifact_name STRING NOT NULL COMMENT 'Name of the artifact',
    artifact_content STRING COMMENT 'Content of the artifact',
    artifact_path STRING COMMENT 'Storage path in Unity Catalog volume',
    file_size_bytes BIGINT COMMENT 'Size in bytes',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    CONSTRAINT pk_agent_artifacts PRIMARY KEY (artifact_id) NOT ENFORCED,
    CONSTRAINT fk_aa_execution FOREIGN KEY (execution_id) REFERENCES {catalog}.{orchestration_schema}.agent_executions(execution_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Artifacts generated by AI agents'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- REPORT INTEGRATION TABLES (in reports schema)
-- ============================================================================

-- Report Catalog Table
CREATE TABLE IF NOT EXISTS {catalog}.{reports_schema}.report_catalog (
    report_id STRING NOT NULL COMMENT 'Unique report identifier',
    report_name STRING NOT NULL COMMENT 'Name of the report',
    report_type STRING COMMENT 'Type (TABLEAU, POWERBI, LOOKER, DATABRICKS_SQL)',
    report_url STRING COMMENT 'URL to access the report',
    business_domain_code STRING COMMENT 'FK to ref_business_domains.domain_code (cross-schema)',
    report_owner STRING COMMENT 'Owner of the report',
    refresh_frequency STRING COMMENT 'How often the report refreshes',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether the report is active',
    description STRING COMMENT 'Description of the report',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_report_catalog PRIMARY KEY (report_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Catalog of reports across the organization'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Report Data Lineage Table
CREATE TABLE IF NOT EXISTS {catalog}.{reports_schema}.report_lineage (
    lineage_id STRING NOT NULL COMMENT 'Unique lineage identifier',
    report_id STRING NOT NULL COMMENT 'FK to report_catalog.report_id',
    source_table_id STRING COMMENT 'FK to source_tables.source_table_id (cross-schema)',
    target_table_id STRING COMMENT 'FK to target_tables.target_table_id (cross-schema)',
    lineage_type STRING COMMENT 'Type (DIRECT, INDIRECT, CALCULATED)',
    transformation_path STRING COMMENT 'JSON array of transformation steps',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_report_lineage PRIMARY KEY (lineage_id) NOT ENFORCED,
    CONSTRAINT fk_rl_report FOREIGN KEY (report_id) REFERENCES {catalog}.{reports_schema}.report_catalog(report_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Data lineage tracking for reports'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- AUDIT AND WORKFLOW TABLES (in orchestration schema)
-- ============================================================================

-- Audit Log Table
CREATE TABLE IF NOT EXISTS {catalog}.{orchestration_schema}.audit_log (
    audit_id STRING NOT NULL COMMENT 'Unique audit record identifier',
    table_name STRING NOT NULL COMMENT 'Name of the table that was modified',
    record_id STRING NOT NULL COMMENT 'ID of the record that was modified',
    action_type STRING NOT NULL COMMENT 'Action (INSERT, UPDATE, DELETE)',
    old_values STRING COMMENT 'JSON of old values before change',
    new_values STRING COMMENT 'JSON of new values after change',
    changed_by STRING NOT NULL COMMENT 'User who made the change',
    changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'When the change occurred',
    change_reason STRING COMMENT 'Reason for the change',
    CONSTRAINT pk_audit_log PRIMARY KEY (audit_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Audit trail for all data changes'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Workflow State Table
CREATE TABLE IF NOT EXISTS {catalog}.{orchestration_schema}.workflow_state (
    state_id STRING NOT NULL COMMENT 'Unique state identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id (cross-schema)',
    current_step STRING NOT NULL COMMENT 'Current workflow step',
    current_status STRING NOT NULL COMMENT 'Status of current step',
    assigned_to STRING COMMENT 'User assigned to this step',
    due_date DATE COMMENT 'Due date for completion',
    state_data STRING COMMENT 'JSON object with workflow state data',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_workflow_state PRIMARY KEY (state_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Workflow state tracking for use cases'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Approvals Table
CREATE TABLE IF NOT EXISTS {catalog}.{orchestration_schema}.approvals (
    approval_id STRING NOT NULL COMMENT 'Unique approval identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id (cross-schema)',
    approval_type STRING NOT NULL COMMENT 'Type of approval required',
    approver_id STRING NOT NULL COMMENT 'ID of the approver',
    approval_status STRING NOT NULL COMMENT 'Status (PENDING, APPROVED, REJECTED)',
    approval_comments STRING COMMENT 'Comments from approver',
    requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'When approval was requested',
    responded_at TIMESTAMP COMMENT 'When approver responded',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    CONSTRAINT pk_approvals PRIMARY KEY (approval_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Approval tracking for use case workflow'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- END OF SCHEMA DEFINITION
-- ============================================================================
