"""
NiData Databricks MCP Server

Custom stdio MCP server that wraps NiData's Databricks operations as 8 tools.
Connects to Databricks via WorkspaceClient (databricks-sdk) and uses the
SQL Statement Execution API for all queries — no local PySpark required.

Usage:
    python databricks/mcp_server/nidata_databricks_mcp.py

Environment variables (required):
    DATABRICKS_HOST     e.g. https://adb-123456789.12.azuredatabricks.net
    DATABRICKS_TOKEN    Personal Access Token (dapi...)
    NIDATA_CATALOG      Unity Catalog name, e.g. nidata_dev
    NIDATA_SCHEMA       Schema name, e.g. nidata (default: nidata)
    DEPLOYMENT_MODE     databricks | standalone (default: databricks)
"""

import os
import sys
import json
import time
import logging
from typing import Any, Optional

# ---------------------------------------------------------------------------
# Graceful import — mcp and databricks-sdk are optional at import time so the
# module can be imported in test environments without all deps installed.
# ---------------------------------------------------------------------------
try:
    from mcp.server.fastmcp import FastMCP
    _MCP_AVAILABLE = True
except ImportError:
    _MCP_AVAILABLE = False
    FastMCP = None

try:
    from databricks.sdk import WorkspaceClient
    from databricks.sdk.service.sql import StatementState, ExecuteStatementRequestOnWaitTimeout
    _DATABRICKS_SDK_AVAILABLE = True
except ImportError:
    _DATABRICKS_SDK_AVAILABLE = False
    WorkspaceClient = None
    StatementState = None

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration helpers
# ---------------------------------------------------------------------------

def _host() -> str:
    host = os.environ.get("DATABRICKS_HOST", "")
    if host and not host.startswith("https://"):
        host = "https://" + host
    return host.rstrip("/")


def _token() -> str:
    return os.environ.get("DATABRICKS_TOKEN", "")


def _catalog() -> str:
    return os.environ.get("NIDATA_CATALOG", "nidata_dev")


def _schema() -> str:
    return os.environ.get("NIDATA_SCHEMA", "use_cases")


def _deployment_mode() -> str:
    return os.environ.get("DEPLOYMENT_MODE", "databricks")


def _qualified(table: str) -> str:
    """Return fully-qualified table name: catalog.schema.table"""
    return f"{_catalog()}.{_schema()}.{table}"


# ---------------------------------------------------------------------------
# Databricks client factory
# ---------------------------------------------------------------------------

def _get_client() -> "WorkspaceClient":
    if not _DATABRICKS_SDK_AVAILABLE:
        raise RuntimeError(
            "databricks-sdk is not installed. "
            "Run: pip install databricks-sdk>=0.32.0"
        )
    host = _host()
    token = _token()
    if not host or not token:
        raise RuntimeError(
            "DATABRICKS_HOST and DATABRICKS_TOKEN environment variables must be set."
        )
    return WorkspaceClient(host=host, token=token)


# ---------------------------------------------------------------------------
# SQL execution helper
# ---------------------------------------------------------------------------

_POLL_INTERVAL_SECONDS = 2
_MAX_WAIT_SECONDS = 300  # 5 minutes


