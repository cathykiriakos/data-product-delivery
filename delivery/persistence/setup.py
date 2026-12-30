"""Set up the platform schema and seed the pick lists.

    python -m delivery.persistence.setup                 # create what is missing
    python -m delivery.persistence.setup --recreate      # drop the schema first

This is the only path that applies the schema. Without ``--recreate`` it only
creates what is missing, so it is safe to run on every start: nothing stored is
touched. ``--recreate`` drops the platform schema and everything in it.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Any

import yaml

from delivery.persistence import open_repository
from delivery.persistence.port import ReferenceValue, Repository, SchemaVersionMismatch

# pick list name -> the key under reference_data in config.yaml
REFERENCE_LISTS = {
    "units": "units",
    "stakeholder_roles": "stakeholder_roles",
    "requestor_roles": "requestor_roles",
    "connection_types": "connection_types",
    "authentication_methods": "authentication_methods",
    "data_quality_severity": "data_quality_severity",
    "data_quality_actions": "data_quality_actions",
    "scd_types": "scd_types",
}


def code_for(label: str) -> str:
    """A stable code for a pick list label: upper case, words joined by underscores."""
    return re.sub(r"[^A-Z0-9]+", "_", label.upper()).strip("_")


def reference_values(labels: list[Any]) -> list[ReferenceValue]:
    return [
        ReferenceValue(code_for(str(label)), str(label), position)
        for position, label in enumerate(labels, 1)
    ]


def seed_reference_lists(repository: Repository, config: dict[str, Any]) -> list[str]:
    """Seed each pick list that is empty from config. A list with values is left alone."""
    configured = config.get("reference_data") or {}
    seeded = []
    for list_name, key in REFERENCE_LISTS.items():
        labels = configured.get(key) or []
        if labels and not repository.list_reference(list_name):
            repository.replace_reference_list(list_name, reference_values(labels))
            seeded.append(list_name)
    return seeded


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Set up the platform schema.")
    parser.add_argument("--config", default="config/config.yaml", help="base configuration file")
    parser.add_argument(
        "--recreate",
        action="store_true",
        help="drop the platform schema and everything stored in it, then create it again",
    )
    # Accepted so older commands keep working. The platform comes from the environment.
    parser.add_argument("--environment", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    repository = open_repository(env=os.environ)
    if repository is None:
        print("No database is configured. Set DATABASE_URL.")
        return 1

    try:
        repository.apply_schema(recreate=args.recreate)
    except SchemaVersionMismatch as error:
        print(f"Schema setup stopped: {error}")
        return 1

    config_path = Path(args.config)
    config = yaml.safe_load(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    seeded = seed_reference_lists(repository, config or {})
    print("Schema is in place." + (f" Seeded pick lists: {', '.join(seeded)}." if seeded else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
