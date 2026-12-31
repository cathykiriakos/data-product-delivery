-- ========================================================================
-- DDL Script: Account attrition by product and channel
-- Use Case ID: UC-FIN-2026-001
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

CREATE TABLE IF NOT EXISTS "bronze"."customers_raw" (
    "_record_id" TEXT NOT NULL,
    "_source_file" TEXT,
    "_source_system" TEXT,
    "_ingestion_ts" TIMESTAMP,
    "_batch_id" TEXT,
    "customer_id" TEXT,
    "customer_name" TEXT,
    "email" TEXT,
    "phone" TEXT,
    "date_of_birth" DATE,
    "segment" TEXT,
    "region" TEXT,
    "annual_income" INTEGER,
    "credit_score" INTEGER,
    "customer_since" DATE
);

CREATE TABLE IF NOT EXISTS "bronze"."accounts_raw" (
    "_record_id" TEXT NOT NULL,
    "_source_file" TEXT,
    "_source_system" TEXT,
    "_ingestion_ts" TIMESTAMP,
    "_batch_id" TEXT,
    "account_id" TEXT,
    "customer_id" TEXT,
    "product" TEXT,
    "account_number" INTEGER,
    "opened_on" DATE,
    "closed_on" DATE,
    "status" TEXT,
    "close_reason" TEXT,
    "opening_channel" TEXT,
    "balance" NUMERIC(7,2),
    "credit_limit" INTEGER
);

CREATE TABLE IF NOT EXISTS "bronze"."transactions_raw" (
    "_record_id" TEXT NOT NULL,
    "_source_file" TEXT,
    "_source_system" TEXT,
    "_ingestion_ts" TIMESTAMP,
    "_batch_id" TEXT,
    "transaction_id" TEXT,
    "account_id" TEXT,
    "posted_on" DATE,
    "amount" NUMERIC(6,2),
    "channel" TEXT,
    "merchant_name" TEXT,
    "transaction_description" TEXT
);

-- ========================================================================
-- SILVER LAYER - cleansed and conformed
-- ========================================================================

CREATE TABLE IF NOT EXISTS "silver"."customers_cleaned" (
    "_silver_id" TEXT NOT NULL,
    "_bronze_id" TEXT,
    "_processed_ts" TIMESTAMP,
    "_is_valid" BOOLEAN,
    "customer_id" TEXT,
    "customer_name" TEXT,
    "email" TEXT,
    "phone" TEXT,
    "date_of_birth" DATE,
    "segment" TEXT,
    "region" TEXT,
    "annual_income" INTEGER,
    "credit_score" INTEGER,
    "customer_since" DATE
);

CREATE TABLE IF NOT EXISTS "silver"."accounts_cleaned" (
    "_silver_id" TEXT NOT NULL,
    "_bronze_id" TEXT,
    "_processed_ts" TIMESTAMP,
    "_is_valid" BOOLEAN,
    "account_id" TEXT,
    "customer_id" TEXT,
    "product" TEXT,
    "account_number" INTEGER,
    "opened_on" DATE,
    "closed_on" DATE,
    "status" TEXT,
    "close_reason" TEXT,
    "opening_channel" TEXT,
    "balance" NUMERIC(7,2),
    "credit_limit" INTEGER
);

CREATE TABLE IF NOT EXISTS "silver"."transactions_cleaned" (
    "_silver_id" TEXT NOT NULL,
    "_bronze_id" TEXT,
    "_processed_ts" TIMESTAMP,
    "_is_valid" BOOLEAN,
    "transaction_id" TEXT,
    "account_id" TEXT,
    "posted_on" DATE,
    "amount" NUMERIC(6,2),
    "channel" TEXT,
    "merchant_name" TEXT,
    "transaction_description" TEXT
);

-- ========================================================================
-- GOLD LAYER - dimensional model
-- ========================================================================

