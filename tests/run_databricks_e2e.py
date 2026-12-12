"""
NiData Databricks E2E Test Runner

Loads .env automatically, sets Databricks credentials from environment,
and invokes pytest programmatically against the e2e_databricks suite.

Usage:
    python tests/run_databricks_e2e.py                     # full suite
    python tests/run_databricks_e2e.py --test connectivity  # single category
    python tests/run_databricks_e2e.py --no-pipeline        # skip LLM-heavy tests
    python tests/run_databricks_e2e.py --verbose            # -v output
    python tests/run_databricks_e2e.py --help               # show this help

Test categories (--test <category>):
    connectivity    TestDatabricksConnectivity
    schema          TestSchemaSetup
    data            TestCSVDataLoading
    pipeline        TestDeliveryPipeline
    artifacts       TestArtifactValidation

Environment variables (loaded from docker/config/.env if not already set):
    DATABRICKS_HOST         Workspace URL
    DATABRICKS_TOKEN        Personal Access Token (dapi...)
    NIDATA_CATALOG          Catalog name (default: nidata_dev)
    NIDATA_SCHEMA           Schema name (default: nidata)
    ANTHROPIC_API_KEY       Required for delivery pipeline tests
    NIDATA_E2E_CLEANUP      Set to 1 to drop schema after tests (default: 0)
"""

import argparse
import os
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Resolve repo root and add to path
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT))

# ---------------------------------------------------------------------------
# Auto-load .env
# ---------------------------------------------------------------------------

def _load_env():
    """Load docker/config/.env if it exists and vars are not already set."""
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
# Category → pytest class mapping
# ---------------------------------------------------------------------------

CATEGORY_MAP = {
    "connectivity": "TestDatabricksConnectivity",
    "schema": "TestSchemaSetup",
    "data": "TestCSVDataLoading",
    "pipeline": "TestDeliveryPipeline",
    "artifacts": "TestArtifactValidation",
}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--test",
        choices=list(CATEGORY_MAP.keys()),
        default=None,
        help="Run only one test category (default: all)",
    )
    parser.add_argument(
        "--no-pipeline",
        action="store_true",
        default=False,
        help="Skip delivery pipeline tests (faster, no LLM calls)",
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
        help="Do not auto-load docker/config/.env",
    )
    args = parser.parse_args()

    # Load .env
    if not args.no_env:
        _load_env()

    # Validate credentials
    host = os.environ.get("DATABRICKS_HOST", "")
    token = os.environ.get("DATABRICKS_TOKEN", "")
    if not host or not token:
        print(
            "\n[ERROR] DATABRICKS_HOST and DATABRICKS_TOKEN must be set.\n"
            "  Export them in your shell, or add them to docker/config/.env\n"
            "  Example:\n"
            "    export DATABRICKS_HOST=https://your-workspace.azuredatabricks.net\n"
            "    export DATABRICKS_TOKEN=dapi...\n",
            file=sys.stderr,
        )
        sys.exit(1)

    print(f"[INFO] Workspace: {host}")
    print(f"[INFO] Catalog:   {os.environ.get('NIDATA_CATALOG', 'nidata_dev')}")
    print(f"[INFO] Schema:    {os.environ.get('NIDATA_SCHEMA', 'nidata')}")
    print()

    # Build pytest args
    test_dir = str(REPO_ROOT / "tests" / "e2e_databricks")
    pytest_args = [test_dir, "-m", "databricks"]

    if args.verbose:
        pytest_args.append("-v")
    else:
        pytest_args.append("-q")

    if args.test:
        class_name = CATEGORY_MAP[args.test]
        pytest_args.extend(["-k", class_name])
        print(f"[INFO] Running test category: {args.test} ({class_name})")

    if args.no_pipeline:
        pytest_args.append("--no-pipeline")
        print("[INFO] Skipping delivery pipeline tests (--no-pipeline)")

    # Always show short summary
    pytest_args.extend(["--tb", "short", "-r", "fEs"])

    print(f"[INFO] pytest {' '.join(pytest_args)}\n")

    try:
        import pytest
    except ImportError:
        print("[ERROR] pytest not installed. Run: pip install pytest", file=sys.stderr)
        sys.exit(1)

    exit_code = pytest.main(pytest_args)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
