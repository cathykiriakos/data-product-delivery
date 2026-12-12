"""
NiData Demo Runner (CLI)
========================

Runs the 7-agent delivery pipeline from the command line.
Useful for recording a clean terminal demo without Streamlit.

Usage:
    python demo_runner.py --use-case-id UC-CR-2026-001
    python demo_runner.py --use-case-id UC-CR-2026-001 --source csv
    python demo_runner.py --use-case-id UC-CR-2026-001 --source db --db-url postgresql://...

Sources:
    csv  — reads from ../../databricks/volumes/app_data/test_data/ (default)
    db   — reads from PostgreSQL (requires DATABASE_URL env var or --db-url)
"""

import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any


# ---------------------------------------------------------------------------
# Logging setup — pretty terminal output
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.WARNING,
    format="%(message)s",
)
logger = logging.getLogger("demo_runner")
logger.setLevel(logging.INFO)

# Add app directory to path
APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)


# ---------------------------------------------------------------------------
# Data loaders
# ---------------------------------------------------------------------------

def _load_csv_data(use_case_id: str, test_data_dir: str) -> Optional[Dict]:
    """Load use case data from test CSV files."""
    try:
        import csv

        def read_csv(filename: str) -> List[Dict]:
            path = os.path.join(test_data_dir, filename)
            if not os.path.exists(path):
                return []
            with open(path, newline="", encoding="utf-8") as f:
                return list(csv.DictReader(f))

        def filter_by_uc(rows: List[Dict]) -> List[Dict]:
            return [r for r in rows if r.get("use_case_id") == use_case_id]

        # Master record
        all_masters = read_csv("use_case_master.csv")
        masters = [r for r in all_masters if r.get("use_case_id") == use_case_id]
        if not masters:
            return None

        uc = dict(masters[0])
        uc["source_systems"]             = filter_by_uc(read_csv("source_systems.csv"))
        uc["source_tables"]              = filter_by_uc(read_csv("source_tables.csv"))
        uc["source_columns"]             = filter_by_uc(read_csv("source_columns.csv"))
        uc["target_tables"]              = filter_by_uc(read_csv("target_tables.csv"))
        uc["target_columns"]             = filter_by_uc(read_csv("target_columns.csv"))
        uc["functional_requirements"]    = filter_by_uc(read_csv("functional_requirements.csv"))
        uc["nonfunctional_requirements"] = filter_by_uc(read_csv("nonfunctional_requirements.csv"))
        uc["data_quality_rules"]         = filter_by_uc(read_csv("data_quality_rules.csv"))
        uc["transformation_rules"]       = filter_by_uc(read_csv("transformation_rules.csv"))
        uc["stakeholders"]               = filter_by_uc(read_csv("stakeholders.csv"))
        return uc
    except Exception as e:
        logger.error(f"CSV load error: {e}")
        return None


def _load_db_data(use_case_id: str, db_url: str) -> Optional[Dict]:
    """Load use case data from PostgreSQL."""
    try:
        import psycopg2
        import psycopg2.extras
        conn = psycopg2.connect(db_url)
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

        def fetch(sql, params):
            cur.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]

        uc_rows = fetch("SELECT * FROM use_case_master WHERE use_case_id = %s", (use_case_id,))
        if not uc_rows:
            cur.close(); conn.close()
            return None
        uc = dict(uc_rows[0])

        tables = {
            "source_systems":             "SELECT * FROM source_systems WHERE use_case_id = %s",
            "source_tables":              "SELECT * FROM source_tables WHERE use_case_id = %s",
            "source_columns":             "SELECT * FROM source_columns WHERE use_case_id = %s",
            "target_tables":              "SELECT * FROM target_tables WHERE use_case_id = %s",
            "target_columns":             "SELECT * FROM target_columns WHERE use_case_id = %s",
            "functional_requirements":    "SELECT * FROM functional_requirements WHERE use_case_id = %s",
            "nonfunctional_requirements": "SELECT * FROM nonfunctional_requirements WHERE use_case_id = %s",
            "data_quality_rules":         "SELECT * FROM data_quality_rules WHERE use_case_id = %s",
            "transformation_rules":       "SELECT * FROM transformation_rules WHERE use_case_id = %s",
            "stakeholders":               "SELECT * FROM stakeholders WHERE use_case_id = %s",
        }
        for key, sql in tables.items():
            try:
                uc[key] = fetch(sql, (use_case_id,))
            except Exception:
                uc[key] = []

        cur.close(); conn.close()
        return uc
    except Exception as e:
        logger.error(f"DB load error: {e}")
        return None


