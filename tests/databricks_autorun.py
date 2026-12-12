"""
NiData Databricks Auto-Run Orchestrator
========================================

Single entry point that auto-provisions what's missing, then validates.
No manual terminal typing required.

Phases:
  1  Load .env, validate credentials, connect to workspace + warehouse
  2  Schema check → execute DDL if < 18 tables found         (--skip-provision)
  3  Data check   → INSERT CSVs if tables are empty          (--skip-data)
  4  Run pytest validation suite, print summary

Usage:
    python tests/databricks_autorun.py                   # auto-provisions + validates
    python tests/databricks_autorun.py --with-pipeline   # full suite (LLM)
    python tests/databricks_autorun.py --skip-provision  # skip DDL phase
    python tests/databricks_autorun.py --skip-data       # skip CSV load phase
    python tests/databricks_autorun.py --verbose         # verbose pytest output
    python tests/databricks_autorun.py --no-env          # skip .env auto-load

Environment variables (loaded from docker/config/.env if not already set):
    DATABRICKS_HOST       Workspace URL
    DATABRICKS_TOKEN      Personal Access Token (dapi...)
    NIDATA_CATALOG        Catalog name (default: nidata_dev)
    NIDATA_SCHEMA         Schema name (default: use_cases)
    ANTHROPIC_API_KEY     Required for --with-pipeline
"""

import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).parent.parent
SQL_DIR = REPO_ROOT / "databricks" / "sql"
TEST_DATA_DIR = REPO_ROOT / "databricks" / "volumes" / "app_data" / "test_data"
MANIFEST_PATH = TEST_DATA_DIR / "MANIFEST.json"
E2E_TEST_DIR = REPO_ROOT / "tests" / "e2e_databricks"

DIVIDER = "─" * 58

# ---------------------------------------------------------------------------
# .env loader
# ---------------------------------------------------------------------------

def _load_env():
    env_path = REPO_ROOT / "docker" / "config" / ".env"
    if not env_path.exists():
        return
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


# ---------------------------------------------------------------------------
# Inline SQL executor — no import from nidata_databricks_mcp.py
# ---------------------------------------------------------------------------

def _build_executor(client, warehouse_id):
    """Return a callable execute(sql) → dict(status, columns, rows, error)."""
    try:
        from databricks.sdk.service.sql import (
            StatementState,
            ExecuteStatementRequestOnWaitTimeout,
        )
    except ImportError as exc:
        print(f"[ERROR] databricks-sdk not installed: {exc}", file=sys.stderr)
        sys.exit(1)

    def execute(sql: str, max_rows: int = 1000) -> dict:
        stmt = client.statement_execution.execute_statement(
            warehouse_id=warehouse_id,
            statement=sql,
            wait_timeout="30s",
            on_wait_timeout=ExecuteStatementRequestOnWaitTimeout.CONTINUE,
        )
        deadline = time.time() + 300
        while True:
            state = stmt.status.state if stmt.status else None
            terminal = (
                StatementState.SUCCEEDED,
                StatementState.FAILED,
                StatementState.CANCELED,
                StatementState.CLOSED,
            )
            if state in terminal:
                break
            if time.time() > deadline:
                return {"status": "timeout", "columns": [], "rows": [], "error": "timed out after 300s"}
            time.sleep(2)
            stmt = client.statement_execution.get_statement(stmt.statement_id)

        if stmt.status.state != StatementState.SUCCEEDED:
            err = getattr(stmt.status, "error", "")
            if hasattr(err, "message"):
                err = err.message
            return {"status": "error", "columns": [], "rows": [], "error": str(err)}

        columns, rows = [], []
        if stmt.manifest and stmt.manifest.schema and stmt.manifest.schema.columns:
            columns = [c.name for c in stmt.manifest.schema.columns]
        if stmt.result and stmt.result.data_array:
            rows = stmt.result.data_array[:max_rows]

        return {"status": "success", "columns": columns, "rows": rows, "error": None}

    return execute