def _execute_sql(
    client: "WorkspaceClient",
    sql: str,
    warehouse_id: Optional[str] = None,
    max_rows: int = 1000,
) -> dict:
    """
    Execute SQL via Statement Execution API and wait for completion.

    Returns dict with keys: status, columns, rows, error
    """
    # Discover warehouse_id if not provided
    if warehouse_id is None:
        warehouses = list(client.warehouses.list())
        running = [w for w in warehouses if w.state and w.state.value in ("RUNNING", "STARTING")]
        if not running:
            # Fall back to first available
            running = warehouses
        if not running:
            return {
                "status": "error",
                "error": "No SQL warehouses found in workspace. Create a SQL warehouse first.",
                "rows": [],
                "columns": [],
            }
        warehouse_id = running[0].id

    stmt = client.statement_execution.execute_statement(
        warehouse_id=warehouse_id,
        statement=sql,
        wait_timeout="30s",
        on_wait_timeout=ExecuteStatementRequestOnWaitTimeout.CONTINUE,
    )

    # Poll until terminal state
    deadline = time.time() + _MAX_WAIT_SECONDS
    while True:
        state = stmt.status.state if stmt.status else None
        if state in (StatementState.SUCCEEDED, StatementState.FAILED, StatementState.CANCELED, StatementState.CLOSED):
            break
        if time.time() > deadline:
            return {"status": "timeout", "error": "SQL execution timed out.", "rows": [], "columns": []}
        time.sleep(_POLL_INTERVAL_SECONDS)
        stmt = client.statement_execution.get_statement(stmt.statement_id)

    if stmt.status.state != StatementState.SUCCEEDED:
        error_msg = getattr(stmt.status, "error", {})
        if hasattr(error_msg, "message"):
            error_msg = error_msg.message
        return {"status": "error", "error": str(error_msg), "rows": [], "columns": []}

    # Extract results
    columns = []
    rows = []
    if stmt.manifest and stmt.manifest.schema and stmt.manifest.schema.columns:
        columns = [c.name for c in stmt.manifest.schema.columns]
    if stmt.result and stmt.result.data_array:
        rows = stmt.result.data_array[:max_rows]

    return {"status": "success", "columns": columns, "rows": rows, "error": None}


# ---------------------------------------------------------------------------
# MCP server definition
# ---------------------------------------------------------------------------

