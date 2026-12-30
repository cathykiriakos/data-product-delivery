# ADR 0005: A persistence port, and one table manifest

- Status: accepted
- Date: 2026-12-14
- Slice: U6

## Context

Nothing was stored. The wizard's save was `pass` on Databricks and a JSON file on PostgreSQL, while the pipeline's loaders read ten tables the wizard never wrote. PostgreSQL schema setup raised `NotImplementedError`, the CSV loader's load step was `pass`, and Compose passed an argument the setup script rejected. The loaders that did exist were three copies of the same raw SQL, in the viewer, the graph explorer and the demo runner, each swallowing every exception.

The schema had drifted: 70 tables on PostgreSQL, 44 on Unity Catalog, 38 shared. Most were never referenced by code, including the approval, audit and override tables.

## Decisions

1. **One port.** `delivery/persistence/port.py` defines `Repository`: use cases, runs, feedback and pick lists. UI code, the pipeline and the entrypoints depend on it and write no SQL. `open_repository` is the only place that picks an adapter.
2. **The intake is stored whole.** A use case is one row holding the intake as the JSON document the intake contract validates, plus a few projected columns for listing and date checks (tier, owner, classification, submission date, IRB expiry). Intake rows are open dictionaries from wizards, seed files and extracts, so a normalized table per collection would either drop keys or grow a column per source. The contract is the schema. The database stores what it validated.
3. **One table manifest.** `delivery/persistence/manifest.yaml` declares nine tables in logical types. `python -m delivery.persistence.render` writes `docker/docker/schema.sql`, which is checked in and marked as generated. A test and a CI step fail if it is stale. The manifest holds only tables the code reads or writes.
4. **The platform schema has its own namespace**, `delivery`. Tables the pipeline generates for a use case live in `bronze`, `silver`, `gold` and `semantic`, and neither can collide with the other or with the old tables in `public`.
5. **Schema setup creates what is missing and never changes or drops anything.** It is the only path that applies the schema, and it is safe on every start. The database records the manifest version. If it differs from the code's, setup stops and says so. `--recreate` drops the `delivery` schema and everything in it, and it is never implied.
6. **One SQL implementation for both dialects.** `SqlRepository` builds its statements from the manifest and the dialect target, using only INSERT, DELETE and SELECT. An upsert is a delete and an insert in one transaction, so it needs neither `ON CONFLICT` nor `MERGE`. The PostgreSQL adapter is thirteen lines: a connection.
7. **The same contract tests run against every implementation**: the in-memory repository, the SQL repository on SQLite through a test shim, and PostgreSQL in CI. SQLite is not a supported backend. It is there so the SQL is exercised on a machine with no database.
8. **A run is recorded when it ends, completed or failed**: status, errors, the run record, the files written, the sensitive columns flagged and the lineage graph. This is the persistence for sensitivity findings and for lineage that the audit found stubbed.
9. **Feedback goes to the repository** when there is one, and to files when there is not. The Spark write inside the feedback loop is gone.
10. **Two platform names.** `delivery/platform.py` maps every legacy name (`standalone`, `generic`, `postgresql`, `docker`) to `postgres` or `databricks`, and resolves the active one from the environment and then config. An unknown name is an error.
11. **CI starts the whole stack.** A `compose` job brings up the database, runs schema setup twice, seeds a use case from CSV, runs the pipeline against the stored intake, checks the rows, and waits for the web app to report healthy.

## Differences from the plan

- **Fewer tables.** The plan listed separate tables for sources, columns, requirements, quality rules and stakeholders. They are inside the intake document (decision 2). A footprint table waits for U11, which defines what it holds.
- **No drop-and-recreate on setup.** The plan had schema setup drop and recreate the manifest tables. Run on every start, that would erase every saved use case. Setup now only creates, and recreation is an explicit flag (decision 5).
- **The old tables are left alone.** The plan's test said setup against an old database "leaves only the manifest tables". Setup does not touch `public`. Old tables there are simply unused.

## What was removed or replaced

- The 1,100-line `docker/docker/schema.sql` (46 tables) is replaced by the rendered file. `bi_metadata_schema.sql` stays, with the deferred BI work.
- `docker/app/schema_setup.py` and `docker/app/csv_bulk_loader.py` are now thin entry scripts over `delivery.persistence.setup` and `delivery.persistence.seed`.
- `docker/docker/migration_add_business_domains.sql` is deleted. It migrated a table that no longer exists.
- The raw SQL loaders in the viewer, the graph explorer and the demo runner.

## Alternatives considered

- **An ORM.** Rejected: nine tables, two dialects, and one of them has no ORM dialect worth trusting.
- **Alembic.** Rejected for now: no workable Unity Catalog story, and no production data to migrate. The version check makes the absence of migrations explicit. Revisit when a deployment holds data worth keeping.
- **JSONB for the intake.** Rejected: plain text is the same on both dialects, and nothing queries inside the document.
- **Keep the normalized tables and write to them.** Rejected: it would freeze the intake's shape in DDL just as U5 and U14 are changing it.

## Consequences and known limits

The three wizard limits below were closed in U7 (ADR 0006).

- A manifest change is a version bump, and existing databases must be recreated. That is acceptable only while there is no data to keep.
- The wizard still does not save. U7 calls `save_use_case` on submit. Until then a use case reaches the database through the seed command.
- The wizard's unit admin screen still runs raw SQL against a table that no longer exists, and will show an error. U7 rebuilds it on the port. `docs/user-guides/operations/MANAGING_REFERENCE_DATA.md` is marked out of date.
- The wizard keeps a `DATABRICKS_AVAILABLE` flag that is now always true, guarding Spark branches U7 removes.
- The Unity Catalog adapter is U9. `open_repository` returns nothing on Databricks until then.
- Each repository call opens and closes a connection. That is fine at this scale and wrong for a busy service.