# ---------------------------------------------------------------------------
# SQL value escaping
# ---------------------------------------------------------------------------

def escape_sql_value(value: str) -> str:
    """
    Convert a CSV string value to a SQL literal:
      - empty string / None → NULL
      - 'true'/'false' (case-insensitive) → TRUE / FALSE
      - looks like integer or float → unquoted number
      - everything else → single-quoted string with '' escaping
    """
    if value is None or value == "":
        return "NULL"
    lower = value.lower()
    if lower == "true":
        return "TRUE"
    if lower == "false":
        return "FALSE"
    # Integer check
    try:
        int(value)
        return value
    except ValueError:
        pass
    # Float check
    try:
        float(value)
        return value
    except ValueError:
        pass
    # String — escape single quotes
    return "'" + value.replace("'", "''") + "'"


# ---------------------------------------------------------------------------
# Phase 1: Connect
# ---------------------------------------------------------------------------

def phase1_connect(profile: str):
    """Authenticate via ~/.databrickscfg profile. Returns (client, warehouse_id)."""
    print(f"\n{DIVIDER}")
    print("  Phase 1: Connectivity + Warehouse")
    print(DIVIDER)

    try:
        from databricks.sdk import WorkspaceClient
    except ImportError:
        print("[ERROR] databricks-sdk not installed. Run: pip install databricks-sdk>=0.32.0", file=sys.stderr)
        sys.exit(1)

    try:
        client = WorkspaceClient(profile=profile)
        me = client.current_user.me()
        print(f"  [OK]   Authenticated as: {me.user_name}")
        print(f"         Profile: {profile} (~/.databrickscfg)")
    except Exception as exc:
        print(f"  [FAIL] Cannot connect using profile '{profile}': {exc}", file=sys.stderr)
        print("         Check that ~/.databrickscfg has a valid [nidata] section.", file=sys.stderr)
        sys.exit(1)

    warehouses = list(client.warehouses.list())
    if not warehouses:
        print("  [FAIL] No SQL warehouses found. Create one in your workspace.", file=sys.stderr)
        sys.exit(1)

    # Prefer running/starting; fall back to any
    running = [w for w in warehouses if w.state and w.state.value in ("RUNNING", "STARTING")]
    chosen = (running or warehouses)[0]
    print(f"         Using warehouse: {chosen.name} ({chosen.id})")

    return client, chosen.id


# ---------------------------------------------------------------------------
# Phase 2: Schema provisioning
# ---------------------------------------------------------------------------

def _split_statements(sql_text: str) -> list[str]:
    """Split SQL text on semicolons, ignoring blanks and comment-only blocks."""
    stmts = []
    for raw in sql_text.split(";"):
        cleaned = raw.strip()
        if not cleaned:
            continue
        # Skip if only comments
        non_comment_lines = [
            ln for ln in cleaned.splitlines()
            if ln.strip() and not ln.strip().startswith("--")
        ]
        if non_comment_lines:
            stmts.append(cleaned)
    return stmts


