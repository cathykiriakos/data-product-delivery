# Completeness Recommendation Report
## Credit Risk Analyst - Cross-Source Exposure Calculation

**Generated:** January 2026
**Persona:** Credit Risk Analyst
**Use Case:** Credit Exposure Consolidation - S&P Global Integration

---

## Executive Summary

This report analyzes the completeness of metadata discovery for a complex credit risk exposure consolidation use case involving 4 disparate data sources with intentional data quality challenges.

### Overall Assessment

| Metric | Value | Status |
|--------|-------|--------|
| **Overall Completeness Score** | 67.3% | ⚠️ NEEDS ATTENTION |
| **Sources Discovered** | 3/4 (75%) | ⚠️ Partial |
| **Critical Gaps Identified** | 5 | 🔴 Action Required |
| **Data Quality Issues** | 318 | ⚠️ Review Needed |

---

## Dimension Scores

| Dimension | Score | Weight | Weighted Score | Status |
|-----------|-------|--------|----------------|--------|
| Source Coverage | 75.0% | 20% | 15.0 | ⚠️ |
| Schema Completeness | 82.4% | 20% | 16.5 | ✓ |
| Business Logic Capture | 58.3% | 20% | 11.7 | ⚠️ |
| Lineage Completeness | 60.0% | 15% | 9.0 | ⚠️ |
| Data Quality Assessment | 65.0% | 15% | 9.8 | ⚠️ |
| PII Coverage | 83.3% | 10% | 8.3 | ✓ |
| **TOTAL** | | 100% | **67.3** | |

---

## Source Coverage Analysis

### Discovered Sources (3/4)

| Source | Type | Status | Tables | Columns |
|--------|------|--------|--------|---------|
| Tableau Metadata Repository | PostgreSQL | ✅ Connected | 12 | 156 |
| S&P Global Xpressfeed | SQL Server | ✅ Connected | 45 | 890 |
| Legacy Trade System | SQL Server | ✅ Connected | 28 | 312 |
| Power BI Legacy Reports | Power BI XMLA | ❌ **FAILED** | 0 | 0 |

### Connection Failure Details

**Source:** Power BI Legacy Reports
**Error:** `Connection timeout - XMLA endpoint not responding`
**Impact:**
- 4 DAX measures not extracted
- Legacy limit utilization metrics unavailable
- 2 relationship mappings missing

**Recommended Actions:**
1. Verify Premium/PPU workspace license
2. Enable XMLA endpoint in workspace settings
3. Check service principal permissions
4. Retry with increased timeout (currently 30s → recommend 60s)

---

## Schema Completeness Analysis

### Overall Schema Metrics

| Metric | Discovered | Mapped | Coverage |
|--------|------------|--------|----------|
| Tables | 85 | 70 | 82.4% |
| Columns | 1,358 | 1,180 | 86.9% |
| Relationships | 45 | 38 | 84.4% |

### Unmapped Tables (15)

| Table | Source | Reason |
|-------|--------|--------|
| `LegacyLimits` | Power BI | Source connection failed |
| `historical_events_archive` | Tableau PG | Table deprecated |
| `temp_exposure_calc` | Legacy SQL | Temporary table |
| `sp_ratings_pending` | S&P Global | Access denied |
| ... | ... | ... |

### Orphan Foreign Key References (7)

| Table | Column | References | Issue |
|-------|--------|------------|-------|
| `trade_history` | `counterparty_id` | `CP_DELETED_001` | Counterparty deleted |
| `trade_history` | `counterparty_id` | `CP_NEVER_EXISTED` | Invalid reference |
| `security_master` | `gvkey` | `GV_ORPHAN` | Entity not in master |
| ... | ... | ... | ... |

---

## Business Logic Capture Analysis

### Calculated Fields Summary

| Platform | Total | Documented | Broken | Coverage |
|----------|-------|------------|--------|----------|
| Tableau | 6 | 5 | 1 | 83.3% |
| Power BI | 4 | 0 | - | 0%* |
| **Total** | 10 | 5 | 1 | 50.0% |

