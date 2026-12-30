-- ========================================================================
-- DDL Script: Student retention study
-- Use Case ID: UC-STU-2026-001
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

CREATE TABLE IF NOT EXISTS "bronze"."registrar_enrollment_raw" (
    "_record_id" TEXT NOT NULL,
    "_source_file" TEXT,
    "_source_system" TEXT,
    "_ingestion_ts" TIMESTAMP,
    "_batch_id" TEXT,
    "student_id" TEXT,
    "entry_term" TEXT,
    "program_code" TEXT,
    "class_level" TEXT,
    "enrollment_status" TEXT,
    "credits_attempted" INTEGER,
    "first_generation" TEXT,
    "residency" TEXT
);

CREATE TABLE IF NOT EXISTS "bronze"."registrar_grades_raw" (
    "_record_id" TEXT NOT NULL,
    "_source_file" TEXT,
    "_source_system" TEXT,
    "_ingestion_ts" TIMESTAMP,
    "_batch_id" TEXT,
    "record_id" TEXT,
    "student_id" TEXT,
    "term_code" TEXT,
    "course_code" TEXT,
    "credits" INTEGER,
    "final_grade" TEXT,
    "term_gpa" NUMERIC(3,2)
);

CREATE TABLE IF NOT EXISTS "bronze"."advising_contacts_raw" (
    "_record_id" TEXT NOT NULL,
    "_source_file" TEXT,
    "_source_system" TEXT,
    "_ingestion_ts" TIMESTAMP,
    "_batch_id" TEXT,
    "contact_id" TEXT,
    "student_id" TEXT,
    "advisor_netid" TEXT,
    "contact_date" DATE,
    "contact_type" TEXT,
    "minutes" INTEGER,
    "topic" TEXT
);

CREATE TABLE IF NOT EXISTS "bronze"."belonging_survey_raw" (
    "_record_id" TEXT NOT NULL,
    "_source_file" TEXT,
    "_source_system" TEXT,
    "_ingestion_ts" TIMESTAMP,
    "_batch_id" TEXT,
    "response_id" TEXT,
    "student_id" TEXT,
    "submitted_at" TIMESTAMP,
    "belonging_score" INTEGER,
    "intent_to_return" TEXT,
    "consent_to_link" TEXT
);

-- ========================================================================
-- SILVER LAYER - cleansed and conformed
-- ========================================================================

CREATE TABLE IF NOT EXISTS "silver"."registrar_enrollment_cleaned" (
    "_silver_id" TEXT NOT NULL,
    "_bronze_id" TEXT,
    "_processed_ts" TIMESTAMP,
    "_is_valid" BOOLEAN,
    "student_id" TEXT,
    "entry_term" TEXT,
    "program_code" TEXT,
    "class_level" TEXT,
    "enrollment_status" TEXT,
    "credits_attempted" INTEGER,
    "first_generation" TEXT,
    "residency" TEXT
);

CREATE TABLE IF NOT EXISTS "silver"."registrar_grades_cleaned" (
    "_silver_id" TEXT NOT NULL,
    "_bronze_id" TEXT,
    "_processed_ts" TIMESTAMP,
    "_is_valid" BOOLEAN,
    "record_id" TEXT,
    "student_id" TEXT,
    "term_code" TEXT,
    "course_code" TEXT,
    "credits" INTEGER,
    "final_grade" TEXT,
    "term_gpa" NUMERIC(3,2)
);

CREATE TABLE IF NOT EXISTS "silver"."advising_contacts_cleaned" (
    "_silver_id" TEXT NOT NULL,
    "_bronze_id" TEXT,
    "_processed_ts" TIMESTAMP,
    "_is_valid" BOOLEAN,
    "contact_id" TEXT,
    "student_id" TEXT,
    "advisor_netid" TEXT,
    "contact_date" DATE,
    "contact_type" TEXT,
    "minutes" INTEGER,
    "topic" TEXT
);

