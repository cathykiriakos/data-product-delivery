"""Assemble the folder Databricks Apps deploys for the intake wizard.

Databricks Apps uploads one folder. The wizard's code lives in ``docker/app``
and the shared package in ``delivery``, so this script copies both, with the base
configuration, into ``databricks/app/bundle`` (ignored by git), and adds
``app.yaml`` and ``requirements.txt`` from this folder.

    python databricks/app/build.py                 # writes databricks/app/bundle
    python databricks/app/build.py --out some/dir  # writes elsewhere

Nothing is changed on the way: the same files run in Docker and on Databricks.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent

# source, relative to the repo root -> destination, relative to the bundle
COPIES = {
    "docker/app": ".",
    "docker/config/config.yaml": "config/config.yaml",
    "delivery": "delivery",
    "databricks/app/app.yaml": "app.yaml",
    "databricks/app/requirements.txt": "requirements.txt",
}

IGNORED = shutil.ignore_patterns("__pycache__", "*.pyc", "bundle", ".streamlit")


def build(out: Path, repo_root: Path = REPO_ROOT) -> list[str]:
    """Write the bundle and return the top-level entries it holds, sorted."""
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for source, destination in COPIES.items():
        source_path = repo_root / source
        target = out / destination
        if source_path.is_dir():
            shutil.copytree(source_path, target, ignore=IGNORED, dirs_exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_path, target)
    return sorted(path.name for path in out.iterdir())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Assemble the Databricks Apps folder.")
    parser.add_argument("--out", default=str(HERE / "bundle"), help="where to write the bundle")
    args = parser.parse_args(argv)
    entries = build(Path(args.out))
    print(f"Wrote {args.out} with: {', '.join(entries)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
