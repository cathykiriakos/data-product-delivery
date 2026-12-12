# NiData Databricks E2E Testing Strategy

## Overview

This document outlines the end-to-end testing strategy for the NiData Databricks deployment, mirroring the test scenarios defined in `test_credit_risk_ui.py`.

## Test Scenario: Credit Risk Analyst Complex Use Case

### Business Context
The Credit Risk Analyst use case represents a realistic, complex data integration scenario involving:
- **4 Heterogeneous Data Sources**
- **Many-to-Many Relationships** (Use Case to Implementation mapping)
- **Data Quality Challenges** (NULL PKs, orphan FKs, date format mismatches)
- **Multi-Business Unit Impact**

### Test Use Case Details

| Attribute | Value |
|-----------|-------|
| Use Case ID | UC-CR-2026-001 |
| Name | Credit Exposure Consolidation - S&P Global Integration |
| Domain | Credit Risk |
| Priority | P1 (Critical) |
| Complexity | VERY_COMPLEX |
| Type | INTEGRATION |

---

## Data Sources Configuration

### 1. Tableau Metadata Repository (PostgreSQL)
- **System ID**: SRC-TABLEAU-001
- **Host**: tableau-server.company.com:8060
- **Database**: workgroup
- **Tables**: workbooks, datasources, calculated_fields
- **Purpose**: Extract calculated field lineage and workbook metadata

### 2. S&P Global Xpressfeed (SQL Server)
- **System ID**: SRC-SPGLOBAL-001
- **Host**: spglobal-feed.company.com:1433
- **Database**: sp_market_intelligence
- **Tables**: company_entity, securities, credit_ratings, financials
- **Purpose**: Market data and credit ratings

### 3. Legacy Trade System (SQL Server)
- **System ID**: SRC-LEGACY-001
- **Host**: legacy-trades.internal.company.com:1433
- **Database**: trade_capture
- **Tables**: trades, counterparties, positions
- **Known Issues**: NULL primary keys, mixed date formats

### 4. Power BI Legacy Reports (XMLA)
- **System ID**: SRC-POWERBI-001
- **Workspace**: Credit Risk Legacy
- **Datasets**: Legacy Credit Dashboard, Excel Exposure Upload
- **Purpose**: DAX measure extraction, legacy report lineage

---

## Test Data Loading Order

CSV files must be loaded in the following order to respect foreign key dependencies:

### Phase 1: Reference Data
1. `ref_priority_levels.csv`
2. `ref_status_types.csv`
3. `ref_use_case_types.csv`
4. `ref_complexity_levels.csv`
5. `ref_dq_rule_types.csv`
6. `ref_business_domains.csv`
7. `ref_business_units.csv`
8. `ref_implementation_types.csv`
9. `ref_validation_rule_types.csv`

### Phase 2: Master Data
10. `source_systems.csv`
11. `use_case_master.csv`
12. `data_implementation.csv`

### Phase 3: Junction Tables
13. `use_case_implementation.csv`

### Phase 4: Dependent Tables
14. `source_tables.csv`
15. `source_columns.csv`
16. `target_tables.csv`
17. `target_columns.csv`

### Phase 5: Requirements & Rules
18. `functional_requirements.csv`
19. `nonfunctional_requirements.csv`
20. `data_quality_rules.csv`
21. `transformation_rules.csv`
22. `stakeholders.csv`

---

## Test Scenarios

### Scenario 1: Full Data Load Validation
**Objective**: Verify all CSV files load successfully with FK validation

**Steps**:
1. Clear all tables (in reverse dependency order)
2. Load reference data
3. Load master data
4. Load dependent tables
5. Validate row counts match CSV records
6. Validate all FK references resolve

**Expected Results**:
- All 21 CSV files load successfully
- Zero FK validation errors
- Audit log captures all inserts

### Scenario 2: Many-to-Many Relationship Testing
**Objective**: Verify Use Case to Implementation mapping works correctly

**Validation Points**:
- Single use case maps to multiple implementations
- Each mapping has different business units
- Governance approval workflow is tracked
- Effective dates are respected

### Scenario 3: Data Quality Rule Execution
**Objective**: Validate DQ rules execute against source data

**Rules to Test**:
- NULL primary key detection
- Orphan foreign key detection
- Date format validation
- Duplicate record detection
- Threshold-based rules (e.g., >5% variance)

### Scenario 4: Completeness Score Calculation
**Objective**: Verify completeness scoring across 6 dimensions

**Dimensions**:
| Dimension | Weight | Target Score |
|-----------|--------|--------------|
| Source Coverage | 20% | 100% (all 4 sources discovered) |
| Schema Completeness | 20% | 85%+ (tables and columns mapped) |
| Business Logic | 20% | 75%+ (calculated fields documented) |
| Lineage Completeness | 15% | 70%+ (end-to-end lineage traced) |
| Data Quality | 15% | 60%+ (quality issues identified) |
| PII Coverage | 10% | 80%+ (sensitive data flagged) |

### Scenario 5: Discovery Flow Simulation
**Objective**: Simulate agentic discovery flow

**Steps**:
1. Create source discovery request
2. Populate discovery results
3. Calculate completion score
4. Generate gate results
5. Create score history entry

### Scenario 6: Intake Gate Validation
**Objective**: Verify mandatory gates block/allow submission

**Gates to Test**:
- Primary key defined for all source tables
- At least one stakeholder assigned
- Data classification specified
- Governance approval obtained

