"""Build the run record: what is needed to reproduce a run.

It is the only artifact that may differ between two runs on the same intake.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from delivery.contracts import PUBLISHED, RiskProfile, RunRecord

_PACKAGE_ROOT = Path(__file__).resolve().parents[1]


def input_hash(use_case_data: dict[str, Any]) -> str:
    """SHA-256 of the intake as canonical JSON: sorted keys, no extra whitespace."""
    canonical = json.dumps(use_case_data, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def code_commit() -> str:
    """The commit of the code that is running.

    ``DELIVERY_CODE_COMMIT`` wins, so an image built without a ``.git`` folder can
    still record it. Otherwise ask git. The word ``unknown`` is the fallback.
    """
    declared = os.environ.get("DELIVERY_CODE_COMMIT", "").strip()
    if declared:
        return declared
    git = shutil.which("git")
    if git is None:
        return "unknown"
    try:
        completed = subprocess.run(
            [git, "rev-parse", "HEAD"],
            cwd=_PACKAGE_ROOT,
            capture_output=True,
            stdin=subprocess.DEVNULL,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    commit = completed.stdout.strip()
    return commit if completed.returncode == 0 and commit else "unknown"


def contract_versions() -> dict[str, str]:
    return {name: model.contract_version for name, model in sorted(PUBLISHED.items())}


def build_run_record(
    *,
    run_id: str,
    use_case_id: str,
    use_case_data: dict[str, Any],
    platform: str,
    started_at: str,
    completed_at: str,
    risk_profile: RiskProfile | None = None,
) -> RunRecord:
    return RunRecord(
        run_id=run_id,
        use_case_id=use_case_id,
        started_at=started_at,
        completed_at=completed_at,
        platform=platform,
        code_commit=code_commit(),
        contract_versions=contract_versions(),
        input_hash=input_hash(use_case_data),
        risk_profile=risk_profile,
    )


def render_run_record(record: RunRecord) -> str:
    return json.dumps(record.model_dump(), indent=2, sort_keys=True) + "\n"
