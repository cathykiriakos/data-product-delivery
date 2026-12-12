-- ============================================================================
-- NiData Intake Gate Reference Data Seeding
-- Initial data for intake gate reference tables
-- ============================================================================

-- ============================================================================
-- BUSINESS UNITS REFERENCE DATA
-- ============================================================================

MERGE INTO {catalog}.{use_cases_schema}.ref_business_units AS target
USING (
    SELECT * FROM (VALUES
        ('ENTERPRISE', 'Enterprise', NULL, 'DIVISION', NULL, NULL, NULL, NULL, 'Enterprise-wide data initiatives', TRUE, 1),
        ('CORP_BANKING', 'Corporate Banking', 'ENTERPRISE', 'LOB', NULL, 'CB001', NULL, NULL, 'Corporate and commercial banking services', TRUE, 10),
        ('RETAIL_BANKING', 'Retail Banking', 'ENTERPRISE', 'LOB', NULL, 'RB001', NULL, NULL, 'Consumer banking and personal finance', TRUE, 20),
        ('WEALTH_MGMT', 'Wealth Management', 'ENTERPRISE', 'LOB', NULL, 'WM001', NULL, NULL, 'Investment and wealth management services', TRUE, 30),
        ('CREDIT_RISK', 'Credit & Risk', 'ENTERPRISE', 'LOB', NULL, 'CR001', NULL, NULL, 'Credit risk management and analytics', TRUE, 40),
        ('TREASURY', 'Treasury', 'ENTERPRISE', 'LOB', NULL, 'TR001', NULL, NULL, 'Treasury and liquidity management', TRUE, 50),
        ('OPERATIONS', 'Operations', 'ENTERPRISE', 'DIVISION', NULL, 'OP001', NULL, NULL, 'Banking operations and processing', TRUE, 60),
        ('COMPLIANCE', 'Compliance', 'ENTERPRISE', 'DIVISION', NULL, 'CP001', NULL, NULL, 'Regulatory compliance and reporting', TRUE, 70),
        ('FINANCE', 'Finance', 'ENTERPRISE', 'DIVISION', NULL, 'FN001', NULL, NULL, 'Financial planning and analysis', TRUE, 80),
        ('TECHNOLOGY', 'Technology', 'ENTERPRISE', 'DIVISION', NULL, 'IT001', NULL, NULL, 'Information technology services', TRUE, 90),
        ('DATA_OFFICE', 'Chief Data Office', 'ENTERPRISE', 'DIVISION', NULL, 'CDO01', NULL, NULL, 'Data governance and management', TRUE, 100)
    ) AS v(unit_code, unit_name, parent_unit_code, unit_type, region, cost_center, data_steward, technical_contact, description, is_active, sort_order)
) AS source
ON target.unit_code = source.unit_code
WHEN MATCHED THEN UPDATE SET
    unit_name = source.unit_name,
    parent_unit_code = source.parent_unit_code,
    unit_type = source.unit_type,
    description = source.description,
    sort_order = source.sort_order,
    updated_at = CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT (
    unit_code, unit_name, parent_unit_code, unit_type, region, cost_center,
    data_steward, technical_contact, description, is_active, sort_order, created_by
) VALUES (
    source.unit_code, source.unit_name, source.parent_unit_code, source.unit_type,
    source.region, source.cost_center, source.data_steward, source.technical_contact,
    source.description, source.is_active, source.sort_order, 'SYSTEM'
);

-- ============================================================================
-- IMPLEMENTATION TYPES REFERENCE DATA
-- ============================================================================

MERGE INTO {catalog}.{use_cases_schema}.ref_implementation_types AS target
USING (
    SELECT * FROM (VALUES
        ('DATA_LAKE_RAW', 'Data Lake - Raw Zone', 'DATA_LAKE', 'Raw data landing zone with minimal transformation', 'NEAR_REAL_TIME', TRUE, 10),
        ('DATA_LAKE_CURATED', 'Data Lake - Curated Zone', 'DATA_LAKE', 'Cleansed and standardized data', 'BATCH', TRUE, 20),
        ('DATA_WAREHOUSE', 'Enterprise Data Warehouse', 'DATA_WAREHOUSE', 'Dimensional model for enterprise reporting', 'BATCH', TRUE, 30),
        ('DATA_MART', 'Data Mart', 'DATA_MART', 'Subject-specific aggregated data for analytics', 'BATCH', TRUE, 40),
        ('FEATURE_STORE', 'ML Feature Store', 'DATA_LAKE', 'Curated features for machine learning models', 'NEAR_REAL_TIME', TRUE, 50),
        ('OPERATIONAL_STORE', 'Operational Data Store', 'DATA_WAREHOUSE', 'Near-real-time operational reporting', 'NEAR_REAL_TIME', TRUE, 60),
        ('STREAM_LANDING', 'Streaming Landing Zone', 'STREAM', 'Real-time streaming data landing', 'REAL_TIME', TRUE, 70),
        ('REPORT_DATASET', 'Report Dataset', 'REPORT', 'Pre-aggregated data for BI reports', 'BATCH', TRUE, 80),
        ('API_CACHE', 'API Data Cache', 'DATA_LAKE', 'Cached data for API consumption', 'NEAR_REAL_TIME', TRUE, 90),
        ('ARCHIVE', 'Data Archive', 'DATA_LAKE', 'Long-term data retention archive', 'BATCH', TRUE, 100)
    ) AS v(type_code, type_name, type_category, description, typical_latency, is_active, sort_order)
) AS source
ON target.type_code = source.type_code
WHEN MATCHED THEN UPDATE SET
    type_name = source.type_name,
    type_category = source.type_category,
    description = source.description,
    typical_latency = source.typical_latency,
    sort_order = source.sort_order
