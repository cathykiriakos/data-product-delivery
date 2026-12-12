-- Databricks notebook source
-- MAGIC %md
-- MAGIC # Seed Reference Data for NiData
-- MAGIC
-- MAGIC This script populates reference tables with initial data using MERGE statements.
-- MAGIC
-- MAGIC **Prerequisites:** Run `01_create_catalog.sql` and `schema_databricks.sql` first.

-- COMMAND ----------

-- Set the catalog and schema
USE CATALOG nidata_dev;
USE SCHEMA use_cases;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Priority Levels

-- COMMAND ----------

MERGE INTO ref_priority_levels AS target
USING (
    SELECT 'CRITICAL' AS priority_code, 'Critical' AS priority_name, 1 AS priority_order, 7 AS sla_days, TRUE AS is_active, '#FF0000' AS display_color, 'Immediate attention required - business critical' AS description
    UNION ALL
    SELECT 'HIGH', 'High', 2, 14, TRUE, '#FFA500', 'High priority - significant business impact'
    UNION ALL
    SELECT 'MEDIUM', 'Medium', 3, 30, TRUE, '#FFFF00', 'Medium priority - moderate business impact'
    UNION ALL
    SELECT 'LOW', 'Low', 4, 60, TRUE, '#00FF00', 'Low priority - minimal business impact'
) AS source
ON target.priority_code = source.priority_code
WHEN MATCHED THEN UPDATE SET
    priority_name = source.priority_name,
    priority_order = source.priority_order,
    sla_days = source.sla_days,
    is_active = source.is_active,
    display_color = source.display_color,
    description = source.description,
    updated_at = CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT (
    priority_code, priority_name, priority_order, sla_days, is_active, display_color, description, created_at, updated_at
) VALUES (
    source.priority_code, source.priority_name, source.priority_order, source.sla_days, source.is_active, source.display_color, source.description, CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP()
);

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Status Types

-- COMMAND ----------

MERGE INTO ref_status_types AS target
USING (
    SELECT 'DRAFT' AS status_code, 'Draft' AS status_name, 'WORKING' AS status_category, '["SUBMITTED"]' AS next_statuses, FALSE AS requires_approval, FALSE AS is_terminal, TRUE AS is_active, 1 AS sort_order, '#808080' AS display_color, 'Initial draft state' AS description
    UNION ALL
    SELECT 'SUBMITTED', 'Submitted', 'WORKING', '["IN_REVIEW", "DRAFT"]', FALSE, FALSE, TRUE, 2, '#0000FF', 'Submitted for review'
    UNION ALL
    SELECT 'IN_REVIEW', 'In Review', 'WORKING', '["APPROVED", "DRAFT", "CANCELLED"]', TRUE, FALSE, TRUE, 3, '#FFA500', 'Under review by approvers'
    UNION ALL
    SELECT 'APPROVED', 'Approved', 'APPROVED', '["IN_DEVELOPMENT"]', TRUE, FALSE, TRUE, 4, '#00FF00', 'Approved for development'
    UNION ALL
    SELECT 'IN_DEVELOPMENT', 'In Development', 'WORKING', '["TESTING"]', FALSE, FALSE, TRUE, 5, '#4169E1', 'Development in progress'
    UNION ALL
    SELECT 'TESTING', 'Testing', 'WORKING', '["PRODUCTION", "IN_DEVELOPMENT"]', FALSE, FALSE, TRUE, 6, '#9370DB', 'Testing in progress'
    UNION ALL
    SELECT 'PRODUCTION', 'Production', 'COMPLETED', '["ON_HOLD"]', FALSE, TRUE, TRUE, 7, '#008000', 'Deployed to production'
    UNION ALL
    SELECT 'ON_HOLD', 'On Hold', 'PAUSED', '["IN_DEVELOPMENT", "CANCELLED"]', FALSE, FALSE, TRUE, 8, '#FFD700', 'Work paused temporarily'
    UNION ALL
    SELECT 'CANCELLED', 'Cancelled', 'CANCELLED', '[]', FALSE, TRUE, TRUE, 9, '#FF0000', 'Use case cancelled'
) AS source
ON target.status_code = source.status_code
WHEN MATCHED THEN UPDATE SET
    status_name = source.status_name,
    status_category = source.status_category,
    next_statuses = source.next_statuses,
    requires_approval = source.requires_approval,
    is_terminal = source.is_terminal,
    is_active = source.is_active,
    sort_order = source.sort_order,
    display_color = source.display_color,
    description = source.description,
    updated_at = CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT (
    status_code, status_name, status_category, next_statuses, requires_approval, is_terminal, is_active, sort_order, display_color, description, created_at, updated_at
) VALUES (
    source.status_code, source.status_name, source.status_category, source.next_statuses, source.requires_approval, source.is_terminal, source.is_active, source.sort_order, source.display_color, source.description, CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP()
);

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Use Case Types