if _MCP_AVAILABLE:
    mcp = FastMCP("NiDataDatabricks")

    @mcp.tool()
    def nidata_health_check() -> str:
        """
        Test workspace connectivity and catalog access.

        Returns current user info, workspace host, and a SHOW CATALOGS result
        to verify Unity Catalog is reachable and NIDATA_CATALOG exists.
        """
        try:
            client = _get_client()
            me = client.current_user.me()
            user_info = {
                "user_name": me.user_name,
                "display_name": me.display_name,
                "active": me.active,
            }
        except Exception as exc:
            return json.dumps({"status": "error", "error": str(exc)})

        # Check catalog access
        try:
            result = _execute_sql(client, "SHOW CATALOGS")
            catalogs = [row[0] for row in result.get("rows", [])]
            catalog_exists = _catalog() in catalogs
        except Exception as exc:
            catalogs = []
            catalog_exists = False

        return json.dumps({
            "status": "ok",
            "workspace_host": _host(),
            "current_user": user_info,
            "nidata_catalog": _catalog(),
            "catalog_exists_in_workspace": catalog_exists,
            "all_catalogs": catalogs,
        }, indent=2)


    @mcp.tool()
    def nidata_list_use_cases(status_filter: Optional[str] = None) -> str:
        """
        Query use_case_master table and return all use cases.

        Args:
            status_filter: Optional status to filter by (e.g. 'ACTIVE', 'DRAFT')
        """
        try:
            client = _get_client()
            table = _qualified("use_case_master")
            where = f"WHERE status = '{status_filter}'" if status_filter else ""
            sql = f"""
                SELECT use_case_id, use_case_name, business_domain, status,
                       complexity_level, priority_level, created_date
                FROM {table}
                {where}
                ORDER BY created_date DESC
            """
            result = _execute_sql(client, sql.strip())
            return json.dumps(result, indent=2)
        except Exception as exc:
            return json.dumps({"status": "error", "error": str(exc)})


    @mcp.tool()
    def nidata_query_catalog(sql: str) -> str:
        """
        Execute an arbitrary read-only SQL statement against Unity Catalog.

        Use this for ad-hoc queries against NiData tables. SQL is executed
        via the Statement Execution API. Only SELECT statements are recommended;
        DDL/DML should use dedicated tools.

        Args:
            sql: SQL statement to execute (SELECT recommended)
        """
        try:
            client = _get_client()
            result = _execute_sql(client, sql)
            return json.dumps(result, indent=2)
        except Exception as exc:
            return json.dumps({"status": "error", "error": str(exc)})


    @mcp.tool()
    def nidata_setup_schema(
        drop_existing: bool = False,
        catalog_name: Optional[str] = None,
        schema_name: Optional[str] = None,
    ) -> str:
        """
        Create the NiData catalog, schema, and all Delta tables in Unity Catalog.

        Reads the DDL from databricks/sql/schema_databricks.sql and executes
        each statement via the Statement Execution API.

        Args:
            drop_existing: If True, drops and recreates tables (USE WITH CAUTION)
            catalog_name: Override NIDATA_CATALOG env var
            schema_name: Override NIDATA_SCHEMA env var
        """
        catalog = catalog_name or _catalog()
        schema = schema_name or _schema()

        try:
            client = _get_client()
        except Exception as exc:
            return json.dumps({"status": "error", "error": str(exc)})

        # Locate schema SQL file
        repo_root = _repo_root()
        schema_sql_path = os.path.join(repo_root, "databricks", "sql", "schema_databricks.sql")
        if not os.path.exists(schema_sql_path):
            return json.dumps({
                "status": "error",
                "error": f"Schema SQL not found at: {schema_sql_path}",
            })

        with open(schema_sql_path, "r") as f:
            raw_sql = f.read()

        # Replace catalog/schema placeholders
        raw_sql = raw_sql.replace("${catalog}", catalog).replace("${schema}", schema)
        raw_sql = raw_sql.replace("nidata_catalog", catalog).replace("nidata.", f"{catalog}.{schema}.")

        # Split into individual statements
        statements = [s.strip() for s in raw_sql.split(";") if s.strip()]

        results = []
        errors = []
        for i, stmt in enumerate(statements):
            if not stmt or stmt.startswith("--"):
                continue
            r = _execute_sql(client, stmt)
            if r["status"] == "error":
                errors.append({"statement_index": i, "error": r["error"], "sql": stmt[:120]})
            else:
                results.append({"statement_index": i, "status": "ok"})

        return json.dumps({
            "status": "error" if errors else "success",
            "catalog": catalog,
            "schema": schema,
            "statements_executed": len(results),
            "errors": errors,
        }, indent=2)


    @mcp.tool()
    def nidata_load_csv_data(
        table_name: Optional[str] = None,
        volume_path: Optional[str] = None,
    ) -> str:
        """
        Load CSV test data from the Databricks Volume into Delta tables.

        Reads MANIFEST.json to determine load order and expected row counts.
        Uses INSERT INTO ... SELECT * FROM read_files() for each CSV.

        Args:
            table_name: Load a single table only (None = load all from MANIFEST)
            volume_path: Override volume path (default: /Volumes/{catalog}/app_data/test_data)
        """
        catalog = _catalog()
        schema = _schema()
        volume = volume_path or f"/Volumes/{catalog}/app_data/test_data"

        try:
            client = _get_client()
        except Exception as exc:
            return json.dumps({"status": "error", "error": str(exc)})

        # Read MANIFEST from local repo (mirrors the volume contents)
        repo_root = _repo_root()
        manifest_path = os.path.join(
            repo_root, "databricks", "volumes", "app_data", "test_data", "MANIFEST.json"
        )
        if not os.path.exists(manifest_path):
            return json.dumps({"status": "error", "error": f"MANIFEST.json not found at {manifest_path}"})

        with open(manifest_path, "r") as f:
            manifest = json.load(f)

        # Flatten all files in load order
        all_files = []
        for phase in manifest.get("load_order", []):
            for entry in phase.get("files", []):
                all_files.append(entry)

        if table_name:
            all_files = [f for f in all_files if f["table"] == table_name]
            if not all_files:
                return json.dumps({"status": "error", "error": f"Table '{table_name}' not found in MANIFEST"})

        results = []
        errors = []
        for entry in all_files:
            tbl = entry["table"]
            csv_file = entry["file"]
            expected_rows = entry.get("records", 0)
            fq_table = f"{catalog}.{schema}.{tbl}"
            csv_path = f"{volume}/{csv_file}"

            # Use read_files() TVF (available in Databricks Runtime 11+)
            sql = f"""
                INSERT INTO {fq_table}
                SELECT * FROM read_files(
                    '{csv_path}',
                    format => 'csv',
                    header => true,
                    inferSchema => true
                )
            """
            r = _execute_sql(client, sql.strip())
            if r["status"] == "error":
                errors.append({"table": tbl, "file": csv_file, "error": r["error"]})
            else:
                results.append({"table": tbl, "file": csv_file, "expected_rows": expected_rows, "status": "loaded"})

        return json.dumps({
            "status": "error" if errors else "success",
            "tables_loaded": len(results),
            "results": results,
            "errors": errors,
        }, indent=2)


    @mcp.tool()
    def nidata_run_delivery_pipeline(
        use_case_id: str = "UC-CR-2026-001",
        platform: str = "databricks",
        job_cluster_policy_id: Optional[str] = None,
    ) -> str:
        """
        Run the 7-agent delivery pipeline for a use case.

        In 'databricks' mode: submits a one-time Databricks Job run using
        notebook databricks/notebooks/05_Run_Agentic_Solution.py and polls
        for completion.

        In 'standalone' mode: runs the Docker pipeline as a subprocess.

        Args:
            use_case_id: Use case ID to process (default: UC-CR-2026-001)
            platform: 'databricks' or 'standalone'
            job_cluster_policy_id: Optional cluster policy for the job run
        """
        if platform == "standalone" or _deployment_mode() == "standalone":
            return _run_pipeline_standalone(use_case_id)
        else:
            return _run_pipeline_databricks(use_case_id, job_cluster_policy_id)


    def _run_pipeline_standalone(use_case_id: str) -> str:
        """Run pipeline as a local subprocess (Docker/standalone mode)."""
        import subprocess
        repo_root = _repo_root()
        script = os.path.join(repo_root, "docker", "app", "multi_agent_delivery.py")
        if not os.path.exists(script):
            return json.dumps({"status": "error", "error": f"Script not found: {script}"})

        cmd = [sys.executable, script, "--use-case-id", use_case_id, "--platform", "postgresql"]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600, cwd=repo_root)
            return json.dumps({
                "status": "success" if proc.returncode == 0 else "error",
                "return_code": proc.returncode,
                "stdout": proc.stdout[-3000:] if proc.stdout else "",
                "stderr": proc.stderr[-1000:] if proc.stderr else "",
            }, indent=2)
        except subprocess.TimeoutExpired:
            return json.dumps({"status": "error", "error": "Pipeline timed out after 600 seconds"})
        except Exception as exc:
            return json.dumps({"status": "error", "error": str(exc)})


    def _run_pipeline_databricks(use_case_id: str, job_cluster_policy_id: Optional[str]) -> str:
        """Submit and poll a one-time Databricks job run."""
        try:
            client = _get_client()
        except Exception as exc:
            return json.dumps({"status": "error", "error": str(exc)})

        repo_root = _repo_root()
        # Determine notebook workspace path — assume it was imported via Repos
        notebook_path = f"/Repos/NiData/databricks/notebooks/05_Run_Agentic_Solution"

        run_config = {
            "run_name": f"nidata-delivery-{use_case_id}-{int(time.time())}",
            "tasks": [
                {
                    "task_key": "delivery_pipeline",
                    "notebook_task": {
                        "notebook_path": notebook_path,
                        "base_parameters": {
                            "use_case_id": use_case_id,
                            "catalog": _catalog(),
                            "schema": _schema(),
                        },
                    },
                    "new_cluster": {
                        "spark_version": "14.3.x-scala2.12",
                        "node_type_id": "Standard_DS3_v2",
                        "num_workers": 1,
                        **({"policy_id": job_cluster_policy_id} if job_cluster_policy_id else {}),
                    },
                }
            ],
        }

        try:
            run = client.jobs.submit(**run_config)
            run_id = run.run_id
        except Exception as exc:
            return json.dumps({"status": "error", "error": f"Failed to submit job: {exc}"})

        # Poll for completion
        deadline = time.time() + _MAX_WAIT_SECONDS * 4  # 20 min
        while True:
            if time.time() > deadline:
                return json.dumps({
                    "status": "timeout",
                    "run_id": run_id,
                    "error": "Pipeline did not complete within 20 minutes. Check Databricks Jobs UI.",
                })
            time.sleep(15)
            try:
                run_state = client.jobs.get_run(run_id=run_id)
                life_cycle = run_state.state.life_cycle_state.value if run_state.state else "UNKNOWN"
                result_state = run_state.state.result_state.value if (run_state.state and run_state.state.result_state) else None
            except Exception as exc:
                return json.dumps({"status": "error", "run_id": run_id, "error": str(exc)})

            if life_cycle in ("TERMINATED", "SKIPPED", "INTERNAL_ERROR"):
                break

        return json.dumps({
            "status": "success" if result_state == "SUCCESS" else "error",
            "run_id": run_id,
            "life_cycle_state": life_cycle,
            "result_state": result_state,
            "run_page_url": getattr(run_state, "run_page_url", None),
        }, indent=2)


    @mcp.tool()
    def nidata_get_use_case_artifacts(use_case_id: str = "UC-CR-2026-001") -> str:
        """
        List artifacts generated for a use case in the Databricks output volume.

        Queries the workspace files API for the output volume path and returns
        the file listing with sizes and types.

        Args:
            use_case_id: Use case ID to check (default: UC-CR-2026-001)
        """
        catalog = _catalog()
        volume_path = f"/Volumes/{catalog}/output/{use_case_id}"

        try:
            client = _get_client()
        except Exception as exc:
            return json.dumps({"status": "error", "error": str(exc)})

        try:
            items = list(client.files.list_directory_contents(volume_path))
            artifacts = [
                {
                    "path": item.path,
                    "name": item.name,
                    "is_directory": item.is_directory,
                    "file_size": item.file_size,
                    "last_modified": item.last_modified,
                }
                for item in items
            ]
            return json.dumps({
                "status": "success",
                "use_case_id": use_case_id,
                "volume_path": volume_path,
                "artifact_count": len(artifacts),
                "artifacts": artifacts,
            }, indent=2)
        except Exception as exc:
            # Volume may not exist yet (pipeline hasn't run)
            return json.dumps({
                "status": "not_found",
                "use_case_id": use_case_id,
                "volume_path": volume_path,
                "error": str(exc),
            })


    @mcp.tool()
    def nidata_create_workspace(
        use_case_id: str,
        base_path: Optional[str] = None,
    ) -> str:
        """
        Create workspace folder structure for a use case in Databricks Workspace.

        Creates:
          {base_path}/{use_case_id}/
          {base_path}/{use_case_id}/notebooks/
          {base_path}/{use_case_id}/artifacts/

        Args:
            use_case_id: Use case ID for the workspace folder
            base_path: Workspace path (default: /Workspace/NiData/use_cases)
        """
        base = base_path or "/Workspace/NiData/use_cases"

        try:
            client = _get_client()
        except Exception as exc:
            return json.dumps({"status": "error", "error": str(exc)})

        paths_to_create = [
            f"{base}/{use_case_id}",
            f"{base}/{use_case_id}/notebooks",
            f"{base}/{use_case_id}/artifacts",
        ]

        results = []
        errors = []
        for path in paths_to_create:
            try:
                client.workspace.mkdirs(path=path)
                results.append({"path": path, "status": "created"})
            except Exception as exc:
                err_str = str(exc)
                if "already exists" in err_str.lower():
                    results.append({"path": path, "status": "already_exists"})
                else:
                    errors.append({"path": path, "error": err_str})

        return json.dumps({
            "status": "error" if errors else "success",
            "use_case_id": use_case_id,
            "paths": results,
            "errors": errors,
        }, indent=2)


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------