WHEN NOT MATCHED THEN INSERT (
    type_code, type_name, type_category, description, typical_latency, is_active, sort_order
) VALUES (
    source.type_code, source.type_name, source.type_category,
    source.description, source.typical_latency, source.is_active, source.sort_order
);

-- ============================================================================
-- VALIDATION RULE TYPES REFERENCE DATA
-- ============================================================================

MERGE INTO {catalog}.{use_cases_schema}.ref_validation_rule_types AS target
USING (
    SELECT * FROM (VALUES
        ('MANDATORY_FIELD', 'Mandatory Field', 'FIELD_VALIDATION', 'ERROR', FALSE, 'Validates that a required field has a value'),
        ('MIN_LENGTH', 'Minimum Length', 'FIELD_VALIDATION', 'ERROR', FALSE, 'Validates minimum character length'),
        ('MAX_LENGTH', 'Maximum Length', 'FIELD_VALIDATION', 'WARNING', FALSE, 'Validates maximum character length'),
        ('FORMAT', 'Format Validation', 'FIELD_VALIDATION', 'ERROR', FALSE, 'Validates field format (email, date, etc.)'),
        ('REFERENCE', 'Reference Validation', 'FIELD_VALIDATION', 'ERROR', FALSE, 'Validates foreign key references'),
        ('SECTION_COMPLETE', 'Section Completion', 'SECTION_VALIDATION', 'WARNING', FALSE, 'Checks if section has minimum required fields'),
        ('SECTION_VALID', 'Section Validity', 'SECTION_VALIDATION', 'ERROR', FALSE, 'Checks if all section validations pass'),
        ('PK_REQUIRED', 'Primary Key Required', 'MANDATORY_GATE', 'CRITICAL', TRUE, 'Every source table must have PK defined'),
        ('FK_DOCUMENTED', 'Foreign Keys Documented', 'MANDATORY_GATE', 'CRITICAL', TRUE, 'All FK relationships must be documented'),
        ('DQ_RULE_EXISTS', 'DQ Rules Required', 'MANDATORY_GATE', 'CRITICAL', TRUE, 'At least one DQ rule per source table'),
        ('OWNER_IDENTIFIED', 'Owner Identified', 'MANDATORY_GATE', 'CRITICAL', TRUE, 'Business and technical owners must be identified'),
        ('APPROVER_ASSIGNED', 'Approver Assigned', 'MANDATORY_GATE', 'CRITICAL', TRUE, 'At least one approver must be assigned')
    ) AS v(rule_type_code, rule_type_name, rule_category, severity, is_blocking, description)
) AS source
ON target.rule_type_code = source.rule_type_code
WHEN MATCHED THEN UPDATE SET
    rule_type_name = source.rule_type_name,
    rule_category = source.rule_category,
    severity = source.severity,
    is_blocking = source.is_blocking,
    description = source.description
WHEN NOT MATCHED THEN INSERT (
    rule_type_code, rule_type_name, rule_category, severity, is_blocking, description, is_active
) VALUES (
    source.rule_type_code, source.rule_type_name, source.rule_category,
    source.severity, source.is_blocking, source.description, TRUE
);

-- ============================================================================
-- DEFAULT VALIDATION RULES
-- ============================================================================

