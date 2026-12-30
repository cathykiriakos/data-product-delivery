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

import _bootstrap  # noqa: F401  (makes nidata importable from a checkout)

from nidata.persistence import open_repository, stored_use_case
from nidata.persistence.seed import load_use_case_from_csv
from nidata.pipeline import DELIVERY_AGENTS, iter_pipeline
from nidata.pipeline.events import (
    AgentFailed,
    AgentFinished,
    AgentStarted,
    ArtifactsWritten,
    PipelineFinished,
)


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


def _print_agent_done(display: str, elapsed: float):
    print(f"\r  {GREEN}✓ DONE{RESET}   {display} ({elapsed:.1f}s)   ")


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
    parser.add_argument("--platform", default="postgres", help="Platform: postgres or databricks")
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
        repository = open_repository(env={"DATABASE_URL": db_url})
        use_case_data = stored_use_case(repository, use_case_id)
        source_label = "PostgreSQL"
    else:
        print(f"Loading {use_case_id} from CSV files ({test_data_dir})...")
        use_case_data = load_use_case_from_csv(test_data_dir, use_case_id)
        source_label = f"CSV ({test_data_dir})"

    if not use_case_data:
        print(f"{RED}Error: Use case '{use_case_id}' not found in {args.source} source.{RESET}")
        sys.exit(1)

    use_case_name = use_case_data.get("use_case_name", use_case_id)
    row_summary = {k: len(v) for k, v in use_case_data.items() if isinstance(v, list)}
    print(f"Loaded: {row_summary}")

    _print_header(use_case_id, use_case_name, source_label)

    # --- Run the pipeline, printing each event ---
    total_agents = len(DELIVERY_AGENTS)
    started_at = time.monotonic()
    artifacts_manifest: dict = {}
    result = None

    for event in iter_pipeline(
        use_case_id,
        use_case_data,
        platform=args.platform,
        output_dir=args.output_dir,
    ):
        if isinstance(event, AgentStarted):
            _print_agent_start(event.index, total_agents, event.display)
            started_at = time.monotonic()
        elif isinstance(event, AgentFinished):
            _print_agent_done(event.display, time.monotonic() - started_at)
        elif isinstance(event, AgentFailed):
            _print_agent_fail(event.display, event.error)
        elif isinstance(event, ArtifactsWritten):
            artifacts_manifest = event.manifest
        elif isinstance(event, PipelineFinished):
            result = event.result

    # --- Final progress bar ---
    done = len(result.state.agent_outputs)
    print(f"  {_bar(done / total_agents)}  {done}/{total_agents}")
    print()

    if not result.completed:
        print(f"{RED}Pipeline FAILED:{RESET}")
        for err in result.state.errors:
            print(f"  \u2022 {err}")
        sys.exit(1)

    print(f"  {GREEN}\u2713{RESET} Artifacts generated")

    _print_artifact_manifest(artifacts_manifest, args.output_dir, use_case_id)

    print(f"{BOLD}{'=' * 70}{RESET}")
    print(f"{GREEN}{BOLD}  Pipeline COMPLETED{RESET}  —  {use_case_id}")
    print(f"{'=' * 70}")
    print()


if __name__ == "__main__":
    main()
