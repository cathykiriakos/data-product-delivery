"""Load a use case from a folder of CSV files, and optionally store it.

The folder holds ``use_case_master.csv`` and one file per child collection,
each with a ``use_case_id`` column. The student retention demo (``python -m
delivery.demo --store``) is the usual way to seed a database; this loader is for
use cases exported from another system.

    python -m delivery.persistence.seed --dir path/to/csvs            # every use case
    python -m delivery.persistence.seed --dir path/to/csvs --use-case-id UC-1
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path
from typing import Any

from delivery.contracts import UseCaseIntake
from delivery.persistence import open_repository

COLLECTIONS = (
    "source_systems",
    "source_tables",
    "source_columns",
    "target_tables",
    "target_columns",
    "functional_requirements",
    "nonfunctional_requirements",
    "data_quality_rules",
    "transformation_rules",
    "stakeholders",
)


# A table collection, and the identifier its column rows point back with.
_PARENT_KEY = {"source_tables": "source_table_id", "target_tables": "target_table_id"}


def _rows(folder: Path, name: str) -> list[dict[str, str]]:
    path = folder / f"{name}.csv"
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def use_case_ids(folder: str | Path) -> list[str]:
    """The identifiers in a folder's master file."""
    return [row["use_case_id"] for row in _rows(Path(folder), "use_case_master")]


def _children(folder: Path, name: str, use_case_id: str, parents: dict[str, set[str]]) -> list:
    """Rows of one collection that belong to a use case.

    A row belongs by its own ``use_case_id``, or, when the file has no such
    column, by the identifier of a parent table that does.
    """
    selected = []
    for row in _rows(folder, name):
        if "use_case_id" in row:
            if row["use_case_id"] == use_case_id:
                selected.append(row)
        elif any(row.get(key) in ids for key, ids in parents.items()):
            selected.append(row)
    return selected


def load_use_case_from_csv(folder: str | Path, use_case_id: str) -> dict[str, Any] | None:
    """One use case as an intake dictionary, or None if the master file lacks it."""
    folder = Path(folder)
    master = [row for row in _rows(folder, "use_case_master") if row["use_case_id"] == use_case_id]
    if not master:
        return None
    use_case: dict[str, Any] = dict(master[0])
    parents: dict[str, set[str]] = {}
    for name in COLLECTIONS:
        use_case[name] = _children(folder, name, use_case_id, parents)
        key = _PARENT_KEY.get(name)
        if key:
            parents[key] = {row[key] for row in use_case[name] if row.get(key)}
    return use_case


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Store use cases from a folder of CSV files.")
    parser.add_argument("--dir", required=True, help="folder holding use_case_master.csv")
    parser.add_argument("--use-case-id", help="load only this use case")
    args = parser.parse_args(argv)

    repository = open_repository(env=os.environ)
    if repository is None:
        print("No database is configured. Set DATABASE_URL.")
        return 1

    wanted = [args.use_case_id] if args.use_case_id else use_case_ids(args.dir)
    if not wanted:
        print(f"No use case found in {args.dir}")
        return 1
    for use_case_id in wanted:
        data = load_use_case_from_csv(args.dir, use_case_id)
        if data is None:
            print(f"Use case {use_case_id} is not in {args.dir}")
            return 1
        repository.save_use_case(UseCaseIntake.model_validate(data))
        print(f"Stored {use_case_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