# ---------------------------------------------------------------------------
# Progress display helpers
# ---------------------------------------------------------------------------

RESET  = "\033[0m"
GREEN  = "\033[32m"
YELLOW = "\033[33m"
CYAN   = "\033[36m"
RED    = "\033[31m"
BOLD   = "\033[1m"
DIM    = "\033[2m"


def _bar(fraction: float, width: int = 30) -> str:
    filled = int(width * fraction)
    return f"[{'█' * filled}{'░' * (width - filled)}]"


def _print_header(use_case_id: str, use_case_name: str, source: str):
    print()
    print(f"{BOLD}{'=' * 70}{RESET}")
    print(f"{BOLD}  NiData Multi-Agent Delivery Pipeline{RESET}")
    print(f"{BOLD}{'=' * 70}{RESET}")
    print(f"  Use Case : {CYAN}{use_case_id}{RESET}")
    print(f"  Name     : {use_case_name}")
    print(f"  Source   : {source}")
    print(f"  Time     : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'=' * 70}")
    print()


def _print_agent_start(idx: int, total: int, display: str):
    frac = (idx - 1) / total
    bar = _bar(frac)
    print(f"  {YELLOW}{bar}{RESET}  {idx}/{total}")
    print(f"  {BOLD}Running:{RESET} {display}...", end="", flush=True)


def _print_agent_done(display: str, elapsed: float, claude_enhanced: bool):
    tag = f"  {DIM}(Claude-enhanced){RESET}" if claude_enhanced else ""
    print(f"\r  {GREEN}✓ DONE{RESET}   {display} ({elapsed:.1f}s){tag}   ")


def _print_agent_fail(display: str, error: str):
    print(f"\r  {RED}✗ FAILED{RESET} {display}: {error}   ")


