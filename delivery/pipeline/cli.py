"""Command line entry for the delivery pipeline.

    python -m delivery.pipeline.cli --use-case-id UC-1 --use-case-file intake.json --platform postgres

Without ``--use-case-file`` the intake is loaded from the database when one is
configured (``DATABASE_URL``), and the run is recorded there. A stored use case
runs through the same service the wizard uses, so its quarantine records are
brought up to date and a decision it applies is noted on its record.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

import yaml

from delivery.persistence import open_repository, stored_use_case
from delivery.pipeline.runner import run_pipeline
from delivery.platform import ACCEPTED_NAMES, resolve_platform
from delivery.services.runs import run_stored_to_end

EMPTY_COLLECTIONS = (
    "source_systems",
    "source_tables",
    "source_columns",
    "target_tables",
    "functional_requirements",
    "nonfunctional_requirements",
    "data_quality_rules",
    "transformation_rules",
    "stakeholders",
)


def empty_use_case(use_case_id: str) -> dict[str, Any]:
    """The stub the pipeline runs on when no intake file is given."""
    use_case: dict[str, Any] = {name: [] for name in EMPTY_COLLECTIONS}
    use_case.update(use_case_id=use_case_id, use_case_name=use_case_id, description="")
    return use_case


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the seven-agent delivery pipeline.")
    parser.add_argument("--config", default="config.yaml", help="configuration file, if present")
    parser.add_argument("--use-case-id", required=True)
    parser.add_argument("--use-case-file", help="JSON file with the use-case intake")
    parser.add_argument(
        "--platform",
        choices=ACCEPTED_NAMES,
        help="defaults to DEPLOYMENT_MODE, then the config file, then postgres",
    )
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args(argv)

    config_path = Path(args.config)
    config = yaml.safe_load(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}

    platform = args.platform or resolve_platform(config, os.environ).value
    repository = open_repository(config, os.environ)

    use_case = empty_use_case(args.use_case_id)
    stored = None
    if args.use_case_file:
        use_case = json.loads(Path(args.use_case_file).read_text(encoding="utf-8"))
    else:
        stored = stored_use_case(repository, args.use_case_id)

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    if stored is not None and repository is not None:
        result = run_stored_to_end(
            repository, args.use_case_id, platform, args.output_dir, config or {}
        )
    else:
        result = run_pipeline(
            args.use_case_id,
            use_case,
            platform=platform,
            output_dir=args.output_dir,
            config=config or {},
            repository=repository,
        )

    print(f"\nStatus: {result.status}")
    for error in result.state.errors:
        print(f"Error: {error}")
    print(f"Artifacts: {json.dumps(result.artifacts, indent=2, default=str)}")
    return 0 if result.completed else 1


if __name__ == "__main__":
    sys.exit(main())