*Power BI extraction failed

### LOD Expression Analysis

| Expression Type | Count | Materialized | Can Materialize |
|-----------------|-------|--------------|-----------------|
| LOD FIXED | 3 | 1 | 2 |
| LOD INCLUDE | 1 | 0 | 0 (context-dependent) |
| TABLE_CALC | 1 | 0 | 0 (requires viz context) |

### Broken Formula References

| Calculated Field | Missing Reference | Impact |
|-----------------|-------------------|--------|
| `Legacy Risk Metric` | `DELETED_FIELD_2023` | ⚠️ Field deleted in 2023 migration |

### ⚠️ CRITICAL: Metric Calculation Mismatches

**Metric:** Total Exposure
**Discrepancy:** 7.14% variance across sources

| Source | Value | Formula | Notes |
|--------|-------|---------|-------|
| Excel | $10,500,000 | `=SUM(exposure) * 1.05` | Includes 5% management buffer |
| SQL | $10,000,000 | `SUM(exposure_amount)` | Direct aggregation |
| Tableau LOD | $9,800,000 | `{FIXED [Region] : SUM([Exposure]) - SUM([Collateral])}` | Net exposure |
| Power BI DAX | $10,200,000 | `SUMX(Exposures, [Amount] * [FXRate])` | FX-adjusted |

**Recommendation:** Document business rules for each calculation method. Create reconciliation mapping table to align metrics for regulatory reporting.

---

## Data Quality Assessment

### Data Quality Issues Summary

| Issue Type | Count | Severity | Tables Affected |
|------------|-------|----------|-----------------|
| NULL Primary Keys | 15 | 🔴 CRITICAL | 3 |
| Date Format Mismatches | 250 | ⚠️ HIGH | 8 |
| Duplicate Records | 45 | ⚠️ MEDIUM | 2 |
| Orphan FK References | 7 | ⚠️ HIGH | 4 |
| Empty String Values | 89 | ⚡ LOW | 12 |
| **TOTAL** | **318** | | |

### NULL Primary Key Details

| Table | Column | NULL Count | Total Rows | % NULL |
|-------|--------|------------|------------|--------|
| `gvkey_entity` | `gvkey` | 10 | 5,000 | 0.2% |
| `trade_history` | `trade_id` | 5 | 25,000 | 0.02% |

**Impact:** Cannot establish reliable lineage for records with NULL PKs.
**Recommendation:** Implement data quality gate to reject NULL PKs at ingestion.

### Date Format Inconsistencies

| Format | Example | Count | Tables |
|--------|---------|-------|--------|
| ISO (YYYY-MM-DD) | 2025-01-15 | 45% | All |
| US (MM/DD/YYYY) | 01/15/2025 | 25% | Legacy SQL |
| EU (DD-MM-YYYY) | 15-01-2025 | 15% | S&P Global |
| COMPACT (YYYYMMDD) | 20250115 | 10% | Legacy SQL |
| NULL | - | 5% | Multiple |

**Recommendation:** Standardize on ISO format during ETL. Add date parsing logic with fallback patterns.

---

## Lineage Completeness Analysis

### Lineage Path Summary

| Path Type | Total | Complete | Incomplete |
|-----------|-------|----------|------------|
| Source → Bronze | 85 | 80 | 5 |
| Bronze → Silver | 72 | 65 | 7 |
| Silver → Gold | 45 | 38 | 7 |
| Gold → BI Report | 20 | 12 | 8 |

### Lineage Gaps Identified

| Gap Location | From | To | Issue |
|--------------|------|-----|-------|
| Silver → Gold | `exposure_enriched` | `gold_exposure` | Missing transformation doc |
| Gold → BI | `gold_counterparty` | `Counterparty Risk Dashboard` | Power BI connection failed |
| Bronze → Silver | `sp_credit_ratings` | `ratings_current` | Complex join logic undocumented |

---

## PII Coverage Analysis

### PII Detection Summary