def _print_artifact_manifest(manifest: Dict, output_dir: str, use_case_id: str):
    print()
    print(f"{BOLD}{'─' * 70}{RESET}")
    print(f"{BOLD}  Generated Artifacts{RESET}")
    print(f"{'─' * 70}")
    base = os.path.join(output_dir, use_case_id)
    if os.path.exists(base):
        for root, _, files in os.walk(base):
            for f in sorted(files):
                fpath = os.path.join(root, f)
                size = os.path.getsize(fpath)
                rel = os.path.relpath(fpath, output_dir)
                print(f"  {GREEN}✓{RESET} {rel}  {DIM}({size:,} bytes){RESET}")
    print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="NiData CLI demo runner — executes the 7-agent delivery pipeline"
    )
    parser.add_argument("--use-case-id", required=True, help="Use case ID (e.g. UC-CR-2026-001)")
    parser.add_argument(
        "--source",
        choices=["csv", "db"],
        default="csv",
        help="Data source: 'csv' (test data files) or 'db' (PostgreSQL)",
    )
    parser.add_argument("--db-url", default=None, help="PostgreSQL connection URL (overrides DATABASE_URL env)")
    parser.add_argument(
        "--test-data-dir",
        default=None,
        help="Path to test_data directory (default: auto-detect from repo structure)",
    )
    parser.add_argument("--output-dir", default="output", help="Output directory for artifacts")
    parser.add_argument("--platform", default="postgresql", help="Platform: postgresql|databricks|generic")
    args = parser.parse_args()

    use_case_id = args.use_case_id

    # --- Locate test data ---
    if args.test_data_dir:
        test_data_dir = args.test_data_dir
    else:
        # Auto-detect: walk up from app/ to repo root
        repo_root = os.path.abspath(os.path.join(APP_DIR, "..", ".."))
        test_data_dir = os.path.join(repo_root, "databricks", "volumes", "app_data", "test_data")

    # --- Load use case data ---
    use_case_data: Optional[Dict] = None
    source_label = args.source

    if args.source == "db":
        db_url = args.db_url or os.environ.get("DATABASE_URL", "")
        if not db_url:
            print(f"{RED}Error: --db-url or DATABASE_URL env var required for --source db{RESET}")
            sys.exit(1)
        print(f"Loading {use_case_id} from database...")
        use_case_data = _load_db_data(use_case_id, db_url)
        source_label = "PostgreSQL"
    else:
        print(f"Loading {use_case_id} from CSV files ({test_data_dir})...")
        use_case_data = _load_csv_data(use_case_id, test_data_dir)
        source_label = f"CSV ({test_data_dir})"

    if not use_case_data:
        print(f"{RED}Error: Use case '{use_case_id}' not found in {args.source} source.{RESET}")
        sys.exit(1)

    use_case_name = use_case_data.get("use_case_name", use_case_id)
    row_summary = {k: len(v) for k, v in use_case_data.items() if isinstance(v, list)}
    print(f"Loaded: {row_summary}")

    _print_header(use_case_id, use_case_name, source_label)

    # --- Import orchestrator ---
    try:
        from multi_agent_delivery import (
            MultiAgentDeliveryOrchestrator,
            DELIVERY_AGENTS,
            DeliveryContext,
            DeliveryState,
            MissCategory,
            MissSeverity,
        )
    except ImportError as e:
        print(f"{RED}Import error: {e}{RESET}")
        sys.exit(1)

    import uuid as _uuid

    orchestrator = MultiAgentDeliveryOrchestrator(
        config={},
        platform=args.platform,
        output_dir=args.output_dir,
    )

    claude_status = "enabled" if orchestrator.claude else "not configured (deterministic mode)"
    print(f"  Claude API : {CYAN}{claude_status}{RESET}")
    print()

    # --- Build context manually for step-by-step progress ---
    workflow_id = str(_uuid.uuid4())
    orchestrator.workflow_id = workflow_id
    orchestrator.feedback.load_from_file(use_case_id)

    context = DeliveryContext(
        workflow_id=workflow_id,
        use_case_id=use_case_id,
        state=DeliveryState.INITIALIZED,
        use_case_data=use_case_data,
        bi_metadata={},
        started_at=datetime.now().isoformat(),
    )

    total_agents = len(DELIVERY_AGENTS)
    pipeline_ok = True

    for idx, agent_def in enumerate(DELIVERY_AGENTS, 1):
        agent_name = agent_def["name"]
        display    = agent_def["display"]
        target_state = agent_def["state_on_complete"]

        _print_agent_start(idx, total_agents, display)
        t0 = time.monotonic()

        try:
            agent_obj = orchestrator.agents[agent_name]
            output = agent_obj.execute(context, orchestrator.config)
            output = orchestrator._call_claude(agent_name, output, context)
            context.agent_outputs[agent_name] = output
            context.state = target_state
            elapsed = time.monotonic() - t0
            _print_agent_done(display, elapsed, bool(output.get("_claude_enhanced")))
        except Exception as e:
            _print_agent_fail(display, str(e))
            context.errors.append(f"{display}: {str(e)}")
            context.state = DeliveryState.FAILED
            pipeline_ok = False
            break

    # --- Final progress bar ---
    print(f"  {_bar(1.0 if pipeline_ok else (total_agents - 1) / total_agents)}  {total_agents}/{total_agents}")
    print()

    if not pipeline_ok:
        print(f"{RED}Pipeline FAILED:{RESET}")
        for err in context.errors:
            print(f"  • {err}")
        sys.exit(1)

    # --- Generate artifacts ---
    print(f"  Generating artifacts...", end="", flush=True)
    t0 = time.monotonic()
    artifacts_manifest = orchestrator._generate_artifacts(context)
    context.state = DeliveryState.COMPLETED
    context.completed_at = datetime.now().isoformat()
    elapsed = time.monotonic() - t0
    print(f"\r  {GREEN}✓{RESET} Artifacts generated ({elapsed:.1f}s)   ")

    _print_artifact_manifest(artifacts_manifest, args.output_dir, use_case_id)

    print(f"{BOLD}{'=' * 70}{RESET}")
    print(f"{GREEN}{BOLD}  Pipeline COMPLETED{RESET}  —  {use_case_id}")
    print(f"{'=' * 70}")
    print()


if __name__ == "__main__":
    main()
