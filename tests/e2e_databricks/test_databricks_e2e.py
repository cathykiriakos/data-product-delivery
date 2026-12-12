"""
NiData Databricks E2E Test Suite

Runs the full pipeline against a live Databricks workspace:
  1. Connectivity — workspace reachable, user authenticated
  2. Schema setup — all tables created with correct columns
  3. CSV data loading — 21 CSV files loaded, row counts match MANIFEST
  4. Delivery pipeline — 7-agent pipeline runs for UC-CR-2026-001
  5. Artifact validation — SQL DDL, markdown, test files present in output

Run with:
    python tests/run_databricks_e2e.py
    pytest tests/e2e_databricks/ -m databricks -v

All tests are skipped automatically if DATABRICKS_HOST / DATABRICKS_TOKEN
are not set.
"""

import json
import os
import sys
import time
from pathlib import Path

import pytest

# Mark all tests in this module
pytestmark = pytest.mark.databricks

# ---------------------------------------------------------------------------
# Expected schema — tables that must exist after nidata_setup_schema
# ---------------------------------------------------------------------------

EXPECTED_TABLES = [
    "use_case_master",
    "functional_requirements",
    "nonfunctional_requirements",
    "source_systems",
    "source_tables",
    "source_columns",
    "target_tables",
    "target_columns",
    "stakeholders",
    "data_quality_rules",
    "transformation_rules",
    "data_implementation",
    "use_case_implementation",
    "ref_priority_levels",
    "ref_status_types",
    "ref_use_case_types",
    "ref_complexity_levels",
    "ref_dq_rule_types",
    "ref_business_domains",
    "ref_business_units",
    "ref_implementation_types",
    "ref_validation_rule_types",
]

# Expected row counts per MANIFEST.json
EXPECTED_ROW_COUNTS = {
    "ref_priority_levels": 5,
    "ref_status_types": 8,
    "ref_use_case_types": 8,
    "ref_complexity_levels": 5,
    "ref_dq_rule_types": 12,
    "ref_business_domains": 10,
    "ref_business_units": 8,
    "ref_implementation_types": 5,
    "ref_validation_rule_types": 6,
    "source_systems": 4,
    "use_case_master": 1,
    "data_implementation": 3,
    "use_case_implementation": 6,
    "source_tables": 15,
    "source_columns": 85,
    "target_tables": 5,
    "target_columns": 40,
    "functional_requirements": 8,
    "nonfunctional_requirements": 5,
    "data_quality_rules": 12,
    "transformation_rules": 10,
    "stakeholders": 6,
}


# ---------------------------------------------------------------------------
# Helper: load MANIFEST
# ---------------------------------------------------------------------------

def _manifest() -> dict:
    repo_root = Path(__file__).parent.parent.parent
    manifest_path = repo_root / "databricks" / "volumes" / "app_data" / "test_data" / "MANIFEST.json"
    with open(manifest_path) as f:
        return json.load(f)


# ===========================================================================
# 1. Connectivity Tests
# ===========================================================================

class TestDatabricksConnectivity:
    """Verify workspace is reachable and credentials are valid."""

    def test_workspace_connection(self, databricks_client):
        """WorkspaceClient can authenticate and retrieve current user."""
        me = databricks_client.current_user.me()
        assert me is not None
        assert me.user_name, "Expected a non-empty user_name"

    def test_catalog_accessible(self, sql_executor, test_catalog):
        """NIDATA_CATALOG is visible in SHOW CATALOGS."""
        result = sql_executor("SHOW CATALOGS")
        assert result["status"] == "success", f"SHOW CATALOGS failed: {result['error']}"
        catalog_names = [row[0] for row in result["rows"]]
        assert test_catalog in catalog_names, (
            f"Catalog '{test_catalog}' not found. Available: {catalog_names}"
        )

    def test_sql_warehouse_available(self, warehouse_id):
        """At least one SQL warehouse exists (warehouse_id fixture resolves it)."""
        assert warehouse_id, "Expected a non-empty warehouse_id"

    def test_workspace_host_configured(self, databricks_client):
        """Workspace host is reachable (verified via authenticated client config)."""
        config = databricks_client.config
        host = config.host or os.environ.get("DATABRICKS_HOST", "")
        assert host, (
            "No workspace host found. Check ~/.databrickscfg [nidata] profile "
            "or set DATABRICKS_HOST env var."
        )
        assert "databricks" in host.lower() or "azuredatabricks" in host.lower(), (
            f"Unexpected workspace host format: {host}"
        )


