# ADR 0003: Agents describe, the artifact layer renders and checks

- Status: accepted
- Date: 2026-12-14
- Slice: U4

## Context

Agents wrote SQL as strings, and the formatter pasted those strings into a script. Nothing parsed the result. The U1 characterization tests pinned two defects in the PostgreSQL output: Spark `STRING` types, and views with `JOIN` before `FROM`. Reading the code for this slice found more:

- Masked views used `* EXCEPT (...)`, `SHA2` and `AES_ENCRYPT`, which PostgreSQL does not have, and one view per flagged column overwrote the last under the same name.
- Bronze and silver tables were created with metadata columns only. No source column ever reached the DDL.
- Gold tables ignored the intake's target columns, so data quality rules named columns the schema did not have.
- The generated test suite ran only on Spark, and its pipeline tests selected from `gold_layer.*`, which is not SQL.
- Every artifact carried a timestamp, so no two runs matched.
- Sensitive-column detection matched substrings, so `president` matched `sid`, and the types were banking ones.

## Decisions

1. **Agents emit structure, never SQL.** Columns carry a logical type (`STRING`, `INT`, `BIGINT`, `DOUBLE`, `DATE`, `TIMESTAMP`, `BOOLEAN`, `DECIMAL(p,s)`). Sensitive columns are a column, a table and a masking strategy. Views are a fact table and a list of joins. The `Column` contract rejects anything that is not a logical type.
2. **`delivery/artifacts/dialect.py` owns everything that differs between PostgreSQL and Databricks:** quoting, qualified names, physical types and masking expressions. Identifiers are always quoted, so a reserved word or an odd name from a messy extract is safe.
3. **Render, check, then write.** `write_artifacts` renders every artifact in memory and runs seven checks. Only if all pass are files written. A failed check writes the validation report alone, fails the run, and records the failure in the feedback log. A use case folder never holds SQL that did not pass.
4. **The checks are:** DDL parses in the target dialect; PostgreSQL DDL holds no Databricks-only type or clause; every flagged column is masked in its table's view; generated assertions parse; `graph.json` and the diagram in the spec describe the same graph; the spec carries the sensitivity disclaimer; the run record satisfies its contract.
5. **PostgreSQL output is proven on PostgreSQL.** `tests/integration/test_postgres_artifacts.py` applies the DDL to a real database, checks column types, inserts a row and reads it back through a masked view, and runs the assertions on clean and bad data. CI runs it against a service container and fails if any of those tests skip.
6. **Data quality rules become SQL assertions, not Spark tests.** An assertion is a SELECT that returns the rows breaking a rule. Only a rule that can be tied to a table and column in the generated schema becomes one, so the assertion file always runs against the schema it ships with. Every other rule is listed in `dq_assertions.json` with the reason. `NOT_NULL` and `UNIQUE` rule types have generated forms today.
7. **The lineage graph is written twice from one object:** `graph.json` in the format the graph explorer loads, and a Mermaid diagram in the spec.
8. **Only the run record may differ between runs.** No other artifact carries a timestamp or an identifier. `run_record.json` holds the code commit, contract versions, the SHA-256 of the canonical intake, and null model fields until U10.
9. **Sensitivity types live in `delivery/governance/classification.py`.** Matching is by whole name tokens. Education-record, student-identifier and demographic types replace the banking ones. Every match is a suggestion, and the spec says so with a fixed disclaimer.
10. **Markdown is rendered with Jinja2 templates** in strict mode: a field a template names that the contract does not provide is an error.

## Contract changes

| Contract | Version | Change |
|---|---|---|
| `agent_data_architect` | 2.0.0 | Bronze and silver tables carry typed columns. `pii_strategy` is now `sensitive_data_strategy`. |
| `agent_data_modeling` | 1.1.0 | Columns must be logical types. |
| `agent_senior_data_engineering` | 2.0.0 | `pii_masking` (with SQL) is now `sensitive_columns` (no SQL). Views are structured. `pipeline_tests` is removed. |
| `agent_quality_engineering` | 2.0.0 | `pii_columns` is now `sensitive_columns`. Rules carry `target_table`. |
| `agent_review_summary` | 2.0.0 | `audit_status` and `audit_findings` are now `review_status` and `review_findings`. |

## Behavior changes

- The artifact set is now `sql/ddl_complete.sql`, `tests/dq_assertions.sql`, `tests/dq_assertions.json`, `delivery_summary.md`, `sdlc_artifacts.md`, `graph.json`, `run_record.json` and `validation_report.json`. `tests/test_suite.py` and `metadata/lineage_metadata.json` are gone.
- Bronze and silver tables include their source columns. Gold tables built from a target table include its target columns.
- A table named `dim_*` or `fact_*` is modeled as that, before any name pattern is tried. University name patterns (student, course, term, enrollment, grade) were added.
- The manifest reports real paths under the chosen output directory.

## Alternatives considered

- **Build SQL with sqlglot expressions and transpile.** Rejected: the statement set is small and fixed, hand-written SQL per dialect is easier to read in review, and the parser still checks every statement.
- **Keep SQL in agent output and validate it there.** Rejected: one agent output cannot be valid in two dialects.
- **Fail the run when a rule has no generated assertion.** Rejected: a prototype with a `RANGE_CHECK` rule should still get artifacts. The rule is listed with its reason.

## Consequences and known limits

- sqlglot accepts `STRING` as a PostgreSQL type and falls back to a generic `Command` node for some invalid statements. Both cases are checked by name in `validate.py`, and the integration test is the real proof.
- A target table that is not named `dim_*` or `fact_*` and matches no name pattern is not modeled, and rules on it are listed as not generated. The modeling heuristics are still name-based.
- A semantic view joins a dimension only when the key column exists on both tables. With today's modeling that is rare, so most views select from the fact alone.
- Databricks SQL is checked by the parser only. Nothing has run it on a workspace.
- Reconciliation tests from BI metadata are still in the quality agent's output and are not rendered anywhere. BI work is deferred.
- The prompts in `delivery/pipeline/prompts/` still name the old output fields (`pii_strategy`, `pii_columns`, "Agent Audit"). Nothing sends them to a model. U5 rewrites their governance wording, and U10 must bring them in line with the contracts before enabling enrichment.
- `README.md` and the user guides still describe `test_suite.py`. The README rewrite is in U8.
