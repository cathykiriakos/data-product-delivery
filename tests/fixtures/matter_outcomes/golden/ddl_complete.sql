-- ========================================================================
-- DDL Script: Matter cycle time and outcomes
-- Use Case ID: UC-LEG-2026-001
-- Dialect: postgres
-- ========================================================================

-- ========================================================================
-- SCHEMAS
-- ========================================================================

CREATE SCHEMA IF NOT EXISTS "bronze";

CREATE SCHEMA IF NOT EXISTS "silver";

CREATE SCHEMA IF NOT EXISTS "gold";

CREATE SCHEMA IF NOT EXISTS "semantic";

-- ========================================================================
-- BRONZE LAYER - raw ingestion
-- ========================================================================

CREATE TABLE IF NOT EXISTS "bronze"."matters_raw" (
    "_record_id" TEXT NOT NULL,
    "_source_file" TEXT,
    "_source_system" TEXT,
    "_ingestion_ts" TIMESTAMP,
    "_batch_id" TEXT,
    "matter_id" TEXT,
    "client_id" TEXT,
    "practice_area" TEXT,
    "matter_type" TEXT,
    "opened_on" DATE,
    "closed_on" DATE,
    "status" TEXT,
    "outcome" TEXT,
    "court" TEXT,
    "docket_number" TEXT,
    "responsible_attorney" TEXT,
    "opposing_party" TEXT,
    "matter_description" TEXT
);

CREATE TABLE IF NOT EXISTS "bronze"."time_entries_raw" (
    "_record_id" TEXT NOT NULL,
    "_source_file" TEXT,
    "_source_system" TEXT,
    "_ingestion_ts" TIMESTAMP,
    "_batch_id" TEXT,
    "entry_id" TEXT,
    "matter_id" TEXT,
    "timekeeper_id" TEXT,
    "timekeeper_name" TEXT,
    "work_date" DATE,
    "hours" NUMERIC(2,1),
    "billing_rate" INTEGER
);

CREATE TABLE IF NOT EXISTS "bronze"."client_intake_raw" (
    "_record_id" TEXT NOT NULL,
    "_source_file" TEXT,
    "_source_system" TEXT,
    "_ingestion_ts" TIMESTAMP,
    "_batch_id" TEXT,
    "client_id" TEXT,
    "client_name" TEXT,
    "industry" TEXT,
    "country" TEXT,
    "contact_name" TEXT,
    "contact_email" TEXT,
    "contact_phone" TEXT,
    "engagement_letter_on" DATE,
    "conflicts_check_on" DATE
);

-- ========================================================================
-- SILVER LAYER - cleansed and conformed
-- ========================================================================

CREATE TABLE IF NOT EXISTS "silver"."matters_cleaned" (
    "_silver_id" TEXT NOT NULL,
    "_bronze_id" TEXT,
    "_processed_ts" TIMESTAMP,
    "_is_valid" BOOLEAN,
    "matter_id" TEXT,
    "client_id" TEXT,
    "practice_area" TEXT,
    "matter_type" TEXT,
    "opened_on" DATE,
    "closed_on" DATE,
    "status" TEXT,
    "outcome" TEXT,
    "court" TEXT,
    "docket_number" TEXT,
    "responsible_attorney" TEXT,
    "opposing_party" TEXT,
    "matter_description" TEXT
);

CREATE TABLE IF NOT EXISTS "silver"."time_entries_cleaned" (
    "_silver_id" TEXT NOT NULL,
    "_bronze_id" TEXT,
    "_processed_ts" TIMESTAMP,
    "_is_valid" BOOLEAN,
    "entry_id" TEXT,
    "matter_id" TEXT,
    "timekeeper_id" TEXT,
    "timekeeper_name" TEXT,
    "work_date" DATE,
    "hours" NUMERIC(2,1),
    "billing_rate" INTEGER
);