-- COMMAND ----------

MERGE INTO ref_use_case_types AS target
USING (
    SELECT 'DATA_ING' AS type_code, 'Data Ingestion' AS type_name, 'ETL' AS type_category, 'Standard data ingestion from source to target' AS description, TRUE AS is_active, 1.0 AS complexity_weight, 30 AS avg_duration_days, 'download' AS display_icon
    UNION ALL
    SELECT 'DATA_TRANS', 'Data Transformation', 'ETL', 'Complex data transformation and enrichment', TRUE, 1.5, 45, 'shuffle'
    UNION ALL
    SELECT 'DATA_MART', 'Data Mart Creation', 'ANALYTICS', 'Building analytical data marts', TRUE, 2.0, 60, 'bar_chart'
    UNION ALL
    SELECT 'MIGRATION', 'Data Migration', 'MIGRATION', 'Legacy system data migration', TRUE, 2.5, 90, 'moving'
    UNION ALL
    SELECT 'REAL_TIME', 'Real-time Streaming', 'STREAMING', 'Real-time data ingestion and processing', TRUE, 3.0, 75, 'bolt'
    UNION ALL
    SELECT 'API_INT', 'API Integration', 'INTEGRATION', 'API-based data integration', TRUE, 1.2, 35, 'api'
    UNION ALL
    SELECT 'CDC', 'Change Data Capture', 'ETL', 'CDC-based incremental data capture', TRUE, 2.0, 45, 'sync'
    UNION ALL
    SELECT 'BATCH', 'Batch Processing', 'ETL', 'Scheduled batch data processing', TRUE, 1.0, 25, 'schedule'
) AS source
ON target.type_code = source.type_code
WHEN MATCHED THEN UPDATE SET
    type_name = source.type_name,
    type_category = source.type_category,
    description = source.description,
    is_active = source.is_active,
    complexity_weight = source.complexity_weight,
    avg_duration_days = source.avg_duration_days,
    display_icon = source.display_icon,
    updated_at = CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT (
    type_code, type_name, type_category, description, is_active, complexity_weight, avg_duration_days, display_icon, created_at, updated_at
) VALUES (
    source.type_code, source.type_name, source.type_category, source.description, source.is_active, source.complexity_weight, source.avg_duration_days, source.display_icon, CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP()
);

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Complexity Levels

-- COMMAND ----------

MERGE INTO ref_complexity_levels AS target
USING (
    SELECT 'SIMPLE' AS complexity_code, 'Simple' AS complexity_name, 1 AS complexity_order, 1.0 AS effort_multiplier, 'Straightforward implementation with minimal dependencies' AS description, TRUE AS is_active
    UNION ALL
    SELECT 'MODERATE', 'Moderate', 2, 1.5, 'Moderate complexity with some dependencies', TRUE
    UNION ALL
    SELECT 'COMPLEX', 'Complex', 3, 2.0, 'High complexity with multiple dependencies', TRUE
    UNION ALL
    SELECT 'VERY_COMPLEX', 'Very Complex', 4, 3.0, 'Very high complexity requiring extensive effort', TRUE
) AS source
ON target.complexity_code = source.complexity_code
WHEN MATCHED THEN UPDATE SET
    complexity_name = source.complexity_name,
    complexity_order = source.complexity_order,
    effort_multiplier = source.effort_multiplier,
    description = source.description,
    is_active = source.is_active,
    updated_at = CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT (
    complexity_code, complexity_name, complexity_order, effort_multiplier, description, is_active, created_at, updated_at
) VALUES (
    source.complexity_code, source.complexity_name, source.complexity_order, source.effort_multiplier, source.description, source.is_active, CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP()
);

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Data Quality Rule Types

-- COMMAND ----------

MERGE INTO ref_dq_rule_types AS target
USING (
    SELECT 'NOT_NULL' AS rule_type_code, 'Not Null Check' AS rule_type_name, 'COMPLETENESS' AS rule_category, 'Verify column values are not null' AS description, 'check_not_null' AS validation_function, TRUE AS is_active
    UNION ALL
    SELECT 'UNIQUE', 'Uniqueness Check', 'UNIQUENESS', 'Verify column values are unique', 'check_unique', TRUE
    UNION ALL
    SELECT 'RANGE', 'Range Check', 'VALIDITY', 'Verify values fall within acceptable range', 'check_range', TRUE
    UNION ALL
    SELECT 'FORMAT', 'Format Check', 'VALIDITY', 'Verify values match expected format', 'check_format', TRUE
    UNION ALL
    SELECT 'REFERENTIAL', 'Referential Integrity', 'CONSISTENCY', 'Verify foreign key relationships', 'check_referential', TRUE
    UNION ALL
    SELECT 'BUSINESS_RULE', 'Business Rule', 'ACCURACY', 'Custom business rule validation', 'check_business_rule', TRUE
    UNION ALL
    SELECT 'FRESHNESS', 'Data Freshness', 'TIMELINESS', 'Verify data recency', 'check_freshness', TRUE
    UNION ALL
    SELECT 'SCHEMA', 'Schema Validation', 'VALIDITY', 'Verify data matches expected schema', 'check_schema', TRUE
) AS source
ON target.rule_type_code = source.rule_type_code
WHEN MATCHED THEN UPDATE SET
    rule_type_name = source.rule_type_name,
    rule_category = source.rule_category,
    description = source.description,
    validation_function = source.validation_function,
    is_active = source.is_active,
    updated_at = CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT (
    rule_type_code, rule_type_name, rule_category, description, validation_function, is_active, created_at, updated_at
) VALUES (
    source.rule_type_code, source.rule_type_name, source.rule_category, source.description, source.validation_function, source.is_active, CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP()
);

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Business Domains