def phase2_schema(execute, catalog: str, schema: str, skip: bool):
    print(f"\n{DIVIDER}")
    print("  Phase 2: Schema Provisioning")
    print(DIVIDER)

    if skip:
        print("         --skip-provision passed — skipping DDL")
        return True

    # Count existing tables
    count_result = execute(
        f"SELECT COUNT(*) AS cnt FROM {catalog}.information_schema.tables "
        f"WHERE table_schema = '{schema}'"
    )
    if count_result["status"] == "success" and count_result["rows"]:
        table_count = int(count_result["rows"][0][0] or 0)
    else:
        table_count = 0

    if table_count >= 18:
        print(f"         {table_count} tables found — skipping DDL")
        return True

    print(f"         {table_count} tables found — executing DDL ...")

    # Create catalog + schemas
    bootstrap_statements = [
        f"CREATE CATALOG IF NOT EXISTS {catalog}",
        f"CREATE SCHEMA IF NOT EXISTS {catalog}.{schema}",
        f"CREATE SCHEMA IF NOT EXISTS {catalog}.orchestration",
        f"CREATE SCHEMA IF NOT EXISTS {catalog}.reports",
    ]
    for stmt in bootstrap_statements:
        result = execute(stmt)
        if result["status"] == "error":
            print(f"  [WARN] {stmt[:60]}... → {result['error']}")

    # Execute schema_databricks.sql and 03_intake_gate_tables.sql
    sql_files = [
        SQL_DIR / "schema_databricks.sql",
        SQL_DIR / "03_intake_gate_tables.sql",
    ]
    errors = []
    for sql_file in sql_files:
        if not sql_file.exists():
            print(f"  [WARN] Not found: {sql_file}")
            continue
        raw = sql_file.read_text(encoding="utf-8")
        # Substitute placeholders
        sql = (
            raw
            .replace("{catalog}", catalog)
            .replace("{use_cases_schema}", schema)
            .replace("{orchestration_schema}", "orchestration")
            .replace("{reports_schema}", "reports")
        )
        statements = _split_statements(sql)
        print(f"         Executing {len(statements)} statements from {sql_file.name} ...")
        for stmt in statements:
            result = execute(stmt)
            if result["status"] == "error":
                errors.append(f"{sql_file.name}: {result['error'][:120]}")

    if errors:
        print(f"  [WARN] {len(errors)} statement(s) failed during DDL:")
        for e in errors[:5]:
            print(f"         {e}")
        if len(errors) > 5:
            print(f"         ... and {len(errors) - 5} more")

    # Final count
    count2 = execute(
        f"SELECT COUNT(*) AS cnt FROM {catalog}.information_schema.tables "
        f"WHERE table_schema = '{schema}'"
    )
    if count2["status"] == "success" and count2["rows"]:
        final_count = int(count2["rows"][0][0] or 0)
        print(f"  [OK]   Schema now has {final_count} tables")
    return True


# ---------------------------------------------------------------------------
# Phase 3: CSV data loading
# ---------------------------------------------------------------------------

def phase3_data(execute, catalog: str, schema: str, skip: bool):
    print(f"\n{DIVIDER}")
    print("  Phase 3: CSV Data Loading")
    print(DIVIDER)

    if skip:
        print("         --skip-data passed — skipping CSV load")
        return True

    if not MANIFEST_PATH.exists():
        print(f"  [WARN] MANIFEST.json not found at {MANIFEST_PATH}")
        return False

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    load_order = manifest.get("load_order", [])
    errors = []

    for phase_block in load_order:
        for file_entry in phase_block.get("files", []):
            csv_file = file_entry["file"]
            table = file_entry["table"]
            expected_rows = file_entry.get("records", 0)
            fq_table = f"{catalog}.{schema}.{table}"
            csv_path = TEST_DATA_DIR / csv_file

            # Check existing row count
            count_result = execute(f"SELECT COUNT(*) AS cnt FROM {fq_table}")
            if count_result["status"] == "success" and count_result["rows"]:
                existing = int(count_result["rows"][0][0] or 0)
                if existing >= expected_rows:
                    print(f"         {table}: {existing} rows already present — skipping")
                    continue
            elif count_result["status"] == "error":
                print(f"  [WARN] Cannot count {fq_table}: {count_result['error'][:80]}")
                errors.append(table)
                continue

            # Load CSV
            if not csv_path.exists():
                print(f"  [WARN] CSV not found: {csv_path}")
                errors.append(table)
                continue

            with open(csv_path, newline="", encoding="utf-8") as fh:
                reader = csv.DictReader(fh)
                all_rows = list(reader)

            if not all_rows:
                print(f"         {table}: empty CSV — skipping")
                continue

            columns = list(all_rows[0].keys())
            col_list = ", ".join(columns)
            batch_size = 50
            inserted = 0

            for batch_start in range(0, len(all_rows), batch_size):
                batch = all_rows[batch_start : batch_start + batch_size]
                value_clauses = []
                for row in batch:
                    vals = ", ".join(escape_sql_value(row[c]) for c in columns)
                    value_clauses.append(f"({vals})")
                insert_sql = (
                    f"INSERT INTO {fq_table} ({col_list}) VALUES "
                    + ", ".join(value_clauses)
                )
                result = execute(insert_sql)
                if result["status"] == "error":
                    print(f"  [WARN] Insert failed for {table}: {result['error'][:100]}")
                    errors.append(table)
                    break
                inserted += len(batch)

            if table not in errors:
                print(f"  [OK]   {table}: inserted {inserted} rows")

    if errors:
        print(f"\n  [WARN] {len(errors)} table(s) had load errors: {', '.join(errors)}")
    return len(errors) == 0