def _repo_root() -> str:
    """Return the repo root directory based on this file's location."""
    # This file is at: <repo_root>/databricks/mcp_server/nidata_databricks_mcp.py
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    if not _MCP_AVAILABLE:
        print(
            "ERROR: mcp package is not installed.\n"
            "Run: pip install mcp>=1.0.0",
            file=sys.stderr,
        )
        sys.exit(1)

    if not _DATABRICKS_SDK_AVAILABLE:
        print(
            "ERROR: databricks-sdk is not installed.\n"
            "Run: pip install databricks-sdk>=0.32.0",
            file=sys.stderr,
        )
        sys.exit(1)

    # --help support
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        print("\nAvailable tools:")
        print("  nidata_health_check          - Test workspace connectivity")
        print("  nidata_list_use_cases        - List use cases from use_case_master")
        print("  nidata_query_catalog         - Execute SQL against Unity Catalog")
        print("  nidata_setup_schema          - Create catalog/schema/tables")
        print("  nidata_load_csv_data         - Load CSV test data into Delta tables")
        print("  nidata_run_delivery_pipeline - Run 7-agent delivery pipeline")
        print("  nidata_get_use_case_artifacts- List output artifacts for a use case")
        print("  nidata_create_workspace      - Create workspace folder structure")
        sys.exit(0)

    logging.basicConfig(level=logging.WARNING)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