-- COMMAND ----------

MERGE INTO ref_business_domains AS target
USING (
    SELECT 'SALES' AS domain_code, 'Sales' AS domain_name, 'REVENUE' AS domain_category, 'Sales and revenue generation activities' AS description, TRUE AS is_active, 1 AS sort_order, TRUE AS is_system, 'SYSTEM' AS created_by
    UNION ALL
    SELECT 'MARKETING', 'Marketing', 'REVENUE', 'Marketing campaigns and customer acquisition', TRUE, 2, TRUE, 'SYSTEM'
    UNION ALL
    SELECT 'FINANCE', 'Finance', 'CORPORATE', 'Financial planning, accounting, and reporting', TRUE, 3, TRUE, 'SYSTEM'
    UNION ALL
    SELECT 'RISK', 'Risk', 'CORPORATE', 'Risk management and compliance', TRUE, 4, TRUE, 'SYSTEM'
    UNION ALL
    SELECT 'OPERATIONS', 'Operations', 'OPERATIONAL', 'Business operations and process management', TRUE, 5, TRUE, 'SYSTEM'
    UNION ALL
    SELECT 'CUSTOMER_SVC', 'Customer Service', 'OPERATIONAL', 'Customer support and service management', TRUE, 6, TRUE, 'SYSTEM'
    UNION ALL
    SELECT 'HR', 'Human Resources', 'CORPORATE', 'HR, talent management, and employee services', TRUE, 7, TRUE, 'SYSTEM'
    UNION ALL
    SELECT 'IT', 'Information Technology', 'CORPORATE', 'IT infrastructure and technology services', TRUE, 8, TRUE, 'SYSTEM'
    UNION ALL
    SELECT 'PRODUCT', 'Product', 'OPERATIONAL', 'Product development and management', TRUE, 9, TRUE, 'SYSTEM'
    UNION ALL
    SELECT 'DATA_ANALYTICS', 'Data & Analytics', 'CORPORATE', 'Data science, analytics, and business intelligence', TRUE, 10, TRUE, 'SYSTEM'
    UNION ALL
    SELECT 'SUPPLY_CHAIN', 'Supply Chain', 'OPERATIONAL', 'Supply chain and logistics', TRUE, 11, TRUE, 'SYSTEM'
    UNION ALL
    SELECT 'LEGAL', 'Legal', 'CORPORATE', 'Legal and regulatory compliance', TRUE, 12, TRUE, 'SYSTEM'
) AS source
ON target.domain_code = source.domain_code
WHEN MATCHED THEN UPDATE SET
    domain_name = source.domain_name,
    domain_category = source.domain_category,
    description = source.description,
    is_active = source.is_active,
    sort_order = source.sort_order,
    is_system = source.is_system,
    updated_at = CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT (
    domain_code, domain_name, domain_category, description, is_active, sort_order, is_system, created_by, created_at, updated_at
) VALUES (
    source.domain_code, source.domain_name, source.domain_category, source.description, source.is_active, source.sort_order, source.is_system, source.created_by, CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP()
);

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Verify Reference Data

-- COMMAND ----------

-- Show row counts for all reference tables
SELECT 'ref_priority_levels' AS table_name, COUNT(*) AS row_count FROM ref_priority_levels
UNION ALL
SELECT 'ref_status_types', COUNT(*) FROM ref_status_types
UNION ALL
SELECT 'ref_use_case_types', COUNT(*) FROM ref_use_case_types
UNION ALL
SELECT 'ref_complexity_levels', COUNT(*) FROM ref_complexity_levels
UNION ALL
SELECT 'ref_dq_rule_types', COUNT(*) FROM ref_dq_rule_types
UNION ALL
SELECT 'ref_business_domains', COUNT(*) FROM ref_business_domains;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Reference Data Seeding Complete
-- MAGIC
-- MAGIC All reference tables have been populated with initial data.