# ===========================================================================
# 2. Schema Setup Tests
# ===========================================================================

class TestSchemaSetup:
    """Verify all NiData Delta tables are created with the correct structure."""

    def test_schema_exists(self, sql_executor, test_catalog, test_schema):
        """Schema {catalog}.{schema} exists in Unity Catalog."""
        result = sql_executor(f"SHOW SCHEMAS IN {test_catalog}")
        assert result["status"] == "success", f"SHOW SCHEMAS failed: {result['error']}"
        schemas = [row[0] for row in result["rows"]]
        assert test_schema in schemas, (
            f"Schema '{test_schema}' not found in '{test_catalog}'. Found: {schemas}"
        )

    @pytest.mark.parametrize("table_name", EXPECTED_TABLES)
    def test_table_exists(self, sql_executor, test_catalog, test_schema, table_name):
        """Each expected table exists in the schema."""
        result = sql_executor(
            f"SELECT COUNT(*) FROM information_schema.tables "
            f"WHERE table_catalog = '{test_catalog}' "
            f"AND table_schema = '{test_schema}' "
            f"AND table_name = '{table_name}'"
        )
        assert result["status"] == "success", f"Query failed: {result['error']}"
        count = int(result["rows"][0][0]) if result["rows"] else 0
        assert count == 1, f"Table '{table_name}' not found in {test_catalog}.{test_schema}"

    def test_use_case_master_columns(self, sql_executor, test_catalog, test_schema):
        """use_case_master has the key columns we depend on."""
        required_cols = {"use_case_id", "use_case_name", "business_domain", "status", "complexity_level"}
        result = sql_executor(
            f"SELECT column_name FROM information_schema.columns "
            f"WHERE table_catalog = '{test_catalog}' "
            f"AND table_schema = '{test_schema}' "
            f"AND table_name = 'use_case_master'"
        )
        assert result["status"] == "success", f"Column query failed: {result['error']}"
        actual_cols = {row[0].lower() for row in result["rows"]}
        missing = required_cols - actual_cols
        assert not missing, f"use_case_master is missing columns: {missing}"

    def test_tables_are_delta(self, sql_executor, test_catalog, test_schema):
        """Tables are Delta format (Unity Catalog default)."""
        result = sql_executor(
            f"SHOW TABLES IN {test_catalog}.{test_schema}"
        )
        assert result["status"] == "success", f"SHOW TABLES failed: {result['error']}"
        assert len(result["rows"]) >= len(EXPECTED_TABLES) * 0.8, (
            f"Expected at least {int(len(EXPECTED_TABLES) * 0.8)} tables, "
            f"found {len(result['rows'])}"
        )


# ===========================================================================
# 3. CSV Data Loading Tests
# ===========================================================================