CREATE TABLE IF NOT EXISTS "silver"."belonging_survey_cleaned" (
    "_silver_id" TEXT NOT NULL,
    "_bronze_id" TEXT,
    "_processed_ts" TIMESTAMP,
    "_is_valid" BOOLEAN,
    "response_id" TEXT,
    "student_id" TEXT,
    "submitted_at" TIMESTAMP,
    "belonging_score" INTEGER,
    "intent_to_return" TEXT,
    "consent_to_link" TEXT
);

-- ========================================================================
-- GOLD LAYER - dimensional model
-- ========================================================================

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

CREATE TABLE IF NOT EXISTS "gold"."fact_registrar_enrollment" (
    "fact_id" TEXT NOT NULL,
    "event_date" DATE NOT NULL,
    "event_timestamp" TIMESTAMP,
    "student_id" TEXT,
    "entry_term" TEXT,
    "program_code" TEXT,
    "class_level" TEXT,
    "enrollment_status" TEXT,
    "credits_attempted" INTEGER,
    "first_generation" TEXT,
    "residency" TEXT
);

CREATE TABLE IF NOT EXISTS "gold"."fact_registrar_grades" (
    "fact_id" TEXT NOT NULL,
    "event_date" DATE NOT NULL,
    "event_timestamp" TIMESTAMP,
    "record_id" TEXT,
    "student_id" TEXT,
    "term_code" TEXT,
    "course_code" TEXT,
    "credits" INTEGER,
    "final_grade" TEXT,
    "term_gpa" NUMERIC(3,2)
);

-- ========================================================================
-- MASKED VIEWS - flagged columns hidden
-- ========================================================================

CREATE OR REPLACE VIEW "silver"."registrar_enrollment_cleaned_masked" AS
SELECT
    "_silver_id",
    "_bronze_id",
    "_processed_ts",
    "_is_valid",
    md5(CAST("student_id" AS TEXT)) AS "student_id",
    "entry_term",
    "program_code",
    "class_level",
    "enrollment_status",
    "credits_attempted",
    '[REDACTED]' AS "first_generation",
    "residency"
FROM "silver"."registrar_enrollment_cleaned";

CREATE OR REPLACE VIEW "silver"."registrar_grades_cleaned_masked" AS
SELECT
    "_silver_id",
    "_bronze_id",
    "_processed_ts",
    "_is_valid",
    "record_id",
    md5(CAST("student_id" AS TEXT)) AS "student_id",
    "term_code",
    "course_code",
    "credits",
    '[REDACTED]' AS "final_grade",
    "term_gpa"
FROM "silver"."registrar_grades_cleaned";

CREATE OR REPLACE VIEW "silver"."advising_contacts_cleaned_masked" AS
SELECT
    "_silver_id",
    "_bronze_id",
    "_processed_ts",
    "_is_valid",
    "contact_id",
    md5(CAST("student_id" AS TEXT)) AS "student_id",
    md5(CAST("advisor_netid" AS TEXT)) AS "advisor_netid",
    "contact_date",
    "contact_type",
    "minutes",
    "topic"
FROM "silver"."advising_contacts_cleaned";

CREATE OR REPLACE VIEW "silver"."belonging_survey_cleaned_masked" AS
SELECT
    "_silver_id",
    "_bronze_id",
    "_processed_ts",
    "_is_valid",
    "response_id",
    md5(CAST("student_id" AS TEXT)) AS "student_id",
    "submitted_at",
    "belonging_score",
    "intent_to_return",
    "consent_to_link"
FROM "silver"."belonging_survey_cleaned";

-- ========================================================================
-- SEMANTIC LAYER VIEWS
-- ========================================================================

CREATE OR REPLACE VIEW "semantic"."vw_fact_registrar_enrollment_detail" AS
SELECT f.*
FROM "gold"."fact_registrar_enrollment" AS f;

CREATE OR REPLACE VIEW "semantic"."vw_fact_registrar_grades_detail" AS
SELECT f.*
FROM "gold"."fact_registrar_grades" AS f;
