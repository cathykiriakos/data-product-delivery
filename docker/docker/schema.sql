-- NiData PostgreSQL Database Schema
-- Platform-agnostic schema for use case management and data ingestion tracking

-- ============================================================================
-- REFERENCE TABLES (Lookup Data)
-- ============================================================================

-- Priority Levels
CREATE TABLE IF NOT EXISTS ref_priority_levels (
    priority_code VARCHAR(20) PRIMARY KEY,
    priority_name VARCHAR(100) NOT NULL,
    priority_order INTEGER NOT NULL,
    sla_days INTEGER NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    display_color VARCHAR(7),
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Status Types
CREATE TABLE IF NOT EXISTS ref_status_types (
    status_code VARCHAR(20) PRIMARY KEY,
    status_name VARCHAR(100) NOT NULL,
    status_category VARCHAR(20) NOT NULL,
    next_statuses TEXT,  -- JSON array as text
    requires_approval BOOLEAN DEFAULT FALSE,
    is_terminal BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE,
    sort_order INTEGER NOT NULL,
    display_color VARCHAR(7),
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Use Case Types
CREATE TABLE IF NOT EXISTS ref_use_case_types (
    type_code VARCHAR(20) PRIMARY KEY,
    type_name VARCHAR(100) NOT NULL,
    type_category VARCHAR(50) NOT NULL,
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    complexity_weight DECIMAL(3,1) DEFAULT 1.0,
    avg_duration_days INTEGER,
    display_icon VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Complexity Levels
CREATE TABLE IF NOT EXISTS ref_complexity_levels (
    complexity_code VARCHAR(20) PRIMARY KEY,
    complexity_name VARCHAR(50) NOT NULL,
    complexity_order INTEGER NOT NULL,
    effort_multiplier DECIMAL(3,1) NOT NULL,
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Data Quality Rule Types
CREATE TABLE IF NOT EXISTS ref_dq_rule_types (
    rule_type_code VARCHAR(50) PRIMARY KEY,
    rule_type_name VARCHAR(100) NOT NULL,
    rule_category VARCHAR(50) NOT NULL,
    description TEXT,
    validation_function TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Business Domains
CREATE TABLE IF NOT EXISTS ref_business_domains (
    domain_code VARCHAR(20) PRIMARY KEY,
    domain_name VARCHAR(100) NOT NULL,
    domain_category VARCHAR(50),
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    sort_order INTEGER NOT NULL,
    is_system BOOLEAN DEFAULT FALSE,  -- System domains cannot be deleted
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(100),
    updated_by VARCHAR(100)
);

-- ============================================================================
-- USE CASE MANAGEMENT TABLES
-- ============================================================================

-- Use Case Master
CREATE TABLE IF NOT EXISTS use_case_master (
    use_case_id VARCHAR(50) PRIMARY KEY,
    use_case_name VARCHAR(255) NOT NULL,
    use_case_type_code VARCHAR(20) REFERENCES ref_use_case_types(type_code),
    priority_code VARCHAR(20) REFERENCES ref_priority_levels(priority_code),
    status_code VARCHAR(20) REFERENCES ref_status_types(status_code),
    complexity_code VARCHAR(20) REFERENCES ref_complexity_levels(complexity_code),
    business_domain_code VARCHAR(20) REFERENCES ref_business_domains(domain_code),
    business_unit VARCHAR(100),
    project_code VARCHAR(50),
    estimated_effort_hours DECIMAL(10,2),
    actual_effort_hours DECIMAL(10,2),
    estimated_start_date DATE,
    estimated_end_date DATE,
    actual_start_date DATE,
    actual_end_date DATE,
    business_justification TEXT,
    executive_summary TEXT,
    success_criteria TEXT,
    risks_and_dependencies TEXT,
    created_by VARCHAR(100),
    updated_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Use Case Details
CREATE TABLE IF NOT EXISTS use_case_details (
    detail_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    detail_type VARCHAR(50) NOT NULL,
    detail_key VARCHAR(100) NOT NULL,
    detail_value TEXT,
    display_order INTEGER,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(use_case_id, detail_type, detail_key)
);

-- ============================================================================
-- REQUIREMENTS TABLES
-- ============================================================================

-- Functional Requirements
CREATE TABLE IF NOT EXISTS functional_requirements (
    requirement_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    requirement_code VARCHAR(50) NOT NULL,
    requirement_name VARCHAR(255) NOT NULL,
    requirement_description TEXT,
    requirement_category VARCHAR(50),
    priority_code VARCHAR(20) REFERENCES ref_priority_levels(priority_code),
    status_code VARCHAR(20) REFERENCES ref_status_types(status_code),
    acceptance_criteria TEXT,
    test_scenarios TEXT,
    dependencies TEXT,
    is_mandatory BOOLEAN DEFAULT TRUE,
    created_by VARCHAR(100),
    updated_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Non-Functional Requirements
CREATE TABLE IF NOT EXISTS nonfunctional_requirements (
    requirement_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    requirement_code VARCHAR(50) NOT NULL,
    requirement_name VARCHAR(255) NOT NULL,
    requirement_description TEXT,
    requirement_type VARCHAR(50),  -- Performance, Security, Scalability, etc.
    metric_name VARCHAR(100),
    target_value VARCHAR(100),
    current_value VARCHAR(100),
    measurement_method TEXT,
    priority_code VARCHAR(20) REFERENCES ref_priority_levels(priority_code),
    status_code VARCHAR(20) REFERENCES ref_status_types(status_code),
    created_by VARCHAR(100),
    updated_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- DATA SOURCE TABLES
-- ============================================================================

-- Source Systems
CREATE TABLE IF NOT EXISTS source_systems (
    system_id VARCHAR(50) PRIMARY KEY,
    system_name VARCHAR(255) NOT NULL,
    system_type VARCHAR(50),
    system_vendor VARCHAR(100),
    system_version VARCHAR(50),
    connection_type VARCHAR(50),
    host_name VARCHAR(255),
    port INTEGER,
    database_name VARCHAR(100),
    schema_name VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    supports_cdc BOOLEAN DEFAULT FALSE,
    data_owner VARCHAR(100),
    technical_contact VARCHAR(100),
    description TEXT,
    created_by VARCHAR(100),
    updated_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Source Tables
CREATE TABLE IF NOT EXISTS source_tables (
    source_table_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    system_id VARCHAR(50) REFERENCES source_systems(system_id),
    schema_name VARCHAR(100),
    table_name VARCHAR(255) NOT NULL,
    table_type VARCHAR(50),  -- Table, View, File, API
    estimated_row_count BIGINT,
    estimated_size_gb DECIMAL(10,2),
    refresh_frequency VARCHAR(50),
    extraction_method VARCHAR(50),  -- Full, Incremental, CDC
    key_columns TEXT,  -- JSON array as text
    partition_columns TEXT,  -- JSON array as text
    filter_criteria TEXT,
    data_retention_days INTEGER,
    is_active BOOLEAN DEFAULT TRUE,
    description TEXT,
    created_by VARCHAR(100),
    updated_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Source Columns
CREATE TABLE IF NOT EXISTS source_columns (
    column_id VARCHAR(50) PRIMARY KEY,
    source_table_id VARCHAR(50) REFERENCES source_tables(source_table_id) ON DELETE CASCADE,
    column_name VARCHAR(255) NOT NULL,
    data_type VARCHAR(50) NOT NULL,
    max_length INTEGER,
    precision_value INTEGER,
    scale_value INTEGER,
    is_nullable BOOLEAN DEFAULT TRUE,
    is_primary_key BOOLEAN DEFAULT FALSE,
    is_foreign_key BOOLEAN DEFAULT FALSE,
    default_value TEXT,
    column_description TEXT,
    sample_values TEXT,  -- JSON array as text
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- TARGET SCHEMA TABLES
-- ============================================================================

-- Target Tables
CREATE TABLE IF NOT EXISTS target_tables (
    target_table_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    catalog_name VARCHAR(100),
    schema_name VARCHAR(100),
    table_name VARCHAR(255) NOT NULL,
    table_type VARCHAR(50),  -- Delta, Parquet, Iceberg
    storage_location TEXT,
    partition_columns TEXT,  -- JSON array as text
    clustering_columns TEXT,  -- JSON array as text
    table_properties TEXT,  -- JSON object as text
    retention_days INTEGER,
    enable_cdf BOOLEAN DEFAULT FALSE,
    enable_auto_optimize BOOLEAN DEFAULT TRUE,
    is_active BOOLEAN DEFAULT TRUE,
    description TEXT,
    created_by VARCHAR(100),
    updated_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Target Columns
CREATE TABLE IF NOT EXISTS target_columns (
    column_id VARCHAR(50) PRIMARY KEY,
    target_table_id VARCHAR(50) REFERENCES target_tables(target_table_id) ON DELETE CASCADE,
    column_name VARCHAR(255) NOT NULL,
    data_type VARCHAR(50) NOT NULL,
    max_length INTEGER,
    precision_value INTEGER,
    scale_value INTEGER,
    is_nullable BOOLEAN DEFAULT TRUE,
    is_primary_key BOOLEAN DEFAULT FALSE,
    default_value TEXT,
    column_description TEXT,
    business_definition TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- DATA QUALITY TABLES
-- ============================================================================

-- Data Quality Rules
CREATE TABLE IF NOT EXISTS data_quality_rules (
    rule_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    rule_name VARCHAR(255) NOT NULL,
    rule_type_code VARCHAR(50) REFERENCES ref_dq_rule_types(rule_type_code),
    target_table_id VARCHAR(50) REFERENCES target_tables(target_table_id),
    target_column VARCHAR(255),
    rule_definition TEXT NOT NULL,
    rule_sql TEXT,
    threshold_value DECIMAL(10,2),
    severity_level VARCHAR(20),  -- CRITICAL, HIGH, MEDIUM, LOW
    is_active BOOLEAN DEFAULT TRUE,
    failure_action VARCHAR(50),  -- FAIL, WARN, LOG
    description TEXT,
    created_by VARCHAR(100),
    updated_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Data Quality Execution Log
CREATE TABLE IF NOT EXISTS dq_execution_log (
    execution_id VARCHAR(50) PRIMARY KEY,
    rule_id VARCHAR(50) REFERENCES data_quality_rules(rule_id),
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id),
    execution_timestamp TIMESTAMP NOT NULL,
    records_checked BIGINT,
    records_passed BIGINT,
    records_failed BIGINT,
    pass_rate DECIMAL(5,2),
    execution_status VARCHAR(20),
    error_message TEXT,
    execution_duration_ms INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- TRANSFORMATION TABLES
-- ============================================================================

-- Transformation Rules
CREATE TABLE IF NOT EXISTS transformation_rules (
    transformation_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    transformation_name VARCHAR(255) NOT NULL,
    transformation_type VARCHAR(50),  -- MAPPING, CALCULATION, AGGREGATION, etc.
    source_table_id VARCHAR(50) REFERENCES source_tables(source_table_id),
    source_column VARCHAR(255),
    target_table_id VARCHAR(50) REFERENCES target_tables(target_table_id),
    target_column VARCHAR(255),
    transformation_logic TEXT NOT NULL,
    transformation_sql TEXT,
    business_rule TEXT,
    priority_order INTEGER,
    is_active BOOLEAN DEFAULT TRUE,
    description TEXT,
    created_by VARCHAR(100),
    updated_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- STAKEHOLDER TABLES
-- ============================================================================

-- Stakeholders
CREATE TABLE IF NOT EXISTS stakeholders (
    stakeholder_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    stakeholder_name VARCHAR(255) NOT NULL,
    stakeholder_email VARCHAR(255) NOT NULL,
    stakeholder_role VARCHAR(100),
    stakeholder_type VARCHAR(50),  -- BUSINESS, TECHNICAL, EXECUTIVE
    organization VARCHAR(100),
    department VARCHAR(100),
    is_primary_contact BOOLEAN DEFAULT FALSE,
    is_approver BOOLEAN DEFAULT FALSE,
    notification_preference VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- AI AGENT TABLES
-- ============================================================================

-- Agent Executions
CREATE TABLE IF NOT EXISTS agent_executions (
    execution_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id),
    agent_name VARCHAR(100) NOT NULL,
    agent_type VARCHAR(50) NOT NULL,
    execution_status VARCHAR(20),
    input_prompt TEXT,
    output_result TEXT,
    tokens_used INTEGER,
    cost_usd DECIMAL(10,4),
    execution_start_time TIMESTAMP NOT NULL,
    execution_end_time TIMESTAMP,
    execution_duration_ms INTEGER,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Agent Artifacts
CREATE TABLE IF NOT EXISTS agent_artifacts (
    artifact_id VARCHAR(50) PRIMARY KEY,
    execution_id VARCHAR(50) REFERENCES agent_executions(execution_id) ON DELETE CASCADE,
    artifact_type VARCHAR(50) NOT NULL,  -- CODE, DOCUMENTATION, TEST, etc.
    artifact_name VARCHAR(255) NOT NULL,
    artifact_content TEXT,
    artifact_path TEXT,
    file_size_bytes BIGINT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- REPORT INTEGRATION TABLES
-- ============================================================================

-- Report Catalog
CREATE TABLE IF NOT EXISTS report_catalog (
    report_id VARCHAR(50) PRIMARY KEY,
    report_name VARCHAR(255) NOT NULL,
    report_type VARCHAR(50),  -- TABLEAU, POWERBI, LOOKER, etc.
    report_url TEXT,
    business_domain_code VARCHAR(20) REFERENCES ref_business_domains(domain_code),
    report_owner VARCHAR(100),
    refresh_frequency VARCHAR(50),
    is_active BOOLEAN DEFAULT TRUE,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Report Data Lineage
CREATE TABLE IF NOT EXISTS report_lineage (
    lineage_id VARCHAR(50) PRIMARY KEY,
    report_id VARCHAR(50) REFERENCES report_catalog(report_id),
    source_table_id VARCHAR(50) REFERENCES source_tables(source_table_id),
    target_table_id VARCHAR(50) REFERENCES target_tables(target_table_id),
    lineage_type VARCHAR(50),  -- DIRECT, INDIRECT, CALCULATED
    transformation_path TEXT,  -- JSON array as text
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- AUDIT AND WORKFLOW TABLES
-- ============================================================================

-- Audit Log
CREATE TABLE IF NOT EXISTS audit_log (
    audit_id VARCHAR(50) PRIMARY KEY,
    table_name VARCHAR(100) NOT NULL,
    record_id VARCHAR(50) NOT NULL,
    action_type VARCHAR(20) NOT NULL,  -- INSERT, UPDATE, DELETE
    old_values TEXT,  -- JSON object as text
    new_values TEXT,  -- JSON object as text
    changed_by VARCHAR(100) NOT NULL,
    changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    change_reason TEXT
);

-- Workflow State
CREATE TABLE IF NOT EXISTS workflow_state (
    state_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    current_step VARCHAR(100) NOT NULL,
    current_status VARCHAR(20) NOT NULL,
    assigned_to VARCHAR(100),
    due_date DATE,
    state_data TEXT,  -- JSON object as text
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Approvals
CREATE TABLE IF NOT EXISTS approvals (
    approval_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    approval_type VARCHAR(50) NOT NULL,
    approver_id VARCHAR(100) NOT NULL,
    approval_status VARCHAR(20) NOT NULL,  -- PENDING, APPROVED, REJECTED
    approval_comments TEXT,
    requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    responded_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- CREATE INDEXES FOR PERFORMANCE
-- ============================================================================

-- Use Case Master indexes
CREATE INDEX IF NOT EXISTS idx_use_case_status ON use_case_master(status_code);
CREATE INDEX IF NOT EXISTS idx_use_case_priority ON use_case_master(priority_code);
CREATE INDEX IF NOT EXISTS idx_use_case_type ON use_case_master(use_case_type_code);
CREATE INDEX IF NOT EXISTS idx_use_case_created ON use_case_master(created_at);

-- Requirements indexes
CREATE INDEX IF NOT EXISTS idx_func_req_use_case ON functional_requirements(use_case_id);
CREATE INDEX IF NOT EXISTS idx_nonfunc_req_use_case ON nonfunctional_requirements(use_case_id);

-- Source tables indexes
CREATE INDEX IF NOT EXISTS idx_source_tables_use_case ON source_tables(use_case_id);
CREATE INDEX IF NOT EXISTS idx_source_tables_system ON source_tables(system_id);
CREATE INDEX IF NOT EXISTS idx_source_columns_table ON source_columns(source_table_id);

-- Target tables indexes
CREATE INDEX IF NOT EXISTS idx_target_tables_use_case ON target_tables(use_case_id);
CREATE INDEX IF NOT EXISTS idx_target_columns_table ON target_columns(target_table_id);

-- Data quality indexes
CREATE INDEX IF NOT EXISTS idx_dq_rules_use_case ON data_quality_rules(use_case_id);
CREATE INDEX IF NOT EXISTS idx_dq_log_rule ON dq_execution_log(rule_id);
CREATE INDEX IF NOT EXISTS idx_dq_log_timestamp ON dq_execution_log(execution_timestamp);

-- Transformation indexes
CREATE INDEX IF NOT EXISTS idx_transform_use_case ON transformation_rules(use_case_id);
CREATE INDEX IF NOT EXISTS idx_transform_source ON transformation_rules(source_table_id);
CREATE INDEX IF NOT EXISTS idx_transform_target ON transformation_rules(target_table_id);

-- Stakeholder indexes
CREATE INDEX IF NOT EXISTS idx_stakeholders_use_case ON stakeholders(use_case_id);
CREATE INDEX IF NOT EXISTS idx_stakeholders_email ON stakeholders(stakeholder_email);

-- Agent execution indexes
CREATE INDEX IF NOT EXISTS idx_agent_exec_use_case ON agent_executions(use_case_id);
CREATE INDEX IF NOT EXISTS idx_agent_exec_time ON agent_executions(execution_start_time);
CREATE INDEX IF NOT EXISTS idx_agent_artifacts_exec ON agent_artifacts(execution_id);

-- Audit log indexes
CREATE INDEX IF NOT EXISTS idx_audit_table_record ON audit_log(table_name, record_id);
CREATE INDEX IF NOT EXISTS idx_audit_changed_at ON audit_log(changed_at);

-- ============================================================================
-- SEED REFERENCE DATA
-- ============================================================================

-- Insert Priority Levels
INSERT INTO ref_priority_levels (priority_code, priority_name, priority_order, sla_days, is_active, display_color, description)
VALUES
    ('CRITICAL', 'Critical', 1, 7, TRUE, '#FF0000', 'Immediate attention required'),
    ('HIGH', 'High', 2, 14, TRUE, '#FFA500', 'High priority items'),
    ('MEDIUM', 'Medium', 3, 30, TRUE, '#FFFF00', 'Medium priority items'),
    ('LOW', 'Low', 4, 60, TRUE, '#00FF00', 'Low priority items')
ON CONFLICT (priority_code) DO NOTHING;

-- Insert Status Types
INSERT INTO ref_status_types (status_code, status_name, status_category, next_statuses, requires_approval, is_terminal, is_active, sort_order, display_color)
VALUES
    ('DRAFT', 'Draft', 'WORKING', '["SUBMITTED"]', FALSE, FALSE, TRUE, 1, '#808080'),
    ('SUBMITTED', 'Submitted', 'WORKING', '["IN_REVIEW", "DRAFT"]', FALSE, FALSE, TRUE, 2, '#0000FF'),
    ('IN_REVIEW', 'In Review', 'WORKING', '["APPROVED", "DRAFT", "CANCELLED"]', TRUE, FALSE, TRUE, 3, '#FFA500'),
    ('APPROVED', 'Approved', 'APPROVED', '["IN_DEVELOPMENT"]', TRUE, FALSE, TRUE, 4, '#00FF00'),
    ('IN_DEVELOPMENT', 'In Development', 'WORKING', '["TESTING"]', FALSE, FALSE, TRUE, 5, '#4169E1'),
    ('TESTING', 'Testing', 'WORKING', '["PRODUCTION", "IN_DEVELOPMENT"]', FALSE, FALSE, TRUE, 6, '#9370DB'),
    ('PRODUCTION', 'Production', 'COMPLETED', '["ON_HOLD"]', FALSE, TRUE, TRUE, 7, '#008000'),
    ('ON_HOLD', 'On Hold', 'PAUSED', '["IN_DEVELOPMENT", "CANCELLED"]', FALSE, FALSE, TRUE, 8, '#FFD700'),
    ('CANCELLED', 'Cancelled', 'CANCELLED', '[]', FALSE, TRUE, TRUE, 9, '#FF0000')
ON CONFLICT (status_code) DO NOTHING;

-- Insert Use Case Types
INSERT INTO ref_use_case_types (type_code, type_name, type_category, description, complexity_weight, avg_duration_days, display_icon)
VALUES
    ('DATA_ING', 'Data Ingestion', 'ETL', 'Standard data ingestion from source to target', 1.0, 30, '📥'),
    ('DATA_TRANS', 'Data Transformation', 'ETL', 'Complex data transformation and enrichment', 1.5, 45, '🔄'),
    ('DATA_MART', 'Data Mart Creation', 'ANALYTICS', 'Building analytical data marts', 2.0, 60, '📊'),
    ('MIGRATION', 'Data Migration', 'MIGRATION', 'Legacy system data migration', 2.5, 90, '🚚'),
    ('REAL_TIME', 'Real-time Streaming', 'STREAMING', 'Real-time data ingestion and processing', 3.0, 75, '⚡'),
    ('API_INT', 'API Integration', 'INTEGRATION', 'API-based data integration', 1.2, 35, '🔌')
ON CONFLICT (type_code) DO NOTHING;

-- Insert Complexity Levels
INSERT INTO ref_complexity_levels (complexity_code, complexity_name, complexity_order, effort_multiplier, description)
VALUES
    ('SIMPLE', 'Simple', 1, 1.0, 'Straightforward implementation with minimal dependencies'),
    ('MODERATE', 'Moderate', 2, 1.5, 'Moderate complexity with some dependencies'),
    ('COMPLEX', 'Complex', 3, 2.0, 'High complexity with multiple dependencies'),
    ('VERY_COMPLEX', 'Very Complex', 4, 3.0, 'Very high complexity requiring extensive effort')
ON CONFLICT (complexity_code) DO NOTHING;

-- Insert Data Quality Rule Types
INSERT INTO ref_dq_rule_types (rule_type_code, rule_type_name, rule_category, description)
VALUES
    ('NOT_NULL', 'Not Null Check', 'COMPLETENESS', 'Verify column values are not null'),
    ('UNIQUE', 'Uniqueness Check', 'UNIQUENESS', 'Verify column values are unique'),
    ('RANGE', 'Range Check', 'VALIDITY', 'Verify values fall within acceptable range'),
    ('FORMAT', 'Format Check', 'VALIDITY', 'Verify values match expected format'),
    ('REFERENTIAL', 'Referential Integrity', 'CONSISTENCY', 'Verify foreign key relationships'),
    ('BUSINESS_RULE', 'Business Rule', 'ACCURACY', 'Custom business rule validation'),
    ('FRESHNESS', 'Data Freshness', 'TIMELINESS', 'Verify data recency')
ON CONFLICT (rule_type_code) DO NOTHING;

-- Insert Business Domains
INSERT INTO ref_business_domains (domain_code, domain_name, domain_category, description, is_active, sort_order, is_system, created_by)
VALUES
    ('SALES', 'Sales', 'REVENUE', 'Sales and revenue generation activities', TRUE, 1, TRUE, 'SYSTEM'),
    ('MARKETING', 'Marketing', 'REVENUE', 'Marketing campaigns and customer acquisition', TRUE, 2, TRUE, 'SYSTEM'),
    ('FINANCE', 'Finance', 'CORPORATE', 'Financial planning, accounting, and reporting', TRUE, 3, TRUE, 'SYSTEM'),
    ('RISK', 'Risk', 'CORPORATE', 'Risk management and compliance', TRUE, 4, TRUE, 'SYSTEM'),
    ('OPERATIONS', 'Operations', 'OPERATIONAL', 'Business operations and process management', TRUE, 5, TRUE, 'SYSTEM'),
    ('CUSTOMER_SVC', 'Customer Service', 'OPERATIONAL', 'Customer support and service management', TRUE, 6, TRUE, 'SYSTEM'),
    ('HR', 'Human Resources', 'CORPORATE', 'HR, talent management, and employee services', TRUE, 7, TRUE, 'SYSTEM'),
    ('IT', 'Information Technology', 'CORPORATE', 'IT infrastructure and technology services', TRUE, 8, TRUE, 'SYSTEM'),
    ('PRODUCT', 'Product', 'OPERATIONAL', 'Product development and management', TRUE, 9, TRUE, 'SYSTEM'),
    ('DATA_ANALYTICS', 'Data & Analytics', 'CORPORATE', 'Data science, analytics, and business intelligence', TRUE, 10, TRUE, 'SYSTEM'),
    ('SUPPLY_CHAIN', 'Supply Chain', 'OPERATIONAL', 'Supply chain and logistics', TRUE, 11, TRUE, 'SYSTEM')
ON CONFLICT (domain_code) DO NOTHING;

-- ============================================================================
-- INTAKE GATE REFERENCE TABLES
-- ============================================================================

-- Business Units Reference Table
CREATE TABLE IF NOT EXISTS ref_business_units (
    unit_code VARCHAR(50) PRIMARY KEY,
    unit_name VARCHAR(100) NOT NULL,
    parent_unit_code VARCHAR(50) REFERENCES ref_business_units(unit_code),
    unit_type VARCHAR(50),
    region VARCHAR(50),
    cost_center VARCHAR(50),
    data_steward VARCHAR(100),
    technical_contact VARCHAR(100),
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    sort_order INTEGER DEFAULT 100,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(100),
    updated_by VARCHAR(100)
);

-- Implementation Types Reference Table
CREATE TABLE IF NOT EXISTS ref_implementation_types (
    type_code VARCHAR(50) PRIMARY KEY,
    type_name VARCHAR(100) NOT NULL,
    type_category VARCHAR(50),
    description TEXT,
    typical_latency VARCHAR(50),
    is_active BOOLEAN DEFAULT TRUE,
    sort_order INTEGER DEFAULT 100,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Validation Rule Types Reference Table
CREATE TABLE IF NOT EXISTS ref_validation_rule_types (
    rule_type_code VARCHAR(50) PRIMARY KEY,
    rule_type_name VARCHAR(100) NOT NULL,
    rule_category VARCHAR(50),
    severity VARCHAR(20),
    is_blocking BOOLEAN DEFAULT FALSE,
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- DATA IMPLEMENTATION TABLES
-- ============================================================================

-- Data Implementation Master Table
CREATE TABLE IF NOT EXISTS data_implementation (
    implementation_id VARCHAR(50) PRIMARY KEY,
    implementation_name VARCHAR(255) NOT NULL,
    implementation_type_code VARCHAR(50) REFERENCES ref_implementation_types(type_code),
    target_catalog VARCHAR(100),
    target_schema VARCHAR(100),
    target_table_prefix VARCHAR(100),
    storage_location TEXT,
    data_classification VARCHAR(50),
    refresh_schedule VARCHAR(100),
    retention_policy TEXT,
    owner_team VARCHAR(100),
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_by VARCHAR(100),
    updated_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Use Case to Implementation Mapping (Junction Table - Many-to-Many)
CREATE TABLE IF NOT EXISTS use_case_implementation (
    mapping_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    implementation_id VARCHAR(50) REFERENCES data_implementation(implementation_id),
    business_unit_code VARCHAR(50) REFERENCES ref_business_units(unit_code),
    mapping_type VARCHAR(50),
    is_primary BOOLEAN DEFAULT FALSE,
    priority_order INTEGER DEFAULT 1,
    transformation_required BOOLEAN DEFAULT FALSE,
    transformation_notes TEXT,
    governance_approval_status VARCHAR(50) DEFAULT 'PENDING',
    governance_approver VARCHAR(100),
    governance_approval_date DATE,
    effective_start_date DATE,
    effective_end_date DATE,
    is_active BOOLEAN DEFAULT TRUE,
    created_by VARCHAR(100),
    updated_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- INTAKE VALIDATION TABLES
-- ============================================================================

-- Intake Validation Rules Configuration
CREATE TABLE IF NOT EXISTS intake_validation_rules (
    rule_id VARCHAR(50) PRIMARY KEY,
    rule_code VARCHAR(50) NOT NULL,
    rule_name VARCHAR(255) NOT NULL,
    rule_type_code VARCHAR(50) REFERENCES ref_validation_rule_types(rule_type_code),
    section_name VARCHAR(100),
    field_name VARCHAR(100),
    validation_expression TEXT,
    error_message VARCHAR(500) NOT NULL,
    severity VARCHAR(20) DEFAULT 'ERROR',
    is_mandatory_gate BOOLEAN DEFAULT FALSE,
    weight DECIMAL(5,2) DEFAULT 1.0,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Intake Validation Results
CREATE TABLE IF NOT EXISTS intake_validation_results (
    validation_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    validation_run_id VARCHAR(50) NOT NULL,
    validation_timestamp TIMESTAMP NOT NULL,
    section_name VARCHAR(100) NOT NULL,
    section_weight DECIMAL(5,2),
    fields_total INTEGER,
    fields_completed INTEGER,
    fields_valid INTEGER,
    completion_percentage DECIMAL(5,2),
    validation_percentage DECIMAL(5,2),
    missing_fields TEXT,
    failed_validations TEXT,
    validation_messages TEXT,
    is_section_complete BOOLEAN,
    is_section_valid BOOLEAN,
    validated_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Mandatory Gate Results
CREATE TABLE IF NOT EXISTS intake_gate_results (
    gate_result_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    validation_run_id VARCHAR(50) NOT NULL,
    validation_timestamp TIMESTAMP NOT NULL,
    gate_code VARCHAR(50) NOT NULL,
    gate_name VARCHAR(100) NOT NULL,
    is_passed BOOLEAN NOT NULL,
    failure_reason TEXT,
    affected_items TEXT,
    severity VARCHAR(20),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- COMPLETION SCORING TABLES
-- ============================================================================

-- Intake Completion Score
CREATE TABLE IF NOT EXISTS intake_completion_score (
    score_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    validation_run_id VARCHAR(50) NOT NULL,
    calculation_timestamp TIMESTAMP NOT NULL,
    overall_percentage DECIMAL(5,2) NOT NULL,
    weighted_score DECIMAL(5,2),
    gate_status VARCHAR(50) NOT NULL,
    mandatory_gates_passed INTEGER,
    mandatory_gates_total INTEGER,
    sections_complete INTEGER,
    sections_total INTEGER,
    submission_eligible BOOLEAN,
    recommendation TEXT,
    recommendation_details TEXT,
    impacted_units TEXT,
    required_transformations TEXT,
    governance_standards TEXT,
    estimated_effort_hours DECIMAL(10,2),
    risk_assessment VARCHAR(20),
    calculated_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Score History
CREATE TABLE IF NOT EXISTS intake_score_history (
    history_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    snapshot_timestamp TIMESTAMP NOT NULL,
    overall_percentage DECIMAL(5,2),
    gate_status VARCHAR(50),
    section_scores TEXT,
    change_summary TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- SOURCE DISCOVERY TABLES
-- ============================================================================

-- Source Discovery Requests
CREATE TABLE IF NOT EXISTS source_discovery_requests (
    request_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    system_id VARCHAR(50) REFERENCES source_systems(system_id),
    request_type VARCHAR(50) NOT NULL,
    request_status VARCHAR(50) DEFAULT 'PENDING',
    connection_details TEXT,
    discovery_scope VARCHAR(50),
    requested_by VARCHAR(100),
    requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Source Discovery Results
CREATE TABLE IF NOT EXISTS source_discovery_results (
    result_id VARCHAR(50) PRIMARY KEY,
    request_id VARCHAR(50) REFERENCES source_discovery_requests(request_id) ON DELETE CASCADE,
    discovery_type VARCHAR(50) NOT NULL,
    discovered_object VARCHAR(255) NOT NULL,
    object_metadata TEXT,
    suggested_action VARCHAR(50),
    confidence_score DECIMAL(5,2),
    is_accepted BOOLEAN,
    accepted_by VARCHAR(100),
    accepted_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- ADMIN OVERRIDE AUDIT TABLES
-- ============================================================================

-- Admin Override Audit Log
CREATE TABLE IF NOT EXISTS admin_override_audit (
    audit_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    gate_code VARCHAR(50) NOT NULL,
    gate_name VARCHAR(100) NOT NULL,
    override_action VARCHAR(50) NOT NULL,
    previous_status VARCHAR(50),
    new_status VARCHAR(50),
    justification TEXT NOT NULL,
    overridden_by VARCHAR(100) NOT NULL,
    override_role VARCHAR(100) NOT NULL,
    ip_address VARCHAR(50),
    user_agent TEXT,
    is_approved BOOLEAN DEFAULT TRUE,
    approved_by VARCHAR(100),
    approval_timestamp TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Override Policy Configuration
CREATE TABLE IF NOT EXISTS admin_override_policy (
    policy_id VARCHAR(50) PRIMARY KEY,
    gate_code VARCHAR(50) NOT NULL,
    is_overridable BOOLEAN DEFAULT TRUE,
    required_role VARCHAR(100) NOT NULL,
    require_dual_approval BOOLEAN DEFAULT FALSE,
    max_override_count INTEGER DEFAULT 3,
    require_justification BOOLEAN DEFAULT TRUE,
    min_justification_length INTEGER DEFAULT 50,
    notification_required BOOLEAN DEFAULT TRUE,
    notification_recipients TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- AGENT METADATA DISCOVERY TABLES
-- ============================================================================

-- Discovered Report Metadata (from Tableau/Power BI)
CREATE TABLE IF NOT EXISTS discovered_reports (
    discovery_id VARCHAR(50) PRIMARY KEY,
    source_platform VARCHAR(50) NOT NULL,
    external_report_id VARCHAR(255) NOT NULL,
    report_name VARCHAR(255) NOT NULL,
    report_type VARCHAR(100),
    project_name VARCHAR(255),
    folder_path TEXT,
    owner_name VARCHAR(255),
    owner_email VARCHAR(255),
    created_date TIMESTAMP,
    modified_date TIMESTAMP,
    last_accessed_date TIMESTAMP,
    view_count INTEGER,
    description TEXT,
    tags TEXT,
    connection_details TEXT,
    raw_metadata TEXT,
    discovery_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    discovered_by VARCHAR(100),
    is_matched BOOLEAN DEFAULT FALSE,
    matched_use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(source_platform, external_report_id)
);

-- Discovered Datasources (from Tableau/Power BI)
CREATE TABLE IF NOT EXISTS discovered_datasources (
    discovery_id VARCHAR(50) PRIMARY KEY,
    source_platform VARCHAR(50) NOT NULL,
    external_datasource_id VARCHAR(255) NOT NULL,
    datasource_name VARCHAR(255) NOT NULL,
    datasource_type VARCHAR(100),
    connection_type VARCHAR(100),
    database_server VARCHAR(255),
    database_name VARCHAR(255),
    schema_name VARCHAR(100),
    table_names TEXT,
    is_certified BOOLEAN DEFAULT FALSE,
    owner_name VARCHAR(255),
    created_date TIMESTAMP,
    modified_date TIMESTAMP,
    raw_metadata TEXT,
    discovery_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    discovered_by VARCHAR(100),
    is_matched BOOLEAN DEFAULT FALSE,
    matched_system_id VARCHAR(50) REFERENCES source_systems(system_id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(source_platform, external_datasource_id)
);

-- Discovered Calculated Fields (business logic extraction)
CREATE TABLE IF NOT EXISTS discovered_calculated_fields (
    discovery_id VARCHAR(50) PRIMARY KEY,
    source_platform VARCHAR(50) NOT NULL,
    datasource_id VARCHAR(255),
    field_name VARCHAR(255) NOT NULL,
    field_caption VARCHAR(255),
    data_type VARCHAR(50),
    field_role VARCHAR(50),
    calculation_formula TEXT,
    description TEXT,
    referenced_fields TEXT,
    raw_metadata TEXT,
    discovery_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    discovered_by VARCHAR(100),
    is_documented BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Discovered Lineage Relationships
CREATE TABLE IF NOT EXISTS discovered_lineage (
    discovery_id VARCHAR(50) PRIMARY KEY,
    source_platform VARCHAR(50) NOT NULL,
    upstream_object_type VARCHAR(50) NOT NULL,
    upstream_object_name VARCHAR(255) NOT NULL,
    upstream_object_id VARCHAR(255),
    downstream_object_type VARCHAR(50) NOT NULL,
    downstream_object_name VARCHAR(255) NOT NULL,
    downstream_object_id VARCHAR(255),
    relationship_type VARCHAR(50),
    transformation_type VARCHAR(50),
    transformation_details TEXT,
    raw_metadata TEXT,
    discovery_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    discovered_by VARCHAR(100),
    is_verified BOOLEAN DEFAULT FALSE,
    verified_by VARCHAR(100),
    verified_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Agent Knowledge Graph Context
CREATE TABLE IF NOT EXISTS agent_knowledge_graph (
    node_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    node_type VARCHAR(50) NOT NULL,
    node_name VARCHAR(255) NOT NULL,
    node_attributes TEXT,
    related_nodes TEXT,
    constraints_satisfied TEXT,
    constraints_violated TEXT,
    completeness_score DECIMAL(5,2),
    agent_source VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Agent Knowledge Graph Edges
CREATE TABLE IF NOT EXISTS agent_knowledge_edges (
    edge_id VARCHAR(50) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    source_node_id VARCHAR(50) REFERENCES agent_knowledge_graph(node_id) ON DELETE CASCADE,
    target_node_id VARCHAR(50) REFERENCES agent_knowledge_graph(node_id) ON DELETE CASCADE,
    edge_type VARCHAR(50) NOT NULL,
    edge_weight DECIMAL(5,2) DEFAULT 1.0,
    edge_attributes TEXT,
    discovered_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- INTAKE GATE INDEXES
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_business_units_parent ON ref_business_units(parent_unit_code);
CREATE INDEX IF NOT EXISTS idx_business_units_active ON ref_business_units(is_active);
CREATE INDEX IF NOT EXISTS idx_impl_type ON data_implementation(implementation_type_code);
CREATE INDEX IF NOT EXISTS idx_use_case_impl_uc ON use_case_implementation(use_case_id);
CREATE INDEX IF NOT EXISTS idx_use_case_impl_impl ON use_case_implementation(implementation_id);
CREATE INDEX IF NOT EXISTS idx_use_case_impl_unit ON use_case_implementation(business_unit_code);
CREATE INDEX IF NOT EXISTS idx_validation_results_uc ON intake_validation_results(use_case_id);
CREATE INDEX IF NOT EXISTS idx_validation_results_run ON intake_validation_results(validation_run_id);
CREATE INDEX IF NOT EXISTS idx_gate_results_uc ON intake_gate_results(use_case_id);
CREATE INDEX IF NOT EXISTS idx_completion_score_uc ON intake_completion_score(use_case_id);
CREATE INDEX IF NOT EXISTS idx_score_history_uc ON intake_score_history(use_case_id);
CREATE INDEX IF NOT EXISTS idx_discovery_requests_uc ON source_discovery_requests(use_case_id);
CREATE INDEX IF NOT EXISTS idx_admin_override_uc ON admin_override_audit(use_case_id);
CREATE INDEX IF NOT EXISTS idx_discovered_reports_platform ON discovered_reports(source_platform);
CREATE INDEX IF NOT EXISTS idx_discovered_datasources_platform ON discovered_datasources(source_platform);
CREATE INDEX IF NOT EXISTS idx_knowledge_graph_uc ON agent_knowledge_graph(use_case_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_edges_uc ON agent_knowledge_edges(use_case_id);

-- ============================================================================
-- INTAKE GATE SEED DATA
-- ============================================================================

-- Seed Business Units (using config from YAML for actual units)
INSERT INTO ref_business_units (unit_code, unit_name, parent_unit_code, unit_type, description, is_active, sort_order, created_by)
VALUES
    ('ENTERPRISE', 'Enterprise', NULL, 'DIVISION', 'Enterprise-wide data initiatives', TRUE, 1, 'SYSTEM'),
    ('CORP_BANKING', 'Corporate Banking', 'ENTERPRISE', 'LOB', 'Corporate and commercial banking services', TRUE, 10, 'SYSTEM'),
    ('RETAIL_BANKING', 'Retail Banking', 'ENTERPRISE', 'LOB', 'Consumer banking and personal finance', TRUE, 20, 'SYSTEM'),
    ('WEALTH_MGMT', 'Wealth Management', 'ENTERPRISE', 'LOB', 'Investment and wealth management services', TRUE, 30, 'SYSTEM'),
    ('CREDIT_RISK', 'Credit & Risk', 'ENTERPRISE', 'LOB', 'Credit risk management and analytics', TRUE, 40, 'SYSTEM'),
    ('OPERATIONS', 'Operations', 'ENTERPRISE', 'DIVISION', 'Banking operations and processing', TRUE, 60, 'SYSTEM'),
    ('COMPLIANCE', 'Compliance', 'ENTERPRISE', 'DIVISION', 'Regulatory compliance and reporting', TRUE, 70, 'SYSTEM'),
    ('DATA_OFFICE', 'Chief Data Office', 'ENTERPRISE', 'DIVISION', 'Data governance and management', TRUE, 100, 'SYSTEM')
ON CONFLICT (unit_code) DO NOTHING;

-- Seed Implementation Types
INSERT INTO ref_implementation_types (type_code, type_name, type_category, description, typical_latency, is_active, sort_order)
VALUES
    ('DATA_LAKE_RAW', 'Data Lake - Raw Zone', 'DATA_LAKE', 'Raw data landing zone with minimal transformation', 'NEAR_REAL_TIME', TRUE, 10),
    ('DATA_LAKE_CURATED', 'Data Lake - Curated Zone', 'DATA_LAKE', 'Cleansed and standardized data', 'BATCH', TRUE, 20),
    ('DATA_WAREHOUSE', 'Enterprise Data Warehouse', 'DATA_WAREHOUSE', 'Dimensional model for enterprise reporting', 'BATCH', TRUE, 30),
    ('DATA_MART', 'Data Mart', 'DATA_MART', 'Subject-specific aggregated data for analytics', 'BATCH', TRUE, 40),
    ('FEATURE_STORE', 'ML Feature Store', 'DATA_LAKE', 'Curated features for machine learning models', 'NEAR_REAL_TIME', TRUE, 50),
    ('REPORT_DATASET', 'Report Dataset', 'REPORT', 'Pre-aggregated data for BI reports', 'BATCH', TRUE, 80),
    ('STREAM_LANDING', 'Streaming Landing Zone', 'STREAM', 'Real-time streaming data landing', 'REAL_TIME', TRUE, 70)
ON CONFLICT (type_code) DO NOTHING;

-- Seed Validation Rule Types
INSERT INTO ref_validation_rule_types (rule_type_code, rule_type_name, rule_category, severity, is_blocking, description)
VALUES
    ('MANDATORY_FIELD', 'Mandatory Field', 'FIELD_VALIDATION', 'ERROR', FALSE, 'Validates that a required field has a value'),
    ('MIN_LENGTH', 'Minimum Length', 'FIELD_VALIDATION', 'ERROR', FALSE, 'Validates minimum character length'),
    ('MAX_LENGTH', 'Maximum Length', 'FIELD_VALIDATION', 'WARNING', FALSE, 'Validates maximum character length'),
    ('FORMAT', 'Format Validation', 'FIELD_VALIDATION', 'ERROR', FALSE, 'Validates field format (email, date, etc.)'),
    ('REFERENCE', 'Reference Validation', 'FIELD_VALIDATION', 'ERROR', FALSE, 'Validates foreign key references'),
    ('SECTION_COMPLETE', 'Section Completion', 'SECTION_VALIDATION', 'WARNING', FALSE, 'Checks if section has minimum required fields'),
    ('PK_REQUIRED', 'Primary Key Required', 'MANDATORY_GATE', 'CRITICAL', TRUE, 'Every source table must have PK defined'),
    ('FK_DOCUMENTED', 'Foreign Keys Documented', 'MANDATORY_GATE', 'CRITICAL', TRUE, 'All FK relationships must be documented'),
    ('DQ_RULE_EXISTS', 'DQ Rules Required', 'MANDATORY_GATE', 'CRITICAL', TRUE, 'At least one DQ rule per source table'),
    ('OWNER_IDENTIFIED', 'Owner Identified', 'MANDATORY_GATE', 'CRITICAL', TRUE, 'Business and technical owners must be identified'),
    ('APPROVER_ASSIGNED', 'Approver Assigned', 'MANDATORY_GATE', 'CRITICAL', TRUE, 'At least one approver must be assigned')
ON CONFLICT (rule_type_code) DO NOTHING;

-- Seed Default Validation Rules
INSERT INTO intake_validation_rules (rule_id, rule_code, rule_name, rule_type_code, section_name, field_name, error_message, severity, is_mandatory_gate, weight, is_active)
VALUES
    ('VAL_001', 'BASIC_NAME_REQ', 'Use Case Name Required', 'MANDATORY_FIELD', 'basic_info', 'use_case_name', 'Use case name is required', 'ERROR', FALSE, 1.0, TRUE),
    ('VAL_002', 'BASIC_NAME_LEN', 'Use Case Name Length', 'MIN_LENGTH', 'basic_info', 'use_case_name', 'Use case name must be at least 10 characters', 'ERROR', FALSE, 1.0, TRUE),
    ('VAL_003', 'BASIC_DOMAIN_REQ', 'Business Domain Required', 'MANDATORY_FIELD', 'basic_info', 'business_domain_code', 'Business domain is required', 'ERROR', FALSE, 1.0, TRUE),
    ('VAL_010', 'SRC_SYSTEM_REQ', 'Source System Required', 'SECTION_COMPLETE', 'source_systems', NULL, 'At least one source system must be defined', 'ERROR', FALSE, 1.0, TRUE),
    ('VAL_011', 'SRC_PK_REQ', 'Primary Key Required', 'PK_REQUIRED', 'source_systems', 'primary_key', 'Every source table must have a Primary Key defined', 'CRITICAL', TRUE, 2.0, TRUE),
    ('VAL_012', 'SRC_FK_DOC', 'Foreign Key Documented', 'FK_DOCUMENTED', 'source_systems', 'foreign_keys', 'All foreign key relationships must be documented', 'CRITICAL', TRUE, 2.0, TRUE),
    ('VAL_030', 'DQ_RULE_REQ', 'DQ Rules Required', 'DQ_RULE_EXISTS', 'data_quality_rules', NULL, 'At least one data quality rule must be defined', 'CRITICAL', TRUE, 1.5, TRUE),
    ('VAL_060', 'STAKE_APPROVER', 'Approver Required', 'APPROVER_ASSIGNED', 'stakeholders', NULL, 'At least one approver must be assigned', 'CRITICAL', TRUE, 1.5, TRUE),
    ('VAL_061', 'STAKE_OWNER', 'Owners Identified', 'OWNER_IDENTIFIED', 'stakeholders', NULL, 'Business and technical owners must be identified', 'CRITICAL', TRUE, 1.5, TRUE)
ON CONFLICT (rule_id) DO NOTHING;

-- Seed Override Policies
INSERT INTO admin_override_policy (policy_id, gate_code, is_overridable, required_role, require_dual_approval, min_justification_length, notification_required, is_active)
VALUES
    ('POL_001', 'primary_key_all_sources', TRUE, 'data_governance_lead', FALSE, 50, TRUE, TRUE),
    ('POL_002', 'foreign_key_documented', TRUE, 'data_governance_lead', FALSE, 50, TRUE, TRUE),
    ('POL_003', 'dq_rule_per_source', TRUE, 'data_governance_lead', FALSE, 50, TRUE, TRUE),
    ('POL_004', 'owner_identified', TRUE, 'admin', FALSE, 50, TRUE, TRUE),
    ('POL_005', 'approver_assigned', TRUE, 'admin', FALSE, 50, TRUE, TRUE)
ON CONFLICT (policy_id) DO NOTHING;

-- ============================================================================
-- DONE
-- ============================================================================
