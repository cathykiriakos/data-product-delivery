-- ============================================================================
-- NiData Intake Gate Schema Extension
-- Additional tables for Many-to-Many relationships and Validation tracking
-- ============================================================================
-- Purpose: Support the Use Case Intake Gate functionality with:
--   1. Business Units reference table
--   2. Data Implementation master table
--   3. Many-to-Many junction table (Use Case <-> Implementation)
--   4. Intake validation tracking tables
--   5. Completion scoring tables
-- ============================================================================

-- ============================================================================
-- REFERENCE TABLES
-- ============================================================================

-- Business Units Reference Table
-- Supports hierarchical business unit structure for multi-BU implementations
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.ref_business_units (
    unit_code STRING NOT NULL COMMENT 'Unique business unit code (e.g., CORP_BANKING, RETAIL)',
    unit_name STRING NOT NULL COMMENT 'Display name for the business unit',
    parent_unit_code STRING COMMENT 'FK to parent unit for hierarchy',
    unit_type STRING COMMENT 'Type (DIVISION, DEPARTMENT, TEAM, LOB)',
    region STRING COMMENT 'Geographic region if applicable',
    cost_center STRING COMMENT 'Cost center code for billing',
    data_steward STRING COMMENT 'Primary data steward for this unit',
    technical_contact STRING COMMENT 'Technical contact person',
    description STRING COMMENT 'Detailed description of the business unit',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this unit is active',
    sort_order INT DEFAULT 100 COMMENT 'Sort order for display',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    created_by STRING COMMENT 'User who created the record',
    updated_by STRING COMMENT 'User who last updated the record',
    CONSTRAINT pk_ref_business_units PRIMARY KEY (unit_code) NOT ENFORCED,
    CONSTRAINT fk_rbu_parent FOREIGN KEY (parent_unit_code)
        REFERENCES {catalog}.{use_cases_schema}.ref_business_units(unit_code) NOT ENFORCED
)
USING DELTA
COMMENT 'Reference table for business units and organizational hierarchy'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Implementation Types Reference Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.ref_implementation_types (
    type_code STRING NOT NULL COMMENT 'Unique implementation type code',
    type_name STRING NOT NULL COMMENT 'Display name for the type',
    type_category STRING COMMENT 'Category (DATA_LAKE, DATA_WAREHOUSE, DATA_MART, REPORT, STREAM)',
    description STRING COMMENT 'Detailed description',
    typical_latency STRING COMMENT 'Typical data latency (REAL_TIME, NEAR_REAL_TIME, BATCH)',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this type is active',
    sort_order INT DEFAULT 100 COMMENT 'Sort order for display',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    CONSTRAINT pk_ref_implementation_types PRIMARY KEY (type_code) NOT ENFORCED
)
USING DELTA
COMMENT 'Reference table for data implementation types'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Validation Rule Types Reference Table
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.ref_validation_rule_types (
    rule_type_code STRING NOT NULL COMMENT 'Unique validation rule type code',
    rule_type_name STRING NOT NULL COMMENT 'Display name for the rule type',
    rule_category STRING COMMENT 'Category (MANDATORY_GATE, SECTION_VALIDATION, FIELD_VALIDATION)',
    severity STRING COMMENT 'Default severity (CRITICAL, ERROR, WARNING, INFO)',
    is_blocking BOOLEAN DEFAULT FALSE COMMENT 'Whether failing this rule blocks submission',
    description STRING COMMENT 'Detailed description',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this rule type is active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    CONSTRAINT pk_ref_validation_rule_types PRIMARY KEY (rule_type_code) NOT ENFORCED
)
USING DELTA
COMMENT 'Reference table for intake validation rule types'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- DATA IMPLEMENTATION TABLES
-- ============================================================================

-- Data Implementation Master Table
-- Represents a specific data implementation (target) that can serve multiple use cases
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.data_implementation (
    implementation_id STRING NOT NULL COMMENT 'Unique implementation identifier',
    implementation_name STRING NOT NULL COMMENT 'Descriptive name for the implementation',
    implementation_type_code STRING COMMENT 'FK to ref_implementation_types.type_code',
    target_catalog STRING COMMENT 'Unity Catalog name for the target',
    target_schema STRING COMMENT 'Schema name for the target',
    target_table_prefix STRING COMMENT 'Naming prefix for target tables',
    storage_location STRING COMMENT 'Storage location path',
    data_classification STRING COMMENT 'Data classification level (PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED)',
    refresh_schedule STRING COMMENT 'Cron expression for refresh schedule',
    retention_policy STRING COMMENT 'Data retention policy description',
    owner_team STRING COMMENT 'Owning team or squad',
    description STRING COMMENT 'Detailed description of the implementation',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this implementation is active',
    created_by STRING COMMENT 'User who created the record',
    updated_by STRING COMMENT 'User who last updated the record',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_data_implementation PRIMARY KEY (implementation_id) NOT ENFORCED,
    CONSTRAINT fk_di_type FOREIGN KEY (implementation_type_code)
        REFERENCES {catalog}.{use_cases_schema}.ref_implementation_types(type_code) NOT ENFORCED
)
USING DELTA
COMMENT 'Master table for data implementations (target destinations)'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- MANY-TO-MANY JUNCTION TABLE
-- ============================================================================