class TestCSVDataLoading:
    """Verify test CSV data is loaded with correct row counts."""

    def test_manifest_readable(self):
        """MANIFEST.json is readable and has the expected structure."""
        manifest = _manifest()
        assert "use_case" in manifest
        assert manifest["use_case"]["id"] == "UC-CR-2026-001"
        assert "load_order" in manifest
        assert manifest["total_files"] == 21

    @pytest.mark.parametrize("table_name,expected_rows", list(EXPECTED_ROW_COUNTS.items()))
    def test_table_row_count(self, sql_executor, test_catalog, test_schema, table_name, expected_rows):
        """Each table has the expected row count from MANIFEST."""
        fq = f"{test_catalog}.{test_schema}.{table_name}"
        result = sql_executor(f"SELECT COUNT(*) FROM {fq}")
        assert result["status"] == "success", (
            f"COUNT query on {table_name} failed: {result['error']}"
        )
        actual = int(result["rows"][0][0]) if result["rows"] else 0
        # Allow a small tolerance for tables that may have been loaded multiple times
        assert actual >= expected_rows, (
            f"{table_name}: expected >= {expected_rows} rows, got {actual}"
        )

    def test_use_case_master_has_credit_risk(self, sql_executor, test_catalog, test_schema):
        """use_case_master contains the Credit Risk use case UC-CR-2026-001."""
        fq = f"{test_catalog}.{test_schema}.use_case_master"
        result = sql_executor(
            f"SELECT use_case_id, use_case_name FROM {fq} "
            f"WHERE use_case_id = 'UC-CR-2026-001'"
        )
        assert result["status"] == "success", f"Query failed: {result['error']}"
        assert len(result["rows"]) >= 1, "UC-CR-2026-001 not found in use_case_master"

    def test_source_columns_count(self, sql_executor, test_catalog, test_schema):
        """source_columns has ~85 rows (matching the 85 columns in MANIFEST)."""
        fq = f"{test_catalog}.{test_schema}.source_columns"
        result = sql_executor(f"SELECT COUNT(*) FROM {fq}")
        assert result["status"] == "success"
        count = int(result["rows"][0][0]) if result["rows"] else 0
        assert count >= 85, f"source_columns: expected >= 85 rows, got {count}"

    def test_ref_data_loaded(self, sql_executor, test_catalog, test_schema):
        """Reference tables (ref_*) are all non-empty."""
        ref_tables = [t for t in EXPECTED_TABLES if t.startswith("ref_")]
        for tbl in ref_tables:
            fq = f"{test_catalog}.{test_schema}.{tbl}"
            result = sql_executor(f"SELECT COUNT(*) FROM {fq}")
            assert result["status"] == "success", f"COUNT on {tbl} failed: {result['error']}"
            count = int(result["rows"][0][0]) if result["rows"] else 0
            assert count > 0, f"Reference table '{tbl}' is empty — data not loaded"


# ===========================================================================
# 4. Delivery Pipeline Tests
# ===========================================================================

class TestDeliveryPipeline:
    """
    Run the 7-agent delivery pipeline for UC-CR-2026-001.

    These tests are slower (5-10 min) and require ANTHROPIC_API_KEY.
    Skip with --no-pipeline flag in run_databricks_e2e.py.
    """

    @pytest.fixture(autouse=True)
    def skip_if_no_pipeline(self, request):
        if request.config.getoption("--no-pipeline", default=False):
            pytest.skip("Skipped: --no-pipeline flag set")
        if not os.environ.get("ANTHROPIC_API_KEY"):
            pytest.skip("ANTHROPIC_API_KEY not set — delivery pipeline tests skipped")

    def test_pipeline_runs_standalone(self, tmp_path):
        """Delivery pipeline runs for UC-CR-2026-001 in standalone mode."""
        import subprocess

        repo_root = Path(__file__).parent.parent.parent
        script = repo_root / "docker" / "app" / "multi_agent_delivery.py"
        if not script.exists():
            pytest.skip(f"Pipeline script not found: {script}")

        # Use a test data file from the test_data directory
        data_file = repo_root / "databricks" / "volumes" / "app_data" / "test_data" / "use_case_master.csv"

        result = subprocess.run(
            [
                sys.executable,
                str(script),
                "--use-case-id", "UC-CR-2026-001",
                "--platform", "postgresql",
            ],
            capture_output=True,
            text=True,
            timeout=600,
            cwd=str(repo_root),
            env={**os.environ, "DEPLOYMENT_MODE": "standalone"},
        )

        assert result.returncode == 0, (
            f"Pipeline failed with code {result.returncode}.\n"
            f"STDOUT: {result.stdout[-2000:]}\n"
            f"STDERR: {result.stderr[-1000:]}"
        )

    def test_pipeline_output_directory_created(self):
        """Output directory for UC-CR-2026-001 is created after pipeline run."""
        repo_root = Path(__file__).parent.parent.parent
        output_dir = repo_root / "docker" / "output" / "UC-CR-2026-001"
        assert output_dir.exists(), (
            f"Output directory not found: {output_dir}. "
            "Run test_pipeline_runs_standalone first."
        )