# ---------------------------------------------------------------------------
# Phase 4: pytest
# ---------------------------------------------------------------------------

def phase4_tests(verbose: bool, with_pipeline: bool) -> int:
    print(f"\n{DIVIDER}")
    print("  Phase 4: Running E2E Tests")
    print(DIVIDER)

    try:
        import pytest
    except ImportError:
        print("[ERROR] pytest not installed. Run: pip install pytest", file=sys.stderr)
        return 1

    pytest_args = [
        str(E2E_TEST_DIR),
        "-m", "databricks",
        "--tb", "short",
        "-r", "fEs",
    ]
    if verbose:
        pytest_args.append("-v")
    else:
        pytest_args.append("-q")

    if not with_pipeline:
        pytest_args.extend(["-k", "not TestDeliveryPipeline and not TestArtifactValidation"])
    else:
        print("         Including TestDeliveryPipeline + TestArtifactValidation (slow)")

    return pytest.main(pytest_args)


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

def print_summary(results: dict):
    print(f"\n{DIVIDER}")
    print("  Summary")
    print(DIVIDER)
    for label, ok in results.items():
        status = "[OK]  " if ok else "[FAIL]"
        print(f"  {status} {label}")
    print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--with-pipeline",
        action="store_true",
        default=False,
        help="Include TestDeliveryPipeline + TestArtifactValidation (slow, requires LLM)",
    )
    parser.add_argument(
        "--skip-provision",
        action="store_true",
        default=False,
        help="Skip schema DDL phase",
    )
    parser.add_argument(
        "--skip-data",
        action="store_true",
        default=False,
        help="Skip CSV data load phase",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        default=False,
        help="Verbose pytest output",
    )
    parser.add_argument(
        "--no-env",
        action="store_true",
        default=False,
        help="Skip auto-loading docker/config/.env",
    )
    args = parser.parse_args()

    # Load env
    if not args.no_env:
        _load_env()

    profile = os.environ.get("DATABRICKS_CONFIG_PROFILE", "nidata").strip()
    catalog = os.environ.get("NIDATA_CATALOG", "nidata_dev").strip()
    schema = os.environ.get("NIDATA_SCHEMA", "use_cases").strip()

    print(f"\n  Profile   : {profile} (~/.databrickscfg)")
    print(f"  Catalog   : {catalog}   Schema: {schema}")

    # Phase 1: connect
    client, warehouse_id = phase1_connect(profile)
    execute = _build_executor(client, warehouse_id)

    # Phase 2: schema
    schema_ok = phase2_schema(execute, catalog, schema, args.skip_provision)

    # Phase 3: data
    data_ok = phase3_data(execute, catalog, schema, args.skip_data)

    # Phase 4: tests
    exit_code = phase4_tests(args.verbose, args.with_pipeline)
    tests_ok = exit_code == 0

    # Summary
    results = {}
    if not args.skip_provision:
        results["Schema provisioning"] = schema_ok
    if not args.skip_data:
        results["CSV data loading"] = data_ok
    results["E2E tests"] = tests_ok

    print_summary(results)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