-- Use Case to Implementation Mapping (Junction Table)
-- Enables a single Business Use Case to map to multiple Data Implementations
-- across different business units
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.use_case_implementation (
    mapping_id STRING NOT NULL COMMENT 'Unique mapping identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id',
    implementation_id STRING NOT NULL COMMENT 'FK to data_implementation.implementation_id',
    business_unit_code STRING NOT NULL COMMENT 'FK to ref_business_units.unit_code',
    mapping_type STRING COMMENT 'Type of mapping (PRIMARY, SECONDARY, DERIVED, REPLICATED)',
    is_primary BOOLEAN DEFAULT FALSE COMMENT 'Whether this is the primary implementation',
    priority_order INT DEFAULT 1 COMMENT 'Priority order within the use case',
    transformation_required BOOLEAN DEFAULT FALSE COMMENT 'Whether transformation is needed',
    transformation_notes STRING COMMENT 'Notes about required transformations',
    governance_approval_status STRING DEFAULT 'PENDING' COMMENT 'Governance approval status',
    governance_approver STRING COMMENT 'Person who approved governance requirements',
    governance_approval_date DATE COMMENT 'Date of governance approval',
    effective_start_date DATE COMMENT 'When this mapping becomes effective',
    effective_end_date DATE COMMENT 'When this mapping ends (null = ongoing)',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this mapping is active',
    created_by STRING COMMENT 'User who created the mapping',
    updated_by STRING COMMENT 'User who last updated the mapping',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_use_case_impl PRIMARY KEY (mapping_id) NOT ENFORCED,
    CONSTRAINT fk_uci_use_case FOREIGN KEY (use_case_id)
        REFERENCES {catalog}.{use_cases_schema}.use_case_master(use_case_id) NOT ENFORCED,
    CONSTRAINT fk_uci_impl FOREIGN KEY (implementation_id)
        REFERENCES {catalog}.{use_cases_schema}.data_implementation(implementation_id) NOT ENFORCED,
    CONSTRAINT fk_uci_unit FOREIGN KEY (business_unit_code)
        REFERENCES {catalog}.{use_cases_schema}.ref_business_units(unit_code) NOT ENFORCED
)
USING DELTA
COMMENT 'Junction table mapping use cases to implementations across business units (Many-to-Many)'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- INTAKE VALIDATION TABLES
-- ============================================================================