CREATE TABLE IF NOT EXISTS "gold"."dim_customers" (
    "customers_key" TEXT NOT NULL,
    "customers_id" TEXT NOT NULL,
    "customer_id" TEXT,
    "customer_name" TEXT,
    "email" TEXT,
    "phone" TEXT,
    "date_of_birth" DATE,
    "segment" TEXT,
    "region" TEXT,
    "annual_income" INTEGER,
    "credit_score" INTEGER,
    "customer_since" DATE,
    "_effective_from" TIMESTAMP NOT NULL,
    "_effective_to" TIMESTAMP,
    "_is_current" BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS "gold"."dim_accounts" (
    "accounts_key" TEXT NOT NULL,
    "accounts_id" TEXT NOT NULL,
    "account_id" TEXT,
    "customer_id" TEXT,
    "product" TEXT,
    "account_number" INTEGER,
    "opened_on" DATE,
    "closed_on" DATE,
    "status" TEXT,
    "close_reason" TEXT,
    "opening_channel" TEXT,
    "balance" NUMERIC(7,2),
    "credit_limit" INTEGER,
    "_effective_from" TIMESTAMP NOT NULL,
    "_effective_to" TIMESTAMP,
    "_is_current" BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS "gold"."dim_date" (
    "date_key" INTEGER NOT NULL,
    "full_date" DATE NOT NULL,
    "year" INTEGER NOT NULL,
    "quarter" INTEGER NOT NULL,
    "month" INTEGER NOT NULL,
    "day_of_week" INTEGER NOT NULL,
    "is_weekend" BOOLEAN NOT NULL,
    "fiscal_year" INTEGER,
    "fiscal_quarter" INTEGER
);

CREATE TABLE IF NOT EXISTS "gold"."fact_transactions" (
    "fact_id" TEXT NOT NULL,
    "event_date" DATE NOT NULL,
    "event_timestamp" TIMESTAMP,
    "transaction_id" TEXT,
    "account_id" TEXT,
    "posted_on" DATE,
    "amount" NUMERIC(6,2),
    "channel" TEXT,
    "merchant_name" TEXT,
    "transaction_description" TEXT
);

-- ========================================================================
-- MASKED VIEWS - flagged columns hidden
-- ========================================================================

CREATE OR REPLACE VIEW "silver"."customers_cleaned_masked" AS
SELECT
    "_silver_id",
    "_bronze_id",
    "_processed_ts",
    "_is_valid",
    "customer_id",
    '[REDACTED]' AS "customer_name",
    '[REDACTED]' AS "email",
    '[REDACTED]' AS "phone",
    EXTRACT(YEAR FROM "date_of_birth") AS "date_of_birth",
    "segment",
    "region",
    '[REDACTED]' AS "annual_income",
    '[REDACTED]' AS "credit_score",
    "customer_since"
FROM "silver"."customers_cleaned";

CREATE OR REPLACE VIEW "silver"."accounts_cleaned_masked" AS
SELECT
    "_silver_id",
    "_bronze_id",
    "_processed_ts",
    "_is_valid",
    "account_id",
    "customer_id",
    "product",
    md5(CAST("account_number" AS TEXT)) AS "account_number",
    "opened_on",
    "closed_on",
    "status",
    "close_reason",
    "opening_channel",
    '[REDACTED]' AS "balance",
    '[REDACTED]' AS "credit_limit"
FROM "silver"."accounts_cleaned";

CREATE OR REPLACE VIEW "silver"."transactions_cleaned_masked" AS
SELECT
    "_silver_id",
    "_bronze_id",
    "_processed_ts",
    "_is_valid",
    "transaction_id",
    "account_id",
    "posted_on",
    "amount",
    "channel",
    '[REDACTED]' AS "merchant_name",
    '[REDACTED]' AS "transaction_description"
FROM "silver"."transactions_cleaned";

-- ========================================================================
-- SEMANTIC LAYER VIEWS
-- ========================================================================

CREATE OR REPLACE VIEW "semantic"."vw_fact_transactions_detail" AS
SELECT f.*
FROM "gold"."fact_transactions" AS f;