---

## Test Data Characteristics

### Intentional Data Quality Issues
The test data includes these intentional issues for DQ rule testing:

1. **NULL Primary Keys**: `source_columns.csv` contains entries with `is_primary_key=true` but source data has NULLs
2. **Orphan Foreign Keys**: Counterparty references that don't exist in master data
3. **Date Format Mismatches**: Mix of YYYY-MM-DD, MM/DD/YYYY, DD-MON-YYYY formats
4. **Duplicate Records**: Trade IDs that appear multiple times with different values
5. **Calculation Mismatches**: Exposure values that differ by >5% between sources

### Expected Gaps
The discovery should identify these gaps:
- 3 source tables with NULL PKs
- 15% orphan FK rate in legacy data
- 4 date format variations
- 127 potential duplicate trades
- 2 LOD expressions with broken references

---

## Validation Queries

### Query 1: Verify FK Integrity
```sql
SELECT 'use_case_master' as table_name, COUNT(*) as orphans
FROM use_case_master ucm
LEFT JOIN ref_priority_levels rpl ON ucm.priority_code = rpl.priority_code
WHERE ucm.priority_code IS NOT NULL AND rpl.priority_code IS NULL
UNION ALL
SELECT 'source_tables', COUNT(*)
FROM source_tables st
LEFT JOIN source_systems ss ON st.system_id = ss.system_id
WHERE st.system_id IS NOT NULL AND ss.system_id IS NULL;
```

### Query 2: Verify Many-to-Many Mapping
```sql
SELECT
    ucm.use_case_name,
    COUNT(DISTINCT uci.implementation_id) as implementation_count,
    COUNT(DISTINCT uci.business_unit_code) as business_unit_count
FROM use_case_master ucm
JOIN use_case_implementation uci ON ucm.use_case_id = uci.use_case_id
GROUP BY ucm.use_case_name;
```

### Query 3: Calculate Completeness Score
```sql
SELECT
    ucm.use_case_id,
    ucm.use_case_name,
    (COUNT(DISTINCT st.source_table_id) * 100.0 / NULLIF(expected.tables, 0)) as table_coverage_pct,
    (COUNT(DISTINCT sc.column_id) * 100.0 / NULLIF(expected.columns, 0)) as column_coverage_pct
FROM use_case_master ucm
LEFT JOIN source_tables st ON ucm.use_case_id = st.use_case_id
LEFT JOIN source_columns sc ON st.source_table_id = sc.source_table_id
CROSS JOIN (SELECT 85 as tables, 1358 as columns) expected
GROUP BY ucm.use_case_id, ucm.use_case_name, expected.tables, expected.columns;
```

---

## Files Included in Test Package

| File | Records | Description |
|------|---------|-------------|
| ref_priority_levels.csv | 5 | P1-P5 priorities |
| ref_status_types.csv | 8 | Workflow statuses |
| ref_use_case_types.csv | 8 | Use case types |
| ref_complexity_levels.csv | 5 | Complexity levels |
| ref_dq_rule_types.csv | 12 | DQ rule categories |
| ref_business_domains.csv | 10 | Business domains |
| ref_business_units.csv | 8 | Organizational units |
| ref_implementation_types.csv | 5 | Implementation types |
| ref_validation_rule_types.csv | 6 | Validation rule types |
| source_systems.csv | 4 | Credit Risk sources |
| use_case_master.csv | 1 | Credit Risk use case |
| data_implementation.csv | 3 | Target implementations |
| use_case_implementation.csv | 6 | M:M mappings |
| source_tables.csv | 15 | Source table definitions |
| source_columns.csv | 85 | Source column metadata |
| target_tables.csv | 5 | Target table definitions |
| target_columns.csv | 40 | Target column metadata |
| functional_requirements.csv | 8 | Functional requirements |
| nonfunctional_requirements.csv | 5 | NFR definitions |
| data_quality_rules.csv | 12 | DQ rule configurations |
| transformation_rules.csv | 10 | Transformation mappings |
| stakeholders.csv | 6 | Project stakeholders |

---

## Execution Instructions

### Using CSV Bulk Loader
```python
from databricks.csv_bulk_loader_databricks import DatabricksCSVBulkLoader

loader = DatabricksCSVBulkLoader(
    catalog="nidata_dev",
    volume_path="/Volumes/nidata_dev/app_data/test_data"
)

# Load all CSVs in dependency order
results = loader.bulk_load_from_volume(
    validate_fks=True,
    fail_on_fk_error=False  # Log errors but continue
)

print(f"Loaded {results['total_records']} records")
print(f"FK Errors: {results['fk_errors']}")
```

### Manual Load Order
```sql
-- Phase 1: Reference Data
COPY INTO nidata_dev.use_cases.ref_priority_levels
FROM '/Volumes/nidata_dev/app_data/test_data/ref_priority_levels.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true');

-- Repeat for all files in order...
```

---

## Success Criteria

1. **Data Integrity**: All FK constraints validated at application level
2. **Completeness**: 100% of expected records loaded
3. **Accuracy**: Data matches source CSV files exactly
4. **Performance**: Full load completes in <5 minutes
5. **Recoverability**: Failed loads can be retried without duplicates

---

## Contact

For questions about this test strategy, contact the NiData Platform Team.

**Document Version**: 1.0
**Last Updated**: 2026-02-04
