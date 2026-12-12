"""
Pytest fixtures for NiData Databricks E2E tests.

All fixtures are session-scoped. If DATABRICKS_HOST or DATABRICKS_TOKEN
are not set, all tests are automatically skipped with a clear message.

Required env vars:
    DATABRICKS_HOST     Workspace URL
    DATABRICKS_TOKEN    Personal Access Token
    NIDATA_CATALOG      Catalog to test against (default: nidata_dev)
    NIDATA_SCHEMA       Schema name (default: nidata)
    ANTHROPIC_API_KEY   Required for delivery pipeline tests
"""

import os
import time
import pytest

# ---------------------------------------------------------------------------
# Skip guard — checked before any fixture is constructed
# ---------------------------------------------------------------------------

def _check_credentials():
    """
    Credentials are sourced from ~/.databrickscfg via DATABRICKS_CONFIG_PROFILE.
    Falls back to DATABRICKS_HOST + DATABRICKS_TOKEN env vars for CI environments.
    """
    profile = os.environ.get("DATABRICKS_CONFIG_PROFILE", "nidata")
    host = os.environ.get("DATABRICKS_HOST", "")
    token = os.environ.get("DATABRICKS_TOKEN", "")
    # Accept either a CLI profile or explicit env vars
    if not profile and not (host and token):
        pytest.skip(
            "Databricks credentials not set. "
            "Either set DATABRICKS_CONFIG_PROFILE in .env (points to ~/.databrickscfg), "
            "or export DATABRICKS_HOST and DATABRICKS_TOKEN.",
            allow_module_level=True,
        )


# ---------------------------------------------------------------------------
# Session-scoped fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def databricks_client():
    """
    Return an authenticated WorkspaceClient.
    Skips the entire session if credentials are missing.
    """
    _check_credentials()
    try:
        from databricks.sdk import WorkspaceClient
    except ImportError:
        pytest.skip("databricks-sdk not installed. Run: pip install databricks-sdk>=0.32.0")

    profile = os.environ.get("DATABRICKS_CONFIG_PROFILE", "nidata")
    host = os.environ.get("DATABRICKS_HOST", "")
    token = os.environ.get("DATABRICKS_TOKEN", "")

    # Prefer CLI profile (credentials stay out of env); fall back to explicit vars
    if profile:
        client = WorkspaceClient(profile=profile)
    else:
        if not host.startswith("https://"):
            host = "https://" + host
        client = WorkspaceClient(host=host, token=token)
    # Quick connectivity check
    try:
        client.current_user.me()
    except Exception as exc:
        pytest.skip(f"Cannot connect to Databricks workspace: {exc}")

    return client


@pytest.fixture(scope="session")
def test_catalog():
    """Return the catalog name to test against (from NIDATA_CATALOG env, default: nidata_dev)."""
    return os.environ.get("NIDATA_CATALOG", "nidata_dev")


@pytest.fixture(scope="session")
def test_schema():
    """Return the schema name (from NIDATA_SCHEMA env, default: use_cases)."""
    return os.environ.get("NIDATA_SCHEMA", "use_cases")


@pytest.fixture(scope="session")
def test_run_id():
    """Unique ID for this test run — used to isolate resources."""
    return f"e2e_{int(time.time())}"


@pytest.fixture(scope="session")
def warehouse_id(databricks_client):
    """Return the first running SQL warehouse ID, or skip if none found."""
    warehouses = list(databricks_client.warehouses.list())
    running = [w for w in warehouses if w.state and w.state.value in ("RUNNING", "STARTING")]
    if not running:
        running = warehouses  # accept any state — might need a moment to start
    if not running:
        pytest.skip("No SQL warehouses found in workspace. Create one before running E2E tests.")
    return running[0].id


@pytest.fixture(scope="session")
def sql_executor(databricks_client, warehouse_id):
    """
    Return a callable that executes SQL and returns dict(status, columns, rows, error).
    Wraps the statement execution API with polling.
    """
    import time
    try:
        from databricks.sdk.service.sql import StatementState, ExecuteStatementRequestOnWaitTimeout
    except ImportError:
        pytest.skip("databricks-sdk not installed.")

    def execute(sql: str, max_rows: int = 500):
        stmt = databricks_client.statement_execution.execute_statement(
            warehouse_id=warehouse_id,
            statement=sql,
            wait_timeout="30s",
            on_wait_timeout=ExecuteStatementRequestOnWaitTimeout.CONTINUE,
        )
        deadline = time.time() + 300
        while True:
            state = stmt.status.state if stmt.status else None
            if state in (StatementState.SUCCEEDED, StatementState.FAILED,
                         StatementState.CANCELED, StatementState.CLOSED):
                break
            if time.time() > deadline:
                return {"status": "timeout", "columns": [], "rows": [], "error": "timed out"}
            time.sleep(2)
            stmt = databricks_client.statement_execution.get_statement(stmt.statement_id)

        if stmt.status.state != StatementState.SUCCEEDED:
            err = getattr(stmt.status, "error", "")
            if hasattr(err, "message"):
                err = err.message
            return {"status": "error", "columns": [], "rows": [], "error": str(err)}

        columns = []
        rows = []
        if stmt.manifest and stmt.manifest.schema and stmt.manifest.schema.columns:
            columns = [c.name for c in stmt.manifest.schema.columns]
        if stmt.result and stmt.result.data_array:
            rows = stmt.result.data_array[:max_rows]

        return {"status": "success", "columns": columns, "rows": rows, "error": None}

    return execute


@pytest.fixture(scope="session", autouse=True)
def setup_and_teardown(databricks_client, test_catalog, test_schema, sql_executor):
    """
    Session-level setup and optional teardown.

    Setup: verifies catalog and schema exist (creates if needed via nidata_setup_schema).
    Teardown: does NOT drop tables by default to avoid destroying data. Set
    NIDATA_E2E_CLEANUP=1 to enable teardown.
    """
    # Verify catalog is accessible
    result = sql_executor(f"SHOW SCHEMAS IN {test_catalog}")
    if result["status"] == "error":
        # Try to create catalog (requires metastore admin or account admin)
        create_result = sql_executor(f"CREATE CATALOG IF NOT EXISTS {test_catalog}")
        if create_result["status"] == "error":
            pytest.skip(
                f"Catalog '{test_catalog}' is not accessible and cannot be created: "
                f"{create_result['error']}"
            )

    yield

    # Optional teardown
    if os.environ.get("NIDATA_E2E_CLEANUP", "0") == "1":
        sql_executor(f"DROP SCHEMA IF EXISTS {test_catalog}.{test_schema} CASCADE")
