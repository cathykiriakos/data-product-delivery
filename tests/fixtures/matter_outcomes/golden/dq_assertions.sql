-- ========================================================================
-- Data quality assertions: UC-LEG-2026-001
-- Dialect: postgres
-- Each statement returns the rows that break a rule. No rows means it holds.
-- 2 of 4 rules have a generated assertion.
-- The rest are listed in dq_assertions.json with the reason.
-- ========================================================================

-- assertion: matter_id_present_on_time_entries
-- rule: Matter ID present on time entries [CRITICAL]
SELECT * FROM "gold"."dim_time_entries" WHERE "matter_id" IS NULL;

-- assertion: time_entry_id_unique
-- rule: Time entry ID unique [CRITICAL]
SELECT "entry_id", COUNT(*) AS occurrences FROM "gold"."dim_time_entries" GROUP BY "entry_id" HAVING COUNT(*) > 1;
