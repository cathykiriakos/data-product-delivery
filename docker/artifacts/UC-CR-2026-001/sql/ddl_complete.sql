-- ==========================================================================
-- DDL Script: Credit Exposure Consolidation - S&P Global Integration
-- Use Case ID: UC-CR-2026-001
-- Generated: 2026-03-13 21:40:07
-- Platform: POSTGRESQL
-- ==========================================================================

CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;
CREATE SCHEMA IF NOT EXISTS semantic;

-- ========================================================================
-- BRONZE LAYER - Raw Ingestion
-- ========================================================================
CREATE TABLE IF NOT EXISTS bronze.workbooks_raw (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100)
)
;

CREATE TABLE IF NOT EXISTS bronze.datasources_raw (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100)
)
;

CREATE TABLE IF NOT EXISTS bronze.calculated_fields_raw (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100)
)
;

CREATE TABLE IF NOT EXISTS bronze.company_entity_raw (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100)
)
;

CREATE TABLE IF NOT EXISTS bronze.securities_raw (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100)
)
;

CREATE TABLE IF NOT EXISTS bronze.credit_ratings_raw (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100)
)
;

CREATE TABLE IF NOT EXISTS bronze.financials_raw (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100)
)
;

CREATE TABLE IF NOT EXISTS bronze.trades_raw (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100)
)
;

CREATE TABLE IF NOT EXISTS bronze.counterparties_raw (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100)
)
;

CREATE TABLE IF NOT EXISTS bronze.positions_raw (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100)
)
;

CREATE TABLE IF NOT EXISTS bronze.trade_events_raw (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100)
)
;

CREATE TABLE IF NOT EXISTS bronze.legacy_credit_dashboard_raw (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100)
)
;

CREATE TABLE IF NOT EXISTS bronze.excel_exposure_upload_raw (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100)
)
;

CREATE TABLE IF NOT EXISTS bronze.dax_measures_raw (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100)
)
;

CREATE TABLE IF NOT EXISTS bronze.model_relationships_raw (
    _record_id VARCHAR(100) NOT NULL,
    _source_file VARCHAR(500),
    _source_system VARCHAR(100),
    _ingestion_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _batch_id VARCHAR(100)
)
;

-- ========================================================================
-- SILVER LAYER - Cleansed & Conformed
-- ========================================================================
CREATE TABLE IF NOT EXISTS silver.workbooks_cleaned (
    _silver_id VARCHAR(100) NOT NULL,
    _bronze_id VARCHAR(100),
    _processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _is_valid BOOLEAN DEFAULT TRUE
)
;

CREATE TABLE IF NOT EXISTS silver.datasources_cleaned (
    _silver_id VARCHAR(100) NOT NULL,
    _bronze_id VARCHAR(100),
    _processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _is_valid BOOLEAN DEFAULT TRUE
)
;

CREATE TABLE IF NOT EXISTS silver.calculated_fields_cleaned (
    _silver_id VARCHAR(100) NOT NULL,
    _bronze_id VARCHAR(100),
    _processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _is_valid BOOLEAN DEFAULT TRUE
)
;

CREATE TABLE IF NOT EXISTS silver.company_entity_cleaned (
    _silver_id VARCHAR(100) NOT NULL,
    _bronze_id VARCHAR(100),
    _processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _is_valid BOOLEAN DEFAULT TRUE
)
;

CREATE TABLE IF NOT EXISTS silver.securities_cleaned (
    _silver_id VARCHAR(100) NOT NULL,
    _bronze_id VARCHAR(100),
    _processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _is_valid BOOLEAN DEFAULT TRUE
)
;

CREATE TABLE IF NOT EXISTS silver.credit_ratings_cleaned (
    _silver_id VARCHAR(100) NOT NULL,
    _bronze_id VARCHAR(100),
    _processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _is_valid BOOLEAN DEFAULT TRUE
)
;

CREATE TABLE IF NOT EXISTS silver.financials_cleaned (
    _silver_id VARCHAR(100) NOT NULL,
    _bronze_id VARCHAR(100),
    _processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _is_valid BOOLEAN DEFAULT TRUE
)
;