-- Intake Validation Rules Configuration
-- Configurable validation rules for the intake gate
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.intake_validation_rules (
    rule_id STRING NOT NULL COMMENT 'Unique rule identifier',
    rule_code STRING NOT NULL COMMENT 'Human-readable rule code (e.g., VAL_PK_REQUIRED)',
    rule_name STRING NOT NULL COMMENT 'Display name for the rule',
    rule_type_code STRING COMMENT 'FK to ref_validation_rule_types.rule_type_code',
    section_name STRING COMMENT 'Which form section this rule applies to',
    field_name STRING COMMENT 'Specific field this rule validates (null for section-level)',
    validation_expression STRING COMMENT 'Expression or logic for validation',
    error_message STRING NOT NULL COMMENT 'Message to display when validation fails',
    severity STRING DEFAULT 'ERROR' COMMENT 'Severity level (CRITICAL, ERROR, WARNING, INFO)',
    is_mandatory_gate BOOLEAN DEFAULT FALSE COMMENT 'Is this a mandatory gate (blocks submission)',
    weight DECIMAL(5,2) DEFAULT 1.0 COMMENT 'Weight for scoring calculation',
    is_active BOOLEAN DEFAULT TRUE COMMENT 'Whether this rule is active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record last update timestamp',
    CONSTRAINT pk_intake_validation_rules PRIMARY KEY (rule_id) NOT ENFORCED,
    CONSTRAINT fk_ivr_type FOREIGN KEY (rule_type_code)
        REFERENCES {catalog}.{use_cases_schema}.ref_validation_rule_types(rule_type_code) NOT ENFORCED
)
USING DELTA
COMMENT 'Configuration table for intake validation rules'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Intake Validation Results (Per-Section Detail)
-- Stores detailed validation results for each section of a use case
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.intake_validation_results (
    validation_id STRING NOT NULL COMMENT 'Unique validation record identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id',
    validation_run_id STRING NOT NULL COMMENT 'Groups all validations from a single run',
    validation_timestamp TIMESTAMP NOT NULL COMMENT 'When validation was performed',
    section_name STRING NOT NULL COMMENT 'Name of the validated section',
    section_weight DECIMAL(5,2) COMMENT 'Weight of this section in overall score',
    fields_total INT COMMENT 'Total number of fields in section',
    fields_completed INT COMMENT 'Number of completed fields',
    fields_valid INT COMMENT 'Number of fields passing validation',
    completion_percentage DECIMAL(5,2) COMMENT 'Section completion percentage',
    validation_percentage DECIMAL(5,2) COMMENT 'Section validation pass percentage',
    missing_fields STRING COMMENT 'JSON array of missing required fields',
    failed_validations STRING COMMENT 'JSON array of failed validation rules',
    validation_messages STRING COMMENT 'JSON array of validation messages',
    is_section_complete BOOLEAN COMMENT 'Whether section meets minimum completion',
    is_section_valid BOOLEAN COMMENT 'Whether section passes all validations',
    validated_by STRING COMMENT 'User or system that ran validation',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    CONSTRAINT pk_validation_results PRIMARY KEY (validation_id) NOT ENFORCED,
    CONSTRAINT fk_ivres_use_case FOREIGN KEY (use_case_id)
        REFERENCES {catalog}.{use_cases_schema}.use_case_master(use_case_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Detailed validation results per section for use case intake'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Mandatory Gate Results
-- Tracks pass/fail status of mandatory gates
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.intake_gate_results (
    gate_result_id STRING NOT NULL COMMENT 'Unique gate result identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id',
    validation_run_id STRING NOT NULL COMMENT 'Groups with validation results',
    validation_timestamp TIMESTAMP NOT NULL COMMENT 'When validation was performed',
    gate_code STRING NOT NULL COMMENT 'Gate identifier code',
    gate_name STRING NOT NULL COMMENT 'Display name of the gate',
    is_passed BOOLEAN NOT NULL COMMENT 'Whether the gate passed',
    failure_reason STRING COMMENT 'Reason for failure if not passed',
    affected_items STRING COMMENT 'JSON array of items that failed the gate',
    severity STRING COMMENT 'Gate severity (CRITICAL, ERROR)',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    CONSTRAINT pk_gate_results PRIMARY KEY (gate_result_id) NOT ENFORCED,
    CONSTRAINT fk_igr_use_case FOREIGN KEY (use_case_id)
        REFERENCES {catalog}.{use_cases_schema}.use_case_master(use_case_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Mandatory gate validation results'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- COMPLETION SCORING TABLES
-- ============================================================================

-- Intake Completion Score (Aggregated)
-- Stores the overall completion score and gatekeeper summary
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.intake_completion_score (
    score_id STRING NOT NULL COMMENT 'Unique score record identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id',
    validation_run_id STRING NOT NULL COMMENT 'Links to validation results',
    calculation_timestamp TIMESTAMP NOT NULL COMMENT 'When score was calculated',
    overall_percentage DECIMAL(5,2) NOT NULL COMMENT 'Overall completion percentage (0-100)',
    weighted_score DECIMAL(5,2) COMMENT 'Weighted score based on section weights',
    gate_status STRING NOT NULL COMMENT 'Gate status (PASSED, BLOCKED, PENDING_REVIEW)',
    mandatory_gates_passed INT COMMENT 'Number of mandatory gates passed',
    mandatory_gates_total INT COMMENT 'Total number of mandatory gates',
    sections_complete INT COMMENT 'Number of sections at 100%',
    sections_total INT COMMENT 'Total number of sections',
    submission_eligible BOOLEAN COMMENT 'Whether use case can be submitted',
    recommendation STRING COMMENT 'Generated recommendation text',
    recommendation_details STRING COMMENT 'JSON object with detailed recommendations',
    impacted_units STRING COMMENT 'JSON array of impacted business units',
    required_transformations STRING COMMENT 'JSON array of required transformations',
    governance_standards STRING COMMENT 'JSON array of applicable governance standards',
    estimated_effort_hours DECIMAL(10,2) COMMENT 'Estimated effort based on complexity',
    risk_assessment STRING COMMENT 'Risk level (LOW, MEDIUM, HIGH, CRITICAL)',
    calculated_by STRING COMMENT 'User or system that calculated score',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    CONSTRAINT pk_completion_score PRIMARY KEY (score_id) NOT ENFORCED,
    CONSTRAINT fk_ics_use_case FOREIGN KEY (use_case_id)
        REFERENCES {catalog}.{use_cases_schema}.use_case_master(use_case_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Aggregated completion scores and gatekeeper summaries'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Score History (for trend analysis)
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.intake_score_history (
    history_id STRING NOT NULL COMMENT 'Unique history record identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id',
    snapshot_timestamp TIMESTAMP NOT NULL COMMENT 'When this snapshot was taken',
    overall_percentage DECIMAL(5,2) COMMENT 'Overall completion at snapshot time',
    gate_status STRING COMMENT 'Gate status at snapshot time',
    section_scores STRING COMMENT 'JSON object of section scores at snapshot',
    change_summary STRING COMMENT 'Summary of changes since last snapshot',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    CONSTRAINT pk_score_history PRIMARY KEY (history_id) NOT ENFORCED,
    CONSTRAINT fk_ish_use_case FOREIGN KEY (use_case_id)
        REFERENCES {catalog}.{use_cases_schema}.use_case_master(use_case_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Historical snapshots of completion scores for trend analysis'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- SOURCE DISCOVERY TABLES
-- ============================================================================

-- Source Discovery Requests
-- Tracks requests for source metadata discovery
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.source_discovery_requests (
    request_id STRING NOT NULL COMMENT 'Unique request identifier',
    use_case_id STRING NOT NULL COMMENT 'FK to use_case_master.use_case_id',
    system_id STRING COMMENT 'FK to source_systems.system_id',
    request_type STRING NOT NULL COMMENT 'Type (AUTO_DISCOVER, SAMPLE_REQUEST, MANUAL_UPLOAD)',
    request_status STRING DEFAULT 'PENDING' COMMENT 'Status (PENDING, IN_PROGRESS, COMPLETED, FAILED)',
    connection_details STRING COMMENT 'JSON object with connection parameters',
    discovery_scope STRING COMMENT 'What to discover (TABLES, COLUMNS, RELATIONSHIPS, ALL)',
    requested_by STRING COMMENT 'User who made the request',
    requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'When request was made',
    started_at TIMESTAMP COMMENT 'When discovery started',
    completed_at TIMESTAMP COMMENT 'When discovery completed',
    error_message STRING COMMENT 'Error message if failed',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    CONSTRAINT pk_discovery_requests PRIMARY KEY (request_id) NOT ENFORCED,
    CONSTRAINT fk_sdr_use_case FOREIGN KEY (use_case_id)
        REFERENCES {catalog}.{use_cases_schema}.use_case_master(use_case_id) NOT ENFORCED,
    CONSTRAINT fk_sdr_system FOREIGN KEY (system_id)
        REFERENCES {catalog}.{use_cases_schema}.source_systems(system_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Tracks source discovery requests and their status'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- Source Discovery Results
-- Stores discovered metadata from source systems
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.source_discovery_results (
    result_id STRING NOT NULL COMMENT 'Unique result identifier',
    request_id STRING NOT NULL COMMENT 'FK to source_discovery_requests.request_id',
    discovery_type STRING NOT NULL COMMENT 'Type of discovery (TABLE, COLUMN, RELATIONSHIP)',
    discovered_object STRING NOT NULL COMMENT 'Name of discovered object',
    object_metadata STRING COMMENT 'JSON object with full metadata',
    suggested_action STRING COMMENT 'Suggested action (ADD_AS_SOURCE, REVIEW, IGNORE)',
    confidence_score DECIMAL(5,2) COMMENT 'Confidence in suggestion (0-100)',
    is_accepted BOOLEAN COMMENT 'Whether user accepted the suggestion',
    accepted_by STRING COMMENT 'User who accepted/rejected',
    accepted_at TIMESTAMP COMMENT 'When action was taken',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    CONSTRAINT pk_discovery_results PRIMARY KEY (result_id) NOT ENFORCED,
    CONSTRAINT fk_sdres_request FOREIGN KEY (request_id)
        REFERENCES {catalog}.{use_cases_schema}.source_discovery_requests(request_id) NOT ENFORCED
)
USING DELTA
COMMENT 'Results from source discovery operations'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
);

-- ============================================================================
-- END OF INTAKE GATE SCHEMA EXTENSION
-- ============================================================================
