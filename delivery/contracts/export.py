"""Write each published contract to ``docs/contracts`` as JSON Schema.

    python -m delivery.contracts.export          # write the files
    python -m delivery.contracts.export --check  # exit 1 if any file is stale
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from delivery.contracts import PUBLISHED

SCHEMA_DIR = Path(__file__).resolve().parents[2] / "docs" / "contracts"


def render(name: str) -> str:
    """The exact text of the schema file for one contract."""
    return json.dumps(PUBLISHED[name].json_schema(), indent=2, sort_keys=True) + "\n"


def schema_path(name: str, schema_dir: Path = SCHEMA_DIR) -> Path:
    return schema_dir / f"{name}.schema.json"


def stale(schema_dir: Path = SCHEMA_DIR) -> list[str]:
    """Names of contracts whose file is missing or differs, plus orphan files."""
    problems = [
        name
        for name in PUBLISHED
        if not schema_path(name, schema_dir).exists()
        or schema_path(name, schema_dir).read_text(encoding="utf-8") != render(name)
    ]
    expected = {schema_path(name, schema_dir).name for name in PUBLISHED}
    orphans = sorted(p.name for p in schema_dir.glob("*.schema.json") if p.name not in expected)
    return problems + orphans


def write(schema_dir: Path = SCHEMA_DIR) -> None:
    schema_dir.mkdir(parents=True, exist_ok=True)
    for name in PUBLISHED:
        schema_path(name, schema_dir).write_text(render(name), encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if any schema file is stale")
    args = parser.parse_args(argv)

    if args.check:
        problems = stale()
        if problems:
            print("Stale or unexpected contract schemas: " + ", ".join(problems))
            print("Run: python -m delivery.contracts.export")
            return 1
        print(f"{len(PUBLISHED)} contract schemas are current.")
        return 0

    write()
    print(f"Wrote {len(PUBLISHED)} contract schemas to {SCHEMA_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
