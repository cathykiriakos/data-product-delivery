-- ============================================================================
-- NiData Direct CSV Load Script for Databricks
-- Run this SQL in a Databricks notebook to load all test CSV files
-- ============================================================================
--
-- INSTRUCTIONS:
-- 1. Upload CSV files to: /Volumes/nidata_dev/use_cases/app_data/csv_uploads/
-- 2. Run each COPY INTO statement below
-- 3. Verify with SELECT COUNT(*) queries
-- ============================================================================

-- Set catalog and schema
USE CATALOG nidata_dev;
USE SCHEMA use_cases;

-- ============================================================================
-- PHASE 1: Reference Tables (No FK Dependencies)
-- ============================================================================

-- 1. Priority Levels
COPY INTO ref_priority_levels
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/ref_priority_levels.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true', 'mergeSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 2. Status Types (has JSON arrays - use multiLine)
COPY INTO ref_status_types
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/ref_status_types.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true', 'escape' = '"', 'multiLine' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 3. Use Case Types
COPY INTO ref_use_case_types
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/ref_use_case_types.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 4. Complexity Levels
COPY INTO ref_complexity_levels
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/ref_complexity_levels.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 5. DQ Rule Types
COPY INTO ref_dq_rule_types
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/ref_dq_rule_types.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 6. Business Domains
COPY INTO ref_business_domains
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/ref_business_domains.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 7. Business Units (Intake Gate extension)
COPY INTO ref_business_units
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/ref_business_units.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 8. Implementation Types (Intake Gate extension)
COPY INTO ref_implementation_types
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/ref_implementation_types.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 9. Validation Rule Types (Intake Gate extension)
COPY INTO ref_validation_rule_types
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/ref_validation_rule_types.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- ============================================================================
-- PHASE 2: Source Systems and Use Case Master
-- ============================================================================

-- 10. Source Systems
COPY INTO source_systems
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/source_systems.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 11. Use Case Master
COPY INTO use_case_master
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/use_case_master.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 12. Data Implementation (Intake Gate extension)
COPY INTO data_implementation
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/data_implementation.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- ============================================================================
-- PHASE 3: Junction Table (Many-to-Many)
-- ============================================================================

-- 13. Use Case Implementation Mapping
COPY INTO use_case_implementation
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/use_case_implementation.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- ============================================================================
-- PHASE 4: Dependent Tables
-- ============================================================================

-- 14. Functional Requirements
COPY INTO functional_requirements
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/functional_requirements.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 15. Non-Functional Requirements
COPY INTO nonfunctional_requirements
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/nonfunctional_requirements.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 16. Stakeholders
COPY INTO stakeholders
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/stakeholders.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 17. Source Tables
COPY INTO source_tables
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/source_tables.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 18. Source Columns (has JSON arrays)
COPY INTO source_columns
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/source_columns.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true', 'escape' = '"', 'multiLine' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 19. Target Tables (has JSON arrays)
COPY INTO target_tables
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/target_tables.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true', 'escape' = '"', 'multiLine' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 20. Target Columns
COPY INTO target_columns
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/target_columns.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 21. Data Quality Rules (has complex SQL strings)
COPY INTO data_quality_rules
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/data_quality_rules.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true', 'escape' = '"', 'multiLine' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- 22. Transformation Rules
COPY INTO transformation_rules
FROM '/Volumes/nidata_dev/use_cases/app_data/csv_uploads/transformation_rules.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- ============================================================================
-- VERIFICATION QUERIES
-- ============================================================================

-- Run these to verify loaded data
SELECT 'ref_priority_levels' as table_name, COUNT(*) as row_count FROM ref_priority_levels
UNION ALL SELECT 'ref_status_types', COUNT(*) FROM ref_status_types
UNION ALL SELECT 'ref_use_case_types', COUNT(*) FROM ref_use_case_types
UNION ALL SELECT 'ref_complexity_levels', COUNT(*) FROM ref_complexity_levels
UNION ALL SELECT 'ref_dq_rule_types', COUNT(*) FROM ref_dq_rule_types
UNION ALL SELECT 'ref_business_domains', COUNT(*) FROM ref_business_domains
UNION ALL SELECT 'ref_business_units', COUNT(*) FROM ref_business_units
UNION ALL SELECT 'ref_implementation_types', COUNT(*) FROM ref_implementation_types
UNION ALL SELECT 'source_systems', COUNT(*) FROM source_systems
UNION ALL SELECT 'use_case_master', COUNT(*) FROM use_case_master
UNION ALL SELECT 'data_implementation', COUNT(*) FROM data_implementation
UNION ALL SELECT 'use_case_implementation', COUNT(*) FROM use_case_implementation
UNION ALL SELECT 'functional_requirements', COUNT(*) FROM functional_requirements
UNION ALL SELECT 'nonfunctional_requirements', COUNT(*) FROM nonfunctional_requirements
UNION ALL SELECT 'stakeholders', COUNT(*) FROM stakeholders
UNION ALL SELECT 'source_tables', COUNT(*) FROM source_tables
UNION ALL SELECT 'source_columns', COUNT(*) FROM source_columns
UNION ALL SELECT 'target_tables', COUNT(*) FROM target_tables
UNION ALL SELECT 'target_columns', COUNT(*) FROM target_columns
UNION ALL SELECT 'data_quality_rules', COUNT(*) FROM data_quality_rules
UNION ALL SELECT 'transformation_rules', COUNT(*) FROM transformation_rules
ORDER BY table_name;

-- ============================================================================
-- EXPECTED ROW COUNTS
-- ============================================================================
-- ref_priority_levels:       5
-- ref_status_types:          8
-- ref_use_case_types:        8
-- ref_complexity_levels:     5
-- ref_dq_rule_types:        12
-- ref_business_domains:     10
-- ref_business_units:        8
-- ref_implementation_types:  5
-- source_systems:            4
-- use_case_master:           1
-- data_implementation:       3
-- use_case_implementation:   6
-- functional_requirements:   8
-- nonfunctional_requirements:5
-- stakeholders:              6
-- source_tables:            15
-- source_columns:           85
-- target_tables:             5
-- target_columns:           40
-- data_quality_rules:       12
-- transformation_rules:     10
-- ============================================================================
