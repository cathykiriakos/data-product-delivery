-- ==========================================================================
-- DDL Script: UC-2026-001
-- Use Case ID: UC-2026-001
-- Generated: 2026-03-24 15:02:19
-- Platform: POSTGRESQL
-- ==========================================================================

CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;
CREATE SCHEMA IF NOT EXISTS semantic;

-- ========================================================================
-- BRONZE LAYER - Raw Ingestion
-- ========================================================================
-- ========================================================================
-- SILVER LAYER - Cleansed & Conformed
-- ========================================================================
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

-- Fact: fact_use_case_summary (Grain: One row per source record per day)
CREATE TABLE IF NOT EXISTS gold.fact_use_case_summary (
    fact_id STRING NOT NULL,
    event_date DATE NOT NULL,
    dim_key_1 STRING,
    measure_amount DECIMAL(18,4),
    measure_count BIGINT
)
;

-- ========================================================================
-- SEMANTIC LAYER VIEWS
-- ========================================================================
CREATE OR REPLACE VIEW semantic.vw_fact_use_case_summary_detail AS
SELECT f.*
    LEFT JOIN gold.dim_date dim_date ON f.date_key = dim_date.date_key
FROM gold.fact_use_case_summary f
;
