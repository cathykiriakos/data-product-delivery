# The Databricks target

Databricks runs the same `delivery` package as the Docker target. There is no second copy of the pipeline, the wizard or the schema here. What this folder adds is the way in:

| Path | What it is |
|---|---|
| `notebooks/01_Setup_Schema.py` | Creates the platform's tables in Unity Catalog from the table manifest, seeds the pick lists, creates an `artifacts` volume |
| `notebooks/02_Load_Demo.py` | Submits the student retention demo as a Sandbox use case, the way the wizard would |
| `notebooks/03_Run_Pipeline.py` | Runs the seven agents on a stored use case, writes validated artifacts to the volume, records the run |
| `sql/schema.sql` | The Unity Catalog schema, rendered from `delivery/persistence/manifest.yaml`. Generated: do not edit. |
| `app/` | A Databricks Apps deployment of the intake wizard. `build.py` assembles the folder to deploy. |
| `mcp_server/server.py` | An MCP server whose tools call the same services the web app calls, against a SQL warehouse |
| `workflows/run_pipeline_job.json` | A job definition that runs notebook 03 |

## How it connects

The storage layer is one class, `SqlRepository`, that builds every statement from the table manifest and a dialect target. `delivery/persistence/unity_catalog.py` gives it the Databricks dialect, a catalog, and one of two connections:

- **Spark.** In a notebook, `spark_connection(spark)` wraps the session the notebook already has. No SQL warehouse is needed. The three notebooks use this.
- **SQL warehouse.** Outside a notebook, the Databricks SQL connector. `open_repository` chooses it when `DEPLOYMENT_MODE=databricks` and these are set:

```
DATABRICKS_HOST        workspace URL or host name
DATABRICKS_HTTP_PATH   the warehouse's HTTP path
DATABRICKS_TOKEN       a personal access token
DELIVERY_CATALOG         the catalog the platform schema lives in
```

The platform's own tables go in the `delivery` schema of that catalog. Generated DDL for a use case is written with the catalog in every name and `USING DELTA` on every table. It is parsed before it is written and executed against nothing: artifacts are files for a person to review.

## Getting started

1. Clone the repository into a Git folder in the workspace.
2. Create the catalog, or choose one you can create schemas in.
3. Run `notebooks/01_Setup_Schema.py` with the catalog name. Run it again any time: it creates what is missing and changes nothing stored. Choose **recreate** only to drop the schema and start over.
4. Run `notebooks/02_Load_Demo.py`, then `notebooks/03_Run_Pipeline.py`.

The notebooks install the package's four dependencies with `%pip` and import `delivery` from the Git folder. Set the `repo_root` widget if the folder cannot be derived from the notebook path.

## The intake wizard as a Databricks App

```
python databricks/app/build.py
databricks apps create <name>
databricks apps deploy <name> --source-code-path /Workspace/<path>/databricks/app/bundle
```

Add a SQL warehouse resource with key `sql-warehouse` and a secret resource with key `token` holding a personal access token when you create the app. `app.yaml` reads both. The bundle is the Docker wizard's files beside the `delivery` package, unchanged, and a test fails if they drift apart.

## What is verified

- Offline, in CI: every statement the adapter sends parses in the Databricks dialect, names are catalog-qualified, parameters are positional, the rendered schema matches the manifest, and the app bundle holds the same wizard as Docker.
- Live, on request: set `DELIVERY_TEST_CATALOG` to a scratch catalog with `DATABRICKS_HOST`, `DATABRICKS_HTTP_PATH` and `DATABRICKS_TOKEN`, and run `python -m pytest -m databricks`. The repository contract suite then runs against a real warehouse. It drops and recreates the `delivery` schema in that catalog.

Delta tables have no multi-statement transactions. A save in this repository is a delete and an insert, and on Databricks they are two statements. A failure between them leaves the row missing until the next save.

## Not done

- The Databricks App authenticates with a personal access token from a secret. OAuth for the app's service principal is not wired.
- The MCP server has not been run against a workspace. Its tools are thin calls into services that are tested elsewhere.
- No live run has been recorded. Until one is, treat this target as verified offline only.
