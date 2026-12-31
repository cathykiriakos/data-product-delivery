"""Build and run a demo from its fixture folder.

A demo folder holds a few source extracts and ``demo.yaml``. The extracts are
profiled the way an upload in the wizard is, so no table or column is typed by
hand. ``demo.yaml`` adds what a person would enter: the project, where each
file came from, the governance facts, the column decisions and the rules. It
also names the domain pack it was written for, and the build refuses to run
under another one.

    python -m delivery.demo                 # build the intake, write artifacts to ./output
    python -m delivery.demo --check         # fail if the committed intake or golden files differ
    python -m delivery.demo --write         # rewrite the committed intake and golden files
    python -m delivery.demo --store         # submit the intake to the configured database

The default folder is the student retention demo of the education pack. The
legal pack's demo is built the same way with its pack active:

    DELIVERY_DOMAIN_PACK=legal python -m delivery.demo --check --dir tests/fixtures/matter_outcomes
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

from delivery.contracts import UseCaseIntake
from delivery.domains import DEFAULT_PACK, PACK_VARIABLE, active_pack_id
from delivery.persistence import open_repository
from delivery.pipeline import run_pipeline
from delivery.pipeline.runner import PipelineResult
from delivery.services import intake as intake_service

DEFAULT_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "student_retention"

# Committed file under ``golden/`` -> the artifact it is a copy of.
GOLDEN = {
    "ddl_complete.sql": "sql/ddl_complete.sql",
    "dq_assertions.sql": "tests/dq_assertions.sql",
    "graph.json": "graph.json",
}


class WrongPack(RuntimeError):
    """The demo was written for a pack that is not the active one."""


def _spec(folder: Path) -> dict[str, Any]:
    """``demo.yaml`` with its dates as text, the way a form supplies them.

    The file names its pack under ``domain_pack`` (the default pack when it
    does not). A demo built under another pack would be validated against the
    wrong facts, so that is refused here with the variable to set.
    """
    loaded = yaml.safe_load((folder / "demo.yaml").read_text(encoding="utf-8"))
    wanted = str(loaded.get("domain_pack") or DEFAULT_PACK)
    if wanted != active_pack_id():
        raise WrongPack(
            f"{folder / 'demo.yaml'} was written for the {wanted!r} pack and the active pack "
            f"is {active_pack_id()!r}. Run with {PACK_VARIABLE}={wanted}."
        )
    return json.loads(json.dumps(loaded, default=str))


def _column(draft: dict[str, Any], table: str, column: str) -> dict[str, Any]:
    for row in draft["source_columns"]:
        if (row["table_name"], row["column_name"]) == (table, column):
            return row
    raise KeyError(f"demo.yaml names {table}.{column}, which no extract has")


def build_draft(folder: str | Path = DEFAULT_DIR) -> dict[str, Any]:
    """The demo as a wizard draft: profiled files plus the facts in ``demo.yaml``."""
    folder = Path(folder)
    spec = _spec(folder)
    profiled_on = date.fromisoformat(spec["profiled_on"])
    draft = intake_service.new_draft(datetime.combine(profiled_on, datetime.min.time()))
    draft.update(
        use_case_id=spec["use_case_id"],
        use_case_name=spec["use_case_name"],
        description=spec["description"],
        governance=spec["governance"],
        data_quality_rules=spec.get("data_quality_rules", []),
    )
    for source in spec["files"]:
        intake_service.add_profiled_file(
            draft,
            source["file"],
            (folder / "extracts" / source["file"]).read_bytes(),
            profiled_on,
            source.get("supplier", ""),
            source.get("received_on", ""),
            source.get("agreement_reference", ""),
        )
    for key in spec.get("foreign_keys", []):
        _column(draft, key["table"], key["column"])["is_foreign_key"] = True
    for decision in spec.get("column_decisions", []):
        intake_service.record_decision(
            _column(draft, decision["table"], decision["column"]),
            decision["decision"],
            decision.get("decided_by", ""),
            decision.get("reason", ""),
        )
    return draft


def build_intake(folder: str | Path = DEFAULT_DIR) -> UseCaseIntake:
    """The demo intake, validated. Raises ``IntakeRejected`` if the fixture is wrong."""
    draft = build_draft(folder)
    review = intake_service.review(draft, date.fromisoformat(_spec(Path(folder))["profiled_on"]))
    if review.intake is None:
        raise intake_service.IntakeRejected(review.problems)
    return review.intake


def intake_json(intake: UseCaseIntake) -> str:
    return json.dumps(intake.model_dump(mode="json"), indent=2) + "\n"


def generate(
    intake: UseCaseIntake, output_dir: str | Path, platform: str = "postgres"
) -> PipelineResult:
    """Run the pipeline on the demo intake and write its artifacts."""
    return run_pipeline(
        intake.use_case_id,
        intake.model_dump(mode="json"),
        platform=platform,
        output_dir=str(output_dir),
        config={},
        repository=None,
    )


def golden_files(intake: UseCaseIntake, output_dir: str | Path) -> dict[str, str]:
    """What the committed files should hold: relative path -> text."""
    result = generate(intake, output_dir)
    if not result.completed:
        raise RuntimeError("the demo run did not complete: " + "; ".join(result.state.errors))
    produced = Path(output_dir) / intake.use_case_id
    files = {"intake.json": intake_json(intake)}
    for name, artifact in GOLDEN.items():
        files[f"golden/{name}"] = (produced / artifact).read_text(encoding="utf-8")
    return files


def differences(folder: str | Path = DEFAULT_DIR) -> list[str]:
    """The committed files that no longer match what the code generates."""
    folder = Path(folder)
    with tempfile.TemporaryDirectory() as scratch:
        expected = golden_files(build_intake(folder), scratch)
    stale = []
    for relative, text in expected.items():
        path = folder / relative
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            stale.append(relative)
    return stale


def write_golden(folder: str | Path = DEFAULT_DIR) -> list[str]:
    folder = Path(folder)
    with tempfile.TemporaryDirectory() as scratch:
        expected = golden_files(build_intake(folder), scratch)
    for relative, text in expected.items():
        path = folder / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    return sorted(expected)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and run a demo from its fixture folder.")
    parser.add_argument("--dir", default=str(DEFAULT_DIR), help="the demo fixture folder")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--platform", default="postgres")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true", help="compare with the committed files")
    actions.add_argument("--write", action="store_true", help="rewrite the committed files")
    actions.add_argument("--store", action="store_true", help="submit to the configured database")
    args = parser.parse_args(argv)

    if args.check:
        stale = differences(args.dir)
        for relative in stale:
            print(f"Out of date: {relative}")
        print("Run: python -m delivery.demo --write" if stale else "The demo files are current.")
        return 1 if stale else 0
    if args.write:
        for relative in write_golden(args.dir):
            print(f"Wrote {relative}")
        return 0
    if args.store:
        repository = open_repository(env=os.environ)
        if repository is None:
            print("No database is configured. Set DATABASE_URL.")
            return 1
        submission = intake_service.submit(repository, build_draft(args.dir), date.today())
        print(f"Stored {submission.intake.use_case_id}")
        for item in submission.quarantine:
            print(f"Quarantined: {item.label}, decide by {item.resolve_by.isoformat()}")
        return 0

    intake = build_intake(args.dir)
    result = generate(intake, args.output_dir, args.platform)
    print(f"Status: {result.status}")
    for error in result.state.errors:
        print(f"Error: {error}")
    print(f"Artifacts: {Path(args.output_dir) / intake.use_case_id}")
    return 0 if result.completed else 1


if __name__ == "__main__":
    sys.exit(main())
