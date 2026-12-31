-- ========================================================================
-- Data quality assertions: UC-FIN-2026-001
-- Dialect: postgres
-- Each statement returns the rows that break a rule. No rows means it holds.
-- 2 of 4 rules have a generated assertion.
-- The rest are listed in dq_assertions.json with the reason.
-- ========================================================================

-- assertion: customer_id_present_on_accounts
-- rule: Customer ID present on accounts [CRITICAL]
SELECT * FROM "gold"."dim_accounts" WHERE "customer_id" IS NULL;

-- assertion: transaction_id_unique
-- rule: Transaction ID unique [CRITICAL]
SELECT "transaction_id", COUNT(*) AS occurrences FROM "gold"."fact_transactions" GROUP BY "transaction_id" HAVING COUNT(*) > 1;
