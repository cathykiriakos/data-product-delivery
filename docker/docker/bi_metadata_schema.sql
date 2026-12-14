-- =============================================================================
-- NiData BI Metadata Schema Extensions
-- Additional tables for BI Metadata Intelligence and Graph-Based Context
--
-- This schema extends the core NiData schema with:
-- - BI Workbook/Report metadata
-- - Calculated field business logic storage
-- - Source-to-visualization mappings
-- - Gold Layer reconciliation tracking
-- - PII detection and masking configurations
-- - Enhanced graph context persistence
-- =============================================================================

-- ============================================================================
-- BI WORKBOOK & REPORT METADATA
-- ============================================================================

-- BI Workbooks (Tableau Workbooks, Power BI Reports)
CREATE TABLE IF NOT EXISTS bi_workbooks (
    workbook_id VARCHAR(100) PRIMARY KEY,
    workbook_name VARCHAR(255) NOT NULL,
    source_platform VARCHAR(50) NOT NULL,  -- TABLEAU, POWER_BI, LOOKER
    external_id VARCHAR(255),  -- ID from source BI platform
    project_name VARCHAR(255),
    folder_path TEXT,
    author VARCHAR(255),
    owner_email VARCHAR(255),
    created_date TIMESTAMP,
    modified_date TIMESTAMP,
    last_accessed_date TIMESTAMP,
    view_count INTEGER DEFAULT 0,
    datasource_count INTEGER DEFAULT 0,
    visualization_count INTEGER DEFAULT 0,
    parameter_count INTEGER DEFAULT 0,
    description TEXT,
    tags TEXT,  -- JSON array
    raw_metadata TEXT,  -- Full JSON metadata
    is_active BOOLEAN DEFAULT TRUE,
    discovery_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    discovered_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- BI Datasources (within workbooks)
CREATE TABLE IF NOT EXISTS bi_datasources (
    datasource_id VARCHAR(100) PRIMARY KEY,
    workbook_id VARCHAR(100) REFERENCES bi_workbooks(workbook_id) ON DELETE CASCADE,
    datasource_name VARCHAR(255) NOT NULL,
    source_platform VARCHAR(50) NOT NULL,
    connection_type VARCHAR(100),
    database_server VARCHAR(255),
    database_name VARCHAR(255),
    schema_name VARCHAR(100),
    is_certified BOOLEAN DEFAULT FALSE,
    is_published BOOLEAN DEFAULT FALSE,
    table_count INTEGER DEFAULT 0,
    column_count INTEGER DEFAULT 0,
    calculated_field_count INTEGER DEFAULT 0,
    refresh_schedule VARCHAR(100),
    last_refresh_date TIMESTAMP,
    raw_metadata TEXT,
    is_matched BOOLEAN DEFAULT FALSE,
    matched_system_id VARCHAR(50) REFERENCES source_systems(system_id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- BI Tables (within datasources)
CREATE TABLE IF NOT EXISTS bi_tables (
    bi_table_id VARCHAR(100) PRIMARY KEY,
    datasource_id VARCHAR(100) REFERENCES bi_datasources(datasource_id) ON DELETE CASCADE,
    table_name VARCHAR(255) NOT NULL,
    schema_name VARCHAR(100),
    table_type VARCHAR(50),  -- TABLE, VIEW, CUSTOM_SQL
    custom_sql TEXT,
    row_count BIGINT,
    column_count INTEGER,
    is_hidden BOOLEAN DEFAULT FALSE,
    is_matched BOOLEAN DEFAULT FALSE,
    matched_source_table_id VARCHAR(50) REFERENCES source_tables(source_table_id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- BI Columns (within tables)
CREATE TABLE IF NOT EXISTS bi_columns (
    bi_column_id VARCHAR(100) PRIMARY KEY,
    bi_table_id VARCHAR(100) REFERENCES bi_tables(bi_table_id) ON DELETE CASCADE,
    column_name VARCHAR(255) NOT NULL,
    caption VARCHAR(255),
    data_type VARCHAR(50),
    role VARCHAR(50),  -- DIMENSION, MEASURE
    aggregation VARCHAR(50),
    is_hidden BOOLEAN DEFAULT FALSE,
    is_calculated BOOLEAN DEFAULT FALSE,
    is_matched BOOLEAN DEFAULT FALSE,
    matched_source_column_id VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- BI CALCULATED FIELDS & BUSINESS LOGIC
-- ============================================================================

-- Calculated Field Business Logic
CREATE TABLE IF NOT EXISTS bi_calculated_fields (
    calc_field_id VARCHAR(100) PRIMARY KEY,
    datasource_id VARCHAR(100) REFERENCES bi_datasources(datasource_id) ON DELETE CASCADE,
    field_name VARCHAR(255) NOT NULL,
    field_caption VARCHAR(255),
    calculation_type VARCHAR(50) NOT NULL,  -- LOD_EXPRESSION, TABLE_CALC, DAX_MEASURE, DAX_CALCULATED_COLUMN, AGGREGATE, SIMPLE
    formula TEXT NOT NULL,
    data_type VARCHAR(50),
    aggregation VARCHAR(50),
    lod_level VARCHAR(20),  -- FIXED, INCLUDE, EXCLUDE (for Tableau LOD)
    lod_dimensions TEXT,  -- JSON array of dimension names
    referenced_fields TEXT,  -- JSON array of field names
    referenced_tables TEXT,  -- JSON array of table names
    description TEXT,
    is_hidden BOOLEAN DEFAULT FALSE,
    is_quick_table_calc BOOLEAN DEFAULT FALSE,
    folder_name VARCHAR(255),
    source_platform VARCHAR(50) NOT NULL,
    equivalent_sql TEXT,  -- Generated SQL equivalent for Gold Layer
    is_materialized BOOLEAN DEFAULT FALSE,  -- Whether pre-computed in Gold Layer
    gold_layer_column VARCHAR(255),  -- Matching column in Gold Layer
    raw_metadata TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- DAX Measure Definitions (Power BI specific)
CREATE TABLE IF NOT EXISTS bi_dax_measures (
    measure_id VARCHAR(100) PRIMARY KEY,
    calc_field_id VARCHAR(100) REFERENCES bi_calculated_fields(calc_field_id) ON DELETE CASCADE,
    measure_name VARCHAR(255) NOT NULL,
    table_name VARCHAR(255),
    expression TEXT NOT NULL,
    format_string VARCHAR(255),
    display_folder VARCHAR(255),
    is_hidden BOOLEAN DEFAULT FALSE,
    data_category VARCHAR(100),
    depends_on_measures TEXT,  -- JSON array of measure names
    used_in_visuals TEXT,  -- JSON array of visual IDs
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- SOURCE-TO-VISUALIZATION MAPPINGS
-- ============================================================================

-- Visualization Definitions
CREATE TABLE IF NOT EXISTS bi_visualizations (
    visualization_id VARCHAR(100) PRIMARY KEY,
    workbook_id VARCHAR(100) REFERENCES bi_workbooks(workbook_id) ON DELETE CASCADE,
    viz_name VARCHAR(255) NOT NULL,
    viz_type VARCHAR(100),  -- bar_chart, line_chart, scatter_plot, etc.
    sheet_name VARCHAR(255),
    dashboard_name VARCHAR(255),
    is_hidden BOOLEAN DEFAULT FALSE,
    fields_used TEXT,  -- JSON array of field names
    filters_applied TEXT,  -- JSON array of filter definitions
    parameters_used TEXT,  -- JSON array of parameter names
    sort_definition TEXT,  -- JSON sort configuration
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Source-to-Visualization Mappings
CREATE TABLE IF NOT EXISTS bi_source_viz_mappings (
    mapping_id VARCHAR(100) PRIMARY KEY,
    visualization_id VARCHAR(100) REFERENCES bi_visualizations(visualization_id) ON DELETE CASCADE,
    datasource_id VARCHAR(100) REFERENCES bi_datasources(datasource_id),
    source_table VARCHAR(255),
    source_column VARCHAR(255),
    target_field VARCHAR(255) NOT NULL,
    transformation_type VARCHAR(50),  -- DIRECT, LOD_EXPRESSION, TABLE_CALC, AGGREGATE, SIMPLE
    transformation_logic TEXT,
    aggregation VARCHAR(50),
    filter_condition TEXT,
    is_dimension BOOLEAN DEFAULT FALSE,
    is_measure BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- GOLD LAYER RECONCILIATION
-- ============================================================================

-- Gold Layer Alignment Analysis
CREATE TABLE IF NOT EXISTS gold_layer_bi_alignment (
    alignment_id VARCHAR(100) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    calc_field_id VARCHAR(100) REFERENCES bi_calculated_fields(calc_field_id),
    bi_field_name VARCHAR(255) NOT NULL,
    gold_layer_table VARCHAR(255),
    gold_layer_column VARCHAR(255),
    alignment_status VARCHAR(50) NOT NULL,  -- ALIGNED, MISSING_IN_GOLD, REDUNDANT, NEEDS_REVIEW
    alignment_score DECIMAL(5,2),
    sql_equivalent TEXT,
    materialization_recommendation TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Reconciliation Test Results
CREATE TABLE IF NOT EXISTS bi_reconciliation_tests (
    test_id VARCHAR(100) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    calc_field_id VARCHAR(100) REFERENCES bi_calculated_fields(calc_field_id),
    test_name VARCHAR(255) NOT NULL,
    bi_field_name VARCHAR(255),
    bi_formula TEXT,
    gold_layer_sql TEXT,
    expected_match_type VARCHAR(50),  -- EXACT, TOLERANCE, DIRECTIONAL
    tolerance_value DECIMAL(10,6),
    validation_query TEXT,
    last_run_date TIMESTAMP,
    last_run_status VARCHAR(50),  -- PASS, FAIL, ERROR, SKIPPED
    last_run_bi_value DECIMAL(20,6),
    last_run_gold_value DECIMAL(20,6),
    last_run_difference DECIMAL(20,6),
    last_run_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- PII DETECTION & MASKING CONFIGURATION
-- ============================================================================

-- PII Detection Results
CREATE TABLE IF NOT EXISTS pii_detection_results (
    detection_id VARCHAR(100) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    source_table_id VARCHAR(50) REFERENCES source_tables(source_table_id),
    column_name VARCHAR(255) NOT NULL,
    table_name VARCHAR(255),
    pii_type VARCHAR(50) NOT NULL,  -- SSN, EMAIL, PHONE, ADDRESS, CREDIT_CARD, etc.
    detection_confidence DECIMAL(5,2) NOT NULL,
    detection_method VARCHAR(100),  -- PATTERN_MATCH, ML_CLASSIFICATION, MANUAL
    masking_strategy VARCHAR(50),  -- HASH, TRUNCATE, REDACT, TOKENIZE, ENCRYPT, GENERALIZE
    masking_recommendation TEXT,
    masking_sql TEXT,
    access_level VARCHAR(50) NOT NULL,  -- RESTRICTED, PRIVILEGED, PUBLIC
    detected_by VARCHAR(100),
    detection_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_confirmed BOOLEAN DEFAULT FALSE,
    confirmed_by VARCHAR(100),
    confirmed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- PII Masking Configurations
CREATE TABLE IF NOT EXISTS pii_masking_config (
    config_id VARCHAR(100) PRIMARY KEY,
    detection_id VARCHAR(100) REFERENCES pii_detection_results(detection_id) ON DELETE CASCADE,
    masking_strategy VARCHAR(50) NOT NULL,
    masking_function TEXT NOT NULL,  -- SQL function or expression
    salt_key_reference VARCHAR(255),  -- Reference to secret for hashing
    encryption_key_reference VARCHAR(255),  -- Reference to encryption key
    tokenization_table VARCHAR(255),  -- Table for token mapping
    generalization_rules TEXT,  -- JSON rules for generalization
    is_active BOOLEAN DEFAULT TRUE,
    effective_from_date DATE,
    effective_to_date DATE,
    created_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- PII Access Audit Log
CREATE TABLE IF NOT EXISTS pii_access_audit (
    audit_id VARCHAR(100) PRIMARY KEY,
    detection_id VARCHAR(100) REFERENCES pii_detection_results(detection_id),
    table_name VARCHAR(255) NOT NULL,
    column_name VARCHAR(255) NOT NULL,
    access_type VARCHAR(50) NOT NULL,  -- RAW_READ, MASKED_READ, WRITE
    accessed_by VARCHAR(100) NOT NULL,
    access_role VARCHAR(100),
    access_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    query_text TEXT,
    ip_address VARCHAR(50),
    user_agent TEXT,
    access_granted BOOLEAN NOT NULL,
    denial_reason TEXT
);

-- ============================================================================
-- ENHANCED GRAPH CONTEXT PERSISTENCE
-- ============================================================================

-- BI-Enhanced Knowledge Graph Nodes
CREATE TABLE IF NOT EXISTS bi_graph_nodes (
    node_id VARCHAR(100) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    node_type VARCHAR(50) NOT NULL,  -- BI_WORKBOOK, BI_DATASOURCE, BI_CALC_FIELD, BI_VISUALIZATION
    node_name VARCHAR(255) NOT NULL,
    source_platform VARCHAR(50),
    external_id VARCHAR(255),
    node_attributes TEXT,  -- JSON attributes
    bi_specific_metadata TEXT,  -- JSON BI-specific data
    completeness_score DECIMAL(5,2),
    is_aligned_with_gold BOOLEAN,
    agent_source VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- BI-Enhanced Knowledge Graph Edges
CREATE TABLE IF NOT EXISTS bi_graph_edges (
    edge_id VARCHAR(100) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    source_node_id VARCHAR(100) NOT NULL,
    target_node_id VARCHAR(100) NOT NULL,
    edge_type VARCHAR(50) NOT NULL,  -- DERIVED_FROM, USES_FIELD, VISUALIZES, TRANSFORMS_TO
    edge_weight DECIMAL(5,2) DEFAULT 1.0,
    transformation_logic TEXT,
    edge_attributes TEXT,  -- JSON attributes
    discovered_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Graph Traversal Cache
CREATE TABLE IF NOT EXISTS graph_traversal_cache (
    cache_id VARCHAR(100) PRIMARY KEY,
    start_node_id VARCHAR(100) NOT NULL,
    traversal_direction VARCHAR(20) NOT NULL,  -- UPSTREAM, DOWNSTREAM, BIDIRECTIONAL
    max_hops INTEGER NOT NULL,
    visited_nodes TEXT,  -- JSON array of node IDs
    paths TEXT,  -- JSON array of paths
    edge_types_traversed TEXT,  -- JSON array
    node_types_found TEXT,  -- JSON object with counts
    cache_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expiry_timestamp TIMESTAMP,
    is_valid BOOLEAN DEFAULT TRUE
);

-- ============================================================================
-- REQUIREMENT-BI ALIGNMENT
-- ============================================================================

-- Requirement to BI Field Alignment
CREATE TABLE IF NOT EXISTS requirement_bi_alignment (
    alignment_id VARCHAR(100) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    requirement_id VARCHAR(50) REFERENCES functional_requirements(requirement_id),
    calc_field_id VARCHAR(100) REFERENCES bi_calculated_fields(calc_field_id),
    alignment_score DECIMAL(5,2),
    alignment_type VARCHAR(50),  -- DIRECT, INFERRED, PARTIAL, NONE
    gaps_identified TEXT,  -- JSON array of gaps
    recommendations TEXT,  -- JSON array
    is_validated BOOLEAN DEFAULT FALSE,
    validated_by VARCHAR(100),
    validated_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Inferred Requirements from BI
CREATE TABLE IF NOT EXISTS bi_inferred_requirements (
    inferred_req_id VARCHAR(100) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    calc_field_id VARCHAR(100) REFERENCES bi_calculated_fields(calc_field_id),
    requirement_name VARCHAR(255) NOT NULL,
    requirement_description TEXT NOT NULL,
    source VARCHAR(50) DEFAULT 'BI_METADATA',
    priority_code VARCHAR(20) REFERENCES ref_priority_levels(priority_code),
    is_testable BOOLEAN DEFAULT TRUE,
    is_accepted BOOLEAN,
    accepted_by VARCHAR(100),
    accepted_at TIMESTAMP,
    merged_to_requirement_id VARCHAR(50) REFERENCES functional_requirements(requirement_id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- IMPACT ANALYSIS TRACKING
-- ============================================================================

-- Multi-Hop Impact Analysis Results
CREATE TABLE IF NOT EXISTS impact_analysis_results (
    analysis_id VARCHAR(100) PRIMARY KEY,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    analysis_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    source_node_id VARCHAR(100) NOT NULL,
    source_node_type VARCHAR(50),
    change_type VARCHAR(50),  -- ADD, MODIFY, DELETE
    change_description TEXT,
    max_hops_analyzed INTEGER,
    total_impacted_nodes INTEGER,
    impacted_reports_count INTEGER,
    impacted_business_units TEXT,  -- JSON array
    severity_level VARCHAR(20),  -- CRITICAL, HIGH, MEDIUM, LOW, INFO
    risk_score DECIMAL(5,2),
    mitigation_recommendations TEXT,  -- JSON array
    affected_lineage_paths TEXT,  -- JSON array of paths
    analysis_status VARCHAR(50),  -- COMPLETED, PARTIAL, FAILED
    analyzed_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Impacted Items Detail
CREATE TABLE IF NOT EXISTS impact_analysis_items (
    item_id VARCHAR(100) PRIMARY KEY,
    analysis_id VARCHAR(100) REFERENCES impact_analysis_results(analysis_id) ON DELETE CASCADE,
    impacted_node_id VARCHAR(100) NOT NULL,
    impacted_node_name VARCHAR(255),
    impacted_node_type VARCHAR(50),
    impact_distance INTEGER,  -- Hops from source
    impact_severity VARCHAR(20),
    impact_description TEXT,
    remediation_required BOOLEAN DEFAULT FALSE,
    remediation_notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- WORKFLOW STATE FOR BI-ENHANCED ORCHESTRATION
-- ============================================================================

-- BI-Enhanced Workflow Execution
CREATE TABLE IF NOT EXISTS bi_workflow_execution (
    execution_id VARCHAR(100) PRIMARY KEY,
    workflow_id VARCHAR(100) NOT NULL,
    use_case_id VARCHAR(50) REFERENCES use_case_master(use_case_id) ON DELETE CASCADE,
    current_state VARCHAR(50) NOT NULL,  -- INITIALIZED, BI_DISCOVERED, GRAPH_READY, etc.
    bi_files_processed TEXT,  -- JSON array of file paths
    bi_api_sources TEXT,  -- JSON array of API sources
    bi_discovery_summary TEXT,  -- JSON summary
    graph_statistics TEXT,  -- JSON stats
    agent_outputs TEXT,  -- JSON agent outputs
    total_cost DECIMAL(10,4) DEFAULT 0,
    errors TEXT,  -- JSON array
    warnings TEXT,  -- JSON array
    started_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    executed_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- INDEXES FOR BI METADATA TABLES
-- ============================================================================

-- BI Workbooks indexes
CREATE INDEX IF NOT EXISTS idx_bi_workbooks_platform ON bi_workbooks(source_platform);
CREATE INDEX IF NOT EXISTS idx_bi_workbooks_author ON bi_workbooks(author);
CREATE INDEX IF NOT EXISTS idx_bi_workbooks_active ON bi_workbooks(is_active);

-- BI Datasources indexes
CREATE INDEX IF NOT EXISTS idx_bi_datasources_workbook ON bi_datasources(workbook_id);
CREATE INDEX IF NOT EXISTS idx_bi_datasources_platform ON bi_datasources(source_platform);
CREATE INDEX IF NOT EXISTS idx_bi_datasources_matched ON bi_datasources(matched_system_id);

-- BI Calculated Fields indexes
CREATE INDEX IF NOT EXISTS idx_bi_calc_fields_datasource ON bi_calculated_fields(datasource_id);
CREATE INDEX IF NOT EXISTS idx_bi_calc_fields_type ON bi_calculated_fields(calculation_type);
CREATE INDEX IF NOT EXISTS idx_bi_calc_fields_platform ON bi_calculated_fields(source_platform);
CREATE INDEX IF NOT EXISTS idx_bi_calc_fields_materialized ON bi_calculated_fields(is_materialized);

-- Source-to-Viz Mappings indexes
CREATE INDEX IF NOT EXISTS idx_bi_viz_mappings_viz ON bi_source_viz_mappings(visualization_id);
CREATE INDEX IF NOT EXISTS idx_bi_viz_mappings_ds ON bi_source_viz_mappings(datasource_id);

-- Gold Layer Alignment indexes
CREATE INDEX IF NOT EXISTS idx_gold_alignment_uc ON gold_layer_bi_alignment(use_case_id);
CREATE INDEX IF NOT EXISTS idx_gold_alignment_status ON gold_layer_bi_alignment(alignment_status);

-- Reconciliation Tests indexes
CREATE INDEX IF NOT EXISTS idx_recon_tests_uc ON bi_reconciliation_tests(use_case_id);
CREATE INDEX IF NOT EXISTS idx_recon_tests_status ON bi_reconciliation_tests(last_run_status);

-- PII Detection indexes
CREATE INDEX IF NOT EXISTS idx_pii_detection_uc ON pii_detection_results(use_case_id);
CREATE INDEX IF NOT EXISTS idx_pii_detection_type ON pii_detection_results(pii_type);
CREATE INDEX IF NOT EXISTS idx_pii_detection_table ON pii_detection_results(source_table_id);
CREATE INDEX IF NOT EXISTS idx_pii_access_audit_table ON pii_access_audit(table_name, column_name);
CREATE INDEX IF NOT EXISTS idx_pii_access_audit_user ON pii_access_audit(accessed_by);
CREATE INDEX IF NOT EXISTS idx_pii_access_audit_time ON pii_access_audit(access_timestamp);

-- BI Graph indexes
CREATE INDEX IF NOT EXISTS idx_bi_graph_nodes_uc ON bi_graph_nodes(use_case_id);
CREATE INDEX IF NOT EXISTS idx_bi_graph_nodes_type ON bi_graph_nodes(node_type);
CREATE INDEX IF NOT EXISTS idx_bi_graph_edges_uc ON bi_graph_edges(use_case_id);
CREATE INDEX IF NOT EXISTS idx_bi_graph_edges_source ON bi_graph_edges(source_node_id);
CREATE INDEX IF NOT EXISTS idx_bi_graph_edges_target ON bi_graph_edges(target_node_id);

-- Requirement-BI Alignment indexes
CREATE INDEX IF NOT EXISTS idx_req_bi_alignment_uc ON requirement_bi_alignment(use_case_id);
CREATE INDEX IF NOT EXISTS idx_req_bi_alignment_req ON requirement_bi_alignment(requirement_id);
CREATE INDEX IF NOT EXISTS idx_bi_inferred_req_uc ON bi_inferred_requirements(use_case_id);

-- Impact Analysis indexes
CREATE INDEX IF NOT EXISTS idx_impact_analysis_uc ON impact_analysis_results(use_case_id);
CREATE INDEX IF NOT EXISTS idx_impact_analysis_severity ON impact_analysis_results(severity_level);
CREATE INDEX IF NOT EXISTS idx_impact_items_analysis ON impact_analysis_items(analysis_id);

-- Workflow Execution indexes
CREATE INDEX IF NOT EXISTS idx_bi_workflow_uc ON bi_workflow_execution(use_case_id);
CREATE INDEX IF NOT EXISTS idx_bi_workflow_state ON bi_workflow_execution(current_state);

-- ============================================================================
-- REFERENCE DATA FOR BI METADATA
-- ============================================================================

-- BI Platform Types
CREATE TABLE IF NOT EXISTS ref_bi_platforms (
    platform_code VARCHAR(50) PRIMARY KEY,
    platform_name VARCHAR(100) NOT NULL,
    api_type VARCHAR(50),  -- REST, GRAPHQL, ODBC
    file_extensions TEXT,  -- JSON array
    supported_features TEXT,  -- JSON array
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Seed BI Platform Types
INSERT INTO ref_bi_platforms (platform_code, platform_name, api_type, file_extensions, supported_features)
VALUES
    ('TABLEAU', 'Tableau', 'REST', '["twb", "twbx", "tds", "tdsx"]', '["workbooks", "datasources", "calculated_fields", "lod_expressions", "parameters"]'),
    ('POWER_BI', 'Power BI', 'REST', '["pbix", "pbit"]', '["reports", "datasets", "dax_measures", "calculated_columns"]'),
    ('LOOKER', 'Looker', 'REST', '["lookml"]', '["explores", "views", "dimensions", "measures"]'),
    ('QLIK', 'Qlik Sense', 'REST', '["qvf"]', '["apps", "sheets", "visualizations", "expressions"]'),
    ('METABASE', 'Metabase', 'REST', '[]', '["questions", "dashboards", "models"]')
ON CONFLICT (platform_code) DO NOTHING;

-- Calculation Types Reference
CREATE TABLE IF NOT EXISTS ref_calculation_types (
    calc_type_code VARCHAR(50) PRIMARY KEY,
    calc_type_name VARCHAR(100) NOT NULL,
    platform VARCHAR(50),  -- NULL for platform-agnostic
    complexity_level INTEGER,  -- 1=Simple, 5=Very Complex
    requires_context BOOLEAN DEFAULT FALSE,
    can_materialize BOOLEAN DEFAULT TRUE,
    description TEXT,
    sql_pattern TEXT,  -- Pattern for SQL conversion
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Seed Calculation Types
INSERT INTO ref_calculation_types (calc_type_code, calc_type_name, platform, complexity_level, requires_context, can_materialize, description)
VALUES
    ('LOD_FIXED', 'LOD FIXED Expression', 'TABLEAU', 4, FALSE, TRUE, 'Tableau FIXED LOD - computes at specified dimension level'),
    ('LOD_INCLUDE', 'LOD INCLUDE Expression', 'TABLEAU', 4, TRUE, FALSE, 'Tableau INCLUDE LOD - adds dimension to current context'),
    ('LOD_EXCLUDE', 'LOD EXCLUDE Expression', 'TABLEAU', 4, TRUE, FALSE, 'Tableau EXCLUDE LOD - removes dimension from current context'),
    ('TABLE_CALC', 'Table Calculation', 'TABLEAU', 5, TRUE, FALSE, 'Tableau Table Calculation - requires viz context'),
    ('DAX_MEASURE', 'DAX Measure', 'POWER_BI', 4, TRUE, TRUE, 'Power BI DAX Measure - dynamic calculation'),
    ('DAX_CALC_COL', 'DAX Calculated Column', 'POWER_BI', 3, FALSE, TRUE, 'Power BI Calculated Column - row-level'),
    ('AGGREGATE', 'Standard Aggregation', NULL, 2, FALSE, TRUE, 'Simple SUM, AVG, COUNT, etc.'),
    ('SIMPLE', 'Simple Calculation', NULL, 1, FALSE, TRUE, 'Basic arithmetic or string operations'),
    ('LOOKML_DIM', 'LookML Dimension', 'LOOKER', 2, FALSE, TRUE, 'Looker dimension definition'),
    ('LOOKML_MEASURE', 'LookML Measure', 'LOOKER', 3, FALSE, TRUE, 'Looker measure definition')
ON CONFLICT (calc_type_code) DO NOTHING;

-- Sensitivity types reference.
-- These rows mirror nidata/governance/classification.py, and a test fails if
-- they drift. A type is a suggestion made from a column name. It is not a
-- determination under FERPA or any other rule.
CREATE TABLE IF NOT EXISTS ref_pii_types (
    pii_type_code VARCHAR(50) PRIMARY KEY,
    pii_type_name VARCHAR(100) NOT NULL,
    sensitivity_level VARCHAR(20) NOT NULL,  -- RESTRICTED, CONFIDENTIAL
    default_masking_strategy VARCHAR(50),    -- HASH, REDACT, YEAR_ONLY, LAST4
    regulatory_references TEXT,  -- JSON array of rules that may apply; confirm with the privacy office
    detection_patterns TEXT,  -- JSON array of column-name phrases
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Seed sensitivity types
INSERT INTO ref_pii_types (pii_type_code, pii_type_name, sensitivity_level, default_masking_strategy, regulatory_references, detection_patterns, description)
VALUES
    ('GOVERNMENT_ID', 'Government identifier', 'RESTRICTED', 'HASH', '[]', '["ssn", "social_security", "tax_id", "passport"]', 'Social Security number, tax identifier, passport or visa number'),
    ('STUDENT_ID', 'Student or campus identifier', 'CONFIDENTIAL', 'HASH', '["FERPA"]', '["student_id", "netid", "campus_id", "emplid"]', 'Identifier that points to one student or campus member'),
    ('EDUCATION_RECORD', 'Likely education record', 'RESTRICTED', 'REDACT', '["FERPA"]', '["grade", "gpa", "transcript", "financial_aid", "conduct"]', 'Grades, standing, aid, conduct or test scores'),
    ('HEALTH', 'Health or disability information', 'RESTRICTED', 'REDACT', '["HIPAA"]', '["diagnosis", "medical", "health", "disability", "accommodation"]', 'Health, disability or accommodation information'),
    ('DATE_OF_BIRTH', 'Date of birth', 'CONFIDENTIAL', 'YEAR_ONLY', '[]', '["dob", "date_of_birth", "birth_date"]', 'Date of birth'),
    ('EMAIL', 'Email address', 'CONFIDENTIAL', 'HASH', '[]', '["email", "e_mail"]', 'Personal or campus email address'),
    ('PHONE', 'Phone number', 'CONFIDENTIAL', 'LAST4', '[]', '["phone", "telephone", "mobile", "cell"]', 'Phone number'),
    ('NAME', 'Personal name', 'CONFIDENTIAL', 'HASH', '[]', '["first_name", "last_name", "full_name", "preferred_name"]', 'Personal name'),
    ('ADDRESS', 'Postal address', 'CONFIDENTIAL', 'REDACT', '[]', '["address", "street", "zip", "postal"]', 'Postal address'),
    ('DEMOGRAPHIC', 'Demographic attribute', 'CONFIDENTIAL', 'REDACT', '[]', '["race", "ethnicity", "gender", "citizenship", "first_generation", "pell"]', 'Demographic attribute')
ON CONFLICT (pii_type_code) DO NOTHING;

-- ============================================================================
-- DONE - BI METADATA SCHEMA EXTENSIONS
-- ============================================================================