| PII Type | Columns Found | Confirmed | Masking Applied |
|----------|---------------|-----------|-----------------|
| TAX_ID | 3 | 2 | HASH |
| EMAIL | 5 | 5 | TOKENIZE |
| PHONE | 4 | 3 | TRUNCATE |
| NAME | 8 | 6 | TOKENIZE |
| ADDRESS | 2 | 1 | GENERALIZE |

### Financial-Specific PII

| Field | Table | PII Type | Masking Strategy | Status |
|-------|-------|----------|------------------|--------|
| `counterparty_tax_id` | `counterparties` | TAX_ID | HASH | ✅ Active |
| `contact_email` | `counterparties` | EMAIL | TOKENIZE | ✅ Active |
| `ssn` | `beneficial_owners` | SSN | REDACT | ⚠️ Pending Review |

---

## Recommendations

### Priority 1: Critical (Immediate Action)

1. **Resolve Power BI Connection**
   - Enable XMLA endpoint in workspace settings
   - Verify Premium/PPU license
   - Check service principal permissions
   - Re-run discovery after connection restored

2. **Address NULL Primary Keys**
   - Implement data quality gate at Bronze layer
   - Reject/quarantine records with NULL PKs
   - Backfill historical NULL values where possible

3. **Document Metric Calculation Reconciliation**
   - Create mapping table: `metric_reconciliation_rules`
   - Define authoritative source for each metric
   - Implement variance alerts for regulatory metrics

### Priority 2: High (This Sprint)

4. **Standardize Date Formats**
   - Add date parsing UDF to handle all formats
   - Convert to ISO at Bronze layer ingestion
   - Add data quality check for date validity

5. **Resolve Orphan Foreign Keys**
   - Archive soft-deleted counterparties
   - Add FK constraint checks to ingestion
   - Document handling for legacy orphan records

6. **Complete Lineage Documentation**
   - Document Silver → Gold transformations
   - Map complex join logic for S&P ratings
   - Re-establish BI lineage after Power BI reconnect

### Priority 3: Medium (Next Sprint)

7. **Materialize LOD FIXED Expressions**
   - Pre-compute `Total Counterparty Exposure` in Gold layer
   - Add refresh schedule for EAD calculation
   - Validate results against Tableau LOD output

8. **Fix Broken Calculated Field References**
   - Update `Legacy Risk Metric` formula
   - Remove/archive deprecated field references
   - Document field deprecation process

9. **Confirm PII Masking**
   - Review SSN masking in `beneficial_owners`
   - Validate masking is applied in all environments
   - Add PII audit logging

---

## Test Execution Plan

### Stress Test Results

| Test Suite | Tests | Passed | Failed | Skipped |
|------------|-------|--------|--------|---------|
| Multi-Source Discovery | 8 | 7 | 1 | 0 |
| Data Quality Detection | 12 | 10 | 2 | 0 |
| Completeness Scoring | 6 | 6 | 0 | 0 |
| Performance (>50K records) | 3 | 3 | 0 | 0 |
| **Total** | **29** | **26** | **3** | **0** |

### Failed Tests

1. `test_powerbi_dax_extraction` - Power BI connection failed
2. `test_null_pk_rejection` - NULL PKs not blocked at ingestion
3. `test_metric_reconciliation` - Variance exceeds 5% threshold

---

## Appendix: Complexity Factors

| Factor | Value | Risk Level |
|--------|-------|------------|
| Total Tables | 85 | Medium |
| Total Columns | 1,358 | High |
| Calculated Fields | 10 | Medium |
| Cross-Source Joins | 12 | High |
| Circular Dependencies | 2 | ⚠️ High |
| Deleted References | 3 | Medium |
| Date Format Variants | 5 | High |
| Metric Calculation Methods | 4 | ⚠️ High |

---

## Sign-Off

| Role | Name | Date | Status |
|------|------|------|--------|
| Data Engineer | | | Pending |
| Credit Risk Analyst | | | Pending |
| Data Quality Lead | | | Pending |
| Compliance Officer | | | Pending |

---

*Report generated by NiData Agentic Discovery v2.0*
*Completeness Scoring Engine v1.0*