CREATE TABLE IF NOT EXISTS silver.trades_cleaned (
    _silver_id VARCHAR(100) NOT NULL,
    _bronze_id VARCHAR(100),
    _processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _is_valid BOOLEAN DEFAULT TRUE
)
;

CREATE TABLE IF NOT EXISTS silver.counterparties_cleaned (
    _silver_id VARCHAR(100) NOT NULL,
    _bronze_id VARCHAR(100),
    _processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _is_valid BOOLEAN DEFAULT TRUE
)
;

CREATE TABLE IF NOT EXISTS silver.positions_cleaned (
    _silver_id VARCHAR(100) NOT NULL,
    _bronze_id VARCHAR(100),
    _processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _is_valid BOOLEAN DEFAULT TRUE
)
;

CREATE TABLE IF NOT EXISTS silver.trade_events_cleaned (
    _silver_id VARCHAR(100) NOT NULL,
    _bronze_id VARCHAR(100),
    _processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _is_valid BOOLEAN DEFAULT TRUE
)
;

CREATE TABLE IF NOT EXISTS silver.legacy_credit_dashboard_cleaned (
    _silver_id VARCHAR(100) NOT NULL,
    _bronze_id VARCHAR(100),
    _processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _is_valid BOOLEAN DEFAULT TRUE
)
;

CREATE TABLE IF NOT EXISTS silver.excel_exposure_upload_cleaned (
    _silver_id VARCHAR(100) NOT NULL,
    _bronze_id VARCHAR(100),
    _processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _is_valid BOOLEAN DEFAULT TRUE
)
;

CREATE TABLE IF NOT EXISTS silver.dax_measures_cleaned (
    _silver_id VARCHAR(100) NOT NULL,
    _bronze_id VARCHAR(100),
    _processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _is_valid BOOLEAN DEFAULT TRUE
)
;

CREATE TABLE IF NOT EXISTS silver.model_relationships_cleaned (
    _silver_id VARCHAR(100) NOT NULL,
    _bronze_id VARCHAR(100),
    _processed_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    _is_valid BOOLEAN DEFAULT TRUE
)
;

-- ========================================================================
-- GOLD LAYER - Dimensional Model
-- ========================================================================
-- Dimension: dim_date (SCD Type 0)
CREATE TABLE IF NOT EXISTS gold.dim_date (
    date_key INT NOT NULL,
    full_date DATE NOT NULL,
    year INT NOT NULL,
    quarter INT NOT NULL,
    month INT NOT NULL,
    day_of_week INT NOT NULL,
    is_weekend BOOLEAN NOT NULL,
    fiscal_year INT,
    fiscal_quarter INT
)
;

-- Fact: fact_raw_trades (Grain: One row per trade)
CREATE TABLE IF NOT EXISTS gold.fact_raw_trades (
    fact_id STRING NOT NULL,
    event_date DATE NOT NULL,
    event_timestamp TIMESTAMP
)
;

-- Fact: fact_trades (Grain: One row per trade)
CREATE TABLE IF NOT EXISTS gold.fact_trades (
    fact_id STRING NOT NULL,
    event_date DATE NOT NULL,
    event_timestamp TIMESTAMP
)
;

-- Fact: fact_trade_events (Grain: One row per event)
CREATE TABLE IF NOT EXISTS gold.fact_trade_events (
    fact_id STRING NOT NULL,
    event_date DATE NOT NULL,
    event_timestamp TIMESTAMP
)
;

-- ========================================================================
-- SEMANTIC LAYER VIEWS
-- ========================================================================
CREATE OR REPLACE VIEW semantic.vw_fact_raw_trades_detail AS
SELECT f.*
    LEFT JOIN gold.dim_date dim_date ON f.date_key = dim_date.date_key
FROM gold.fact_raw_trades f
;

CREATE OR REPLACE VIEW semantic.vw_fact_trades_detail AS
SELECT f.*
    LEFT JOIN gold.dim_date dim_date ON f.date_key = dim_date.date_key
FROM gold.fact_trades f
;

CREATE OR REPLACE VIEW semantic.vw_fact_trade_events_detail AS
SELECT f.*
    LEFT JOIN gold.dim_date dim_date ON f.date_key = dim_date.date_key
FROM gold.fact_trade_events f
;