MERGE INTO {catalog}.{use_cases_schema}.intake_validation_rules AS target
USING (
    SELECT * FROM (VALUES
        -- Basic Information Section
        ('VAL_001', 'BASIC_NAME_REQ', 'Use Case Name Required', 'MANDATORY_FIELD', 'basic_info', 'use_case_name', NULL, 'Use case name is required', 'ERROR', FALSE, 1.0),
        ('VAL_002', 'BASIC_NAME_LEN', 'Use Case Name Length', 'MIN_LENGTH', 'basic_info', 'use_case_name', 'length >= 10', 'Use case name must be at least 10 characters', 'ERROR', FALSE, 1.0),
        ('VAL_003', 'BASIC_DOMAIN_REQ', 'Business Domain Required', 'MANDATORY_FIELD', 'basic_info', 'business_domain_code', NULL, 'Business domain is required', 'ERROR', FALSE, 1.0),
        ('VAL_004', 'BASIC_PRIORITY_REQ', 'Priority Required', 'MANDATORY_FIELD', 'basic_info', 'priority', NULL, 'Priority level is required', 'ERROR', FALSE, 1.0),
        ('VAL_005', 'BASIC_DESC_LEN', 'Description Length', 'MIN_LENGTH', 'basic_info', 'description', 'length >= 50', 'Description must be at least 50 characters', 'ERROR', FALSE, 1.0),
        ('VAL_006', 'BASIC_JUST_LEN', 'Justification Length', 'MIN_LENGTH', 'basic_info', 'business_justification', 'length >= 50', 'Business justification must be at least 50 characters', 'ERROR', FALSE, 1.0),

        -- Source Systems Section
        ('VAL_010', 'SRC_SYSTEM_REQ', 'Source System Required', 'SECTION_COMPLETE', 'source_systems', NULL, 'count >= 1', 'At least one source system must be defined', 'ERROR', FALSE, 1.0),
        ('VAL_011', 'SRC_PK_REQ', 'Primary Key Required', 'PK_REQUIRED', 'source_systems', 'primary_key', NULL, 'Every source table must have a Primary Key defined', 'CRITICAL', TRUE, 2.0),
        ('VAL_012', 'SRC_FK_DOC', 'Foreign Key Documented', 'FK_DOCUMENTED', 'source_systems', 'foreign_keys', NULL, 'All foreign key relationships must be documented', 'CRITICAL', TRUE, 2.0),

        -- Functional Requirements Section
        ('VAL_020', 'FUNC_REQ_MIN', 'Minimum Requirements', 'SECTION_COMPLETE', 'functional_requirements', NULL, 'count >= 1', 'At least one functional requirement must be defined', 'ERROR', FALSE, 1.0),

        -- Data Quality Section
        ('VAL_030', 'DQ_RULE_REQ', 'DQ Rules Required', 'DQ_RULE_EXISTS', 'data_quality_rules', NULL, 'count >= 1', 'At least one data quality rule must be defined', 'CRITICAL', TRUE, 1.5),

        -- Technical Requirements Section
        ('VAL_040', 'TECH_FREQ_REQ', 'Frequency Required', 'MANDATORY_FIELD', 'technical_requirements', 'ingestion_frequency', NULL, 'Ingestion frequency is required', 'ERROR', FALSE, 1.0),

        -- Dimensional Model Section
        ('VAL_050', 'DIM_TABLE_REQ', 'Target Table Required', 'MANDATORY_FIELD', 'dimensional_model', 'target_table', NULL, 'Target table name is required', 'ERROR', FALSE, 1.0),

        -- Stakeholders Section
        ('VAL_060', 'STAKE_APPROVER', 'Approver Required', 'APPROVER_ASSIGNED', 'stakeholders', NULL, 'approver_count >= 1', 'At least one approver must be assigned', 'CRITICAL', TRUE, 1.5),
        ('VAL_061', 'STAKE_OWNER', 'Owners Identified', 'OWNER_IDENTIFIED', 'stakeholders', NULL, NULL, 'Business and technical owners must be identified', 'CRITICAL', TRUE, 1.5)
    ) AS v(rule_id, rule_code, rule_name, rule_type_code, section_name, field_name, validation_expression, error_message, severity, is_mandatory_gate, weight)
) AS source
ON target.rule_id = source.rule_id
WHEN MATCHED THEN UPDATE SET
    rule_code = source.rule_code,
    rule_name = source.rule_name,
    rule_type_code = source.rule_type_code,
    section_name = source.section_name,
    field_name = source.field_name,
    validation_expression = source.validation_expression,
    error_message = source.error_message,
    severity = source.severity,
    is_mandatory_gate = source.is_mandatory_gate,
    weight = source.weight,
    updated_at = CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT (
    rule_id, rule_code, rule_name, rule_type_code, section_name, field_name,
    validation_expression, error_message, severity, is_mandatory_gate, weight, is_active
) VALUES (
    source.rule_id, source.rule_code, source.rule_name, source.rule_type_code,
    source.section_name, source.field_name, source.validation_expression,
    source.error_message, source.severity, source.is_mandatory_gate, source.weight, TRUE
);

-- ============================================================================
-- END OF INTAKE GATE REFERENCE DATA SEEDING
-- ============================================================================
