-- ========================================================================
-- Data quality assertions: UC-STU-2026-001
-- Dialect: postgres
-- Each statement returns the rows that break a rule. No rows means it holds.
-- 2 of 4 rules have a generated assertion.
-- The rest are listed in dq_assertions.json with the reason.
-- ========================================================================

-- assertion: student_id_present_on_enrollment
-- rule: Student ID present on enrollment [CRITICAL]
SELECT * FROM "gold"."fact_registrar_enrollment" WHERE "student_id" IS NULL;

-- assertion: grade_record_id_unique
-- rule: Grade record ID unique [CRITICAL]
SELECT "record_id", COUNT(*) AS occurrences FROM "gold"."fact_registrar_grades" GROUP BY "record_id" HAVING COUNT(*) > 1;
