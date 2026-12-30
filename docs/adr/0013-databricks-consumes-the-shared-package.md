# ADR 0013: Databricks consumes the shared package

Date: 2026-12-30
Status: Accepted

## Context

The repository had two products under one name. The Docker target ran the shared `delivery` package. The Databricks target was a second copy of older code: ten notebooks and ten modules under `databricks/app` (about 13,000 lines) written against the earlier 26-table schema, seven duplicated prompts, hand-written Unity Catalog DDL for 44 tables, and a sample corpus for the banking demo. Notebook 05 imported modules that exist only under `docker/app`, so it could not run as deployed. Nothing under `databricks/` was tested.

On 2026-12-30 Cathy asked for the Databricks option to stay, as a second way to deliver, done cleanly.

## Decision

1. **One package, two adapters.** `SqlRepository` already builds every statement from the table manifest and a dialect `Target`. `delivery/persistence/unity_catalog.py` adds `UnityCatalogRepository`: the Databricks dialect, a catalog, and a connection. `open_repository` chooses it when `DEPLOYMENT_MODE=databricks` and `DATABRICKS_HOST`, `DATABRICKS_HTTP_PATH`, `DATABRICKS_TOKEN` and `DELIVERY_CATALOG` are set. The wizard, the viewer, the CLI and the services need no change.
2. **Two connections, one shape.** `warehouse_connection` opens the Databricks SQL connector against a SQL warehouse, for everything outside the workspace. `spark_connection` wraps a notebook's `spark` session to look like a DB-API connection, so notebooks need no warehouse and no extra package. The connector and Spark both take positional `?` markers; `Target.placeholder` names the marker per dialect and `SqlRepository` uses it instead of a hard-coded `%s`.
3. **One schema source.** `databricks/sql/schema.sql` is rendered from the manifest, without a catalog, and `python -m delivery.persistence.render --check` fails in CI if it drifts. The adapter applies the same statements with every name catalog-qualified. The 44 hand-written tables are deleted.
4. **Thin notebooks.** Three notebooks replace ten: set up the schema and seed the pick lists, load the demo, run the pipeline. Each installs the package's four dependencies and imports `delivery` from the Git folder. They hold widgets, a dozen lines of calls, and output. Logic stays in the package.
5. **The wizard is the wizard.** The Databricks App is `docker/app` beside `delivery`, assembled by `databricks/app/build.py`. A test fails if a bundled file differs from the Docker one. `databricks/app/streamlit_app_databricks.py` and the other copies are deleted.
6. **The MCP server calls services.** `databricks/mcp_server/server.py` has seven tools, each a call into `delivery.services` or the repository. The 669-line server that ran its own SQL through the Statement Execution API is deleted.
7. **Live verification is opt-in and honest.** The repository contract suite gains a `databricks` parameter that runs when `DELIVERY_TEST_CATALOG` names a scratch catalog and skips otherwise. Until someone runs it, the target is verified offline only, and the folder's README says so.

## Deleted

`databricks/app/*.py`, `databricks/prompts/`, `databricks/utils/`, `databricks/config/`, `databricks/volumes/` (the credit-risk corpus), the ten notebooks, the six hand-written SQL files and `schema_databricks.sql`, the two job definitions, `PATH_HELPER_GUIDE.md`, `tests/e2e_databricks/`, `tests/run_databricks_e2e.py`, `tests/databricks_autorun.py`, `tests/quick_test.sh`, the `.vscode` launch tasks and `mcp.json`, all of which targeted the deleted code.

## Consequences

- A Delta save is two statements, not one transaction. The repository's upsert is a delete and an insert, and a failure between them leaves the row missing until the next save. This is documented in the adapter and the folder README.
- The Databricks App authenticates with a personal access token from an app secret. OAuth for the app's service principal is not wired.
- `databricks/notebooks` stays out of `ruff`, because `spark` and `dbutils` are provided at run time. Everything else under `databricks/` is linted.
- The banking-term scan no longer needs an entry for `databricks/`. The last pending entries are the two legacy modules under `docker/app`, which U12 removes.
- `pyspark` and `databricks-sdk` are no longer needed anywhere. They leave `docker/requirements.txt` in U12 with the legacy modules that imported them.
