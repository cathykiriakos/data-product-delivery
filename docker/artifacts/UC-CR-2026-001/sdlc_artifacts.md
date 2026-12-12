# SDLC Artifacts: UC-CR-2026-001

**Generated:** 2026-03-13 21:40:07  
**Methodology:** Agile / SAFe  

## Epic: Data Ingestion & Delivery: Credit Exposure Consolidation - S&P Global Integration

**Description:** End-to-end data delivery for use case Credit Exposure Consolidation - S&P Global Integration  
**Business Value:**   

### Feature: Bronze Layer Ingestion

**Description:** Ingest raw data from source systems  

#### User Stories

##### Ingest workbooks data

**As a** data engineer,  
**I want** to ingest workbooks into the Bronze layer,  
**So that** raw data is available for downstream processing.  

**Acceptance Criteria:**
- [ ] Data from workbooks is ingested into bronze layer
- [ ] Metadata columns (_record_id, _source_file, _ingestion_ts) are populated
- [ ] Ingestion job completes without errors
- [ ] Row count matches source within tolerance

**Story Points:** 3  
**Priority:** HIGH  

##### Ingest datasources data

**As a** data engineer,  
**I want** to ingest datasources into the Bronze layer,  
**So that** raw data is available for downstream processing.  

**Acceptance Criteria:**
- [ ] Data from datasources is ingested into bronze layer
- [ ] Metadata columns (_record_id, _source_file, _ingestion_ts) are populated
- [ ] Ingestion job completes without errors
- [ ] Row count matches source within tolerance

**Story Points:** 3  
**Priority:** HIGH  

##### Ingest calculated_fields data

**As a** data engineer,  
**I want** to ingest calculated_fields into the Bronze layer,  
**So that** raw data is available for downstream processing.  

**Acceptance Criteria:**
- [ ] Data from calculated_fields is ingested into bronze layer
- [ ] Metadata columns (_record_id, _source_file, _ingestion_ts) are populated
- [ ] Ingestion job completes without errors
- [ ] Row count matches source within tolerance

**Story Points:** 3  
**Priority:** HIGH  

##### Ingest company_entity data

**As a** data engineer,  
**I want** to ingest company_entity into the Bronze layer,  
**So that** raw data is available for downstream processing.  

**Acceptance Criteria:**
- [ ] Data from company_entity is ingested into bronze layer
- [ ] Metadata columns (_record_id, _source_file, _ingestion_ts) are populated
- [ ] Ingestion job completes without errors
- [ ] Row count matches source within tolerance

**Story Points:** 3  
**Priority:** HIGH  

##### Ingest securities data

**As a** data engineer,  
**I want** to ingest securities into the Bronze layer,  
**So that** raw data is available for downstream processing.  

**Acceptance Criteria:**
- [ ] Data from securities is ingested into bronze layer
- [ ] Metadata columns (_record_id, _source_file, _ingestion_ts) are populated
- [ ] Ingestion job completes without errors
- [ ] Row count matches source within tolerance

**Story Points:** 3  
**Priority:** HIGH  

### Feature: Silver Layer Transformation

**Description:** Cleanse, validate, and conform data  

#### User Stories

##### Apply DQ rules at Silver layer

**As a** data engineer,  
**I want** to apply data quality rules during Silver transformation,  
**So that** only validated data proceeds to Gold.  

**Acceptance Criteria:**
- [ ] All DQ rules execute without errors
- [ ] _is_valid flag correctly set on all records
- [ ] DQ metrics logged to monitoring table

**Story Points:** 5  
**Priority:** HIGH  

##### Implement PII masking at Silver layer

**As a** data engineer,  
**I want** to mask PII columns in Silver layer views,  
**So that** sensitive data is protected per governance policy.  

**Acceptance Criteria:**
- [ ] All identified PII columns have masking views
- [ ] RBAC controls enforce masked vs raw access
- [ ] Audit log captures raw PII access events

**Story Points:** 5  
**Priority:** CRITICAL  

### Feature: Gold Layer Dimensional Model

**Description:** Build dimensional model with Facts and Dimensions  

#### User Stories

##### Build dim_date dimension

**As a** data engineer,  
**I want** to build the dim_date dimension with SCD Type 0,  
**So that** business users can analyze data by this dimension.  

**Acceptance Criteria:**
- [ ] dim_date table created in Gold schema
- [ ] SCD Type 0 logic correctly applied
- [ ] Surrogate keys generated

**Story Points:** 3  
**Priority:** HIGH  

##### Build fact_raw_trades fact table

**As a** data engineer,  
**I want** to build the fact_raw_trades fact table at grain: One row per trade,  
**So that** business metrics are available for reporting.  

**Acceptance Criteria:**
- [ ] fact_raw_trades table created with correct grain
- [ ] FK integrity to dimensions validated
- [ ] Partitioned by event_date

**Story Points:** 5  
**Priority:** HIGH  

##### Build fact_trades fact table

**As a** data engineer,  
**I want** to build the fact_trades fact table at grain: One row per trade,  
**So that** business metrics are available for reporting.  

**Acceptance Criteria:**
- [ ] fact_trades table created with correct grain
- [ ] FK integrity to dimensions validated
- [ ] Partitioned by event_date

**Story Points:** 5  
**Priority:** HIGH  

##### Build fact_trade_events fact table

**As a** data engineer,  
**I want** to build the fact_trade_events fact table at grain: One row per event,  
**So that** business metrics are available for reporting.  

**Acceptance Criteria:**
- [ ] fact_trade_events table created with correct grain
- [ ] FK integrity to dimensions validated
- [ ] Partitioned by event_date

**Story Points:** 5  
**Priority:** HIGH  

### Feature: Testing & Validation

**Description:** Execute test suite and validate delivery  

#### User Stories

##### Execute DQ test suite

**As a** QA engineer,  
**I want** to execute the auto-generated test suite,  
**So that** data quality is verified before business sign-off.  

**Acceptance Criteria:**
- [ ] Pytest suite executes without failures
- [ ] DQ pass rate meets threshold
- [ ] Test report generated and stored

**Story Points:** 3  
**Priority:** HIGH  

##### Gold-BI reconciliation testing

**As a** data analyst,  
**I want** to reconcile Gold layer with existing BI reports,  
**So that** numbers match between the new pipeline and existing dashboards.  

**Acceptance Criteria:**
- [ ] Reconciliation queries execute successfully
- [ ] Variance within 1% tolerance
- [ ] Discrepancies documented and resolved

**Story Points:** 5  
**Priority:** CRITICAL  

## Spikes / Research

### Source System Connectivity Spike

**Objective:** Validate network and auth connectivity to all source systems  
**Time-Box:** 1 sprint  
**Outcome:** Connectivity confirmed or blockers documented  