CREATE TABLE IF NOT EXISTS "silver"."client_intake_cleaned" (
    "_silver_id" TEXT NOT NULL,
    "_bronze_id" TEXT,
    "_processed_ts" TIMESTAMP,
    "_is_valid" BOOLEAN,
    "client_id" TEXT,
    "client_name" TEXT,
    "industry" TEXT,
    "country" TEXT,
    "contact_name" TEXT,
    "contact_email" TEXT,
    "contact_phone" TEXT,
    "engagement_letter_on" DATE,
    "conflicts_check_on" DATE
);

-- ========================================================================
-- GOLD LAYER - dimensional model
-- ========================================================================

CREATE TABLE IF NOT EXISTS "gold"."dim_time_entries" (
    "time_entries_key" TEXT NOT NULL,
    "time_entries_id" TEXT NOT NULL,
    "entry_id" TEXT,
    "matter_id" TEXT,
    "timekeeper_id" TEXT,
    "timekeeper_name" TEXT,
    "work_date" DATE,
    "hours" NUMERIC(2,1),
    "billing_rate" INTEGER,
    "_effective_from" TIMESTAMP NOT NULL,
    "_effective_to" TIMESTAMP,
    "_is_current" BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS "gold"."fact_use_case_summary" (
    "fact_id" TEXT NOT NULL,
    "event_date" DATE NOT NULL,
    "dim_key_1" TEXT,
    "measure_amount" NUMERIC(18,4),
    "measure_count" BIGINT
);

-- ========================================================================
-- MASKED VIEWS - flagged columns hidden
-- ========================================================================

CREATE OR REPLACE VIEW "silver"."matters_cleaned_masked" AS
SELECT
    "_silver_id",
    "_bronze_id",
    "_processed_ts",
    "_is_valid",
    md5(CAST("matter_id" AS TEXT)) AS "matter_id",
    md5(CAST("client_id" AS TEXT)) AS "client_id",
    "practice_area",
    "matter_type",
    "opened_on",
    "closed_on",
    "status",
    "outcome",
    "court",
    md5(CAST("docket_number" AS TEXT)) AS "docket_number",
    md5(CAST("responsible_attorney" AS TEXT)) AS "responsible_attorney",
    md5(CAST("opposing_party" AS TEXT)) AS "opposing_party",
    '[REDACTED]' AS "matter_description"
FROM "silver"."matters_cleaned";

CREATE OR REPLACE VIEW "silver"."time_entries_cleaned_masked" AS
SELECT
    "_silver_id",
    "_bronze_id",
    "_processed_ts",
    "_is_valid",
    "entry_id",
    md5(CAST("matter_id" AS TEXT)) AS "matter_id",
    "timekeeper_id",
    md5(CAST("timekeeper_name" AS TEXT)) AS "timekeeper_name",
    "work_date",
    "hours",
    '[REDACTED]' AS "billing_rate"
FROM "silver"."time_entries_cleaned";

CREATE OR REPLACE VIEW "silver"."client_intake_cleaned_masked" AS
SELECT
    "_silver_id",
    "_bronze_id",
    "_processed_ts",
    "_is_valid",
    md5(CAST("client_id" AS TEXT)) AS "client_id",
    md5(CAST("client_name" AS TEXT)) AS "client_name",
    "industry",
    "country",
    md5(CAST("contact_name" AS TEXT)) AS "contact_name",
    md5(CAST("contact_email" AS TEXT)) AS "contact_email",
    '***' || RIGHT(CAST("contact_phone" AS TEXT), 4) AS "contact_phone",
    "engagement_letter_on",
    "conflicts_check_on"
FROM "silver"."client_intake_cleaned";

-- ========================================================================
-- SEMANTIC LAYER VIEWS
-- ========================================================================

CREATE OR REPLACE VIEW "semantic"."vw_fact_use_case_summary_detail" AS
SELECT f.*
FROM "gold"."fact_use_case_summary" AS f;