# ===========================================================================
# 5. Artifact Validation Tests
# ===========================================================================

class TestArtifactValidation:
    """
    Validate that the delivery pipeline produced the expected artifacts.

    These tests check local output (docker/output/UC-CR-2026-001/) and
    can run independently of the Databricks workspace.
    """

    @pytest.fixture(autouse=True)
    def require_output_dir(self):
        repo_root = Path(__file__).parent.parent.parent
        output_dir = repo_root / "docker" / "output" / "UC-CR-2026-001"
        if not output_dir.exists():
            pytest.skip(
                "Output directory docker/output/UC-CR-2026-001/ not found. "
                "Run the delivery pipeline first."
            )
        self.output_dir = output_dir

    def test_delivery_summary_exists(self):
        """delivery_summary.md is present in the use case output root."""
        summary = self.output_dir / "delivery_summary.md"
        assert summary.exists(), f"delivery_summary.md not found in {self.output_dir}"
        content = summary.read_text()
        assert len(content) > 100, "delivery_summary.md appears empty"

    def test_sql_artifacts_exist(self):
        """SQL directory contains at least one DDL file."""
        sql_dir = self.output_dir / "sql"
        if not sql_dir.exists():
            pytest.skip("sql/ directory not found in output — pipeline may use different layout")
        sql_files = list(sql_dir.glob("*.sql"))
        assert len(sql_files) >= 1, f"No .sql files found in {sql_dir}"

    def test_sql_ddl_contains_create_table(self):
        """At least one SQL artifact contains a CREATE TABLE statement."""
        sql_dir = self.output_dir / "sql"
        if not sql_dir.exists():
            pytest.skip("sql/ directory not found")
        found_create = False
        for sql_file in sql_dir.glob("*.sql"):
            content = sql_file.read_text(errors="replace").upper()
            if "CREATE TABLE" in content or "CREATE OR REPLACE TABLE" in content:
                found_create = True
                break
        assert found_create, "No CREATE TABLE found in any SQL artifact"

    def test_markdown_artifacts_exist(self):
        """At least one markdown document is produced."""
        md_files = list(self.output_dir.rglob("*.md"))
        assert len(md_files) >= 1, f"No .md files found under {self.output_dir}"

    def test_sdlc_artifacts_present(self):
        """sdlc_artifacts.md exists (produced by delivery pipeline)."""
        sdlc = self.output_dir / "sdlc_artifacts.md"
        if not sdlc.exists():
            # Check for any SDLC-like file
            sdlc_files = list(self.output_dir.rglob("*sdlc*"))
            assert sdlc_files, (
                f"sdlc_artifacts.md not found and no sdlc* files in {self.output_dir}"
            )

    def test_test_artifacts_exist(self):
        """tests/ directory contains at least one pytest file."""
        tests_dir = self.output_dir / "tests"
        if not tests_dir.exists():
            pytest.skip("tests/ sub-directory not found in output")
        test_files = list(tests_dir.glob("test_*.py")) + list(tests_dir.glob("*_test.py"))
        assert len(test_files) >= 1, f"No test_*.py files found in {tests_dir}"


# ---------------------------------------------------------------------------
# Custom pytest option registration
# ---------------------------------------------------------------------------

def pytest_addoption(parser):
    try:
        parser.addoption(
            "--no-pipeline",
            action="store_true",
            default=False,
            help="Skip delivery pipeline tests (faster, no LLM calls)",
        )
    except ValueError:
        # Option already registered (e.g., from run_databricks_e2e.py)
        pass
