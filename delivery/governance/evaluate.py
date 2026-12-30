"""Evaluate an intake against the promotion policy and return a gap report.

``evaluate`` is a pure function of the intake, the policy and a date. It reads
nothing else and writes nothing. The policy file decides what each check
reads, its severity and its wording. The check kinds that do the comparing are
in ``delivery.governance.checks``.

Import this module by name (``delivery.governance.evaluate``). The package root
does not import it, so the contracts can depend on the sensitivity types
without a cycle.
"""

from __future__ import annotations

import os
from datetime import date
from functools import cache
from pathlib import Path
from typing import Any

import yaml

from delivery.contracts.governance import Gap, GapReport, Group, Severity
from delivery.contracts.intake import UseCaseIntake
from delivery.domains import read_pack_yaml
from delivery.governance.checks import PYTHON_CHECKS, Check, CheckError, compile_checks

# Names a policy file to use in place of the one shipped in this package.
POLICY_FILE_VARIABLE = "DELIVERY_POLICY_FILE"


@cache
def load_policy() -> dict[str, Any]:
    """The policy: the file in ``DELIVERY_POLICY_FILE``, or the active pack's ``policy.yaml``.

    Every check in it is compiled once here, so a policy that names a check
    kind, a key, a field path or a Python check that does not exist fails at
    load with the rule named, not on the first intake.
    """
    override = os.environ.get(POLICY_FILE_VARIABLE, "").strip()
    if override:
        policy = yaml.safe_load(Path(override).read_text(encoding="utf-8"))
    else:
        policy = read_pack_yaml("policy.yaml")
    compile_checks(policy)
    return policy


@cache
def _shipped_checks() -> dict[str, Check]:
    return compile_checks(load_policy())


def evaluate(
    intake: UseCaseIntake | dict[str, Any],
    today: date,
    policy: dict[str, Any] | None = None,
) -> GapReport:
    """The gaps an intake has against the policy on a given day.

    A raw dictionary is validated against the intake contract first, so an
    intake the contract rejects raises here and never gets a report.
    """
    if not isinstance(intake, UseCaseIntake):
        intake = UseCaseIntake.model_validate(intake)
    if policy is None:
        policy, checks = load_policy(), _shipped_checks()
    else:
        checks = compile_checks(policy)

    gaps = [
        Gap(
            check=rule["id"],
            group=Group(rule["group"]),
            severity=Severity(rule["severity"]),
            title=rule["title"],
            issue=issue,
            guidance=" ".join(rule["guidance"].split()),
        )
        for rule in policy["checks"]
        for issue in checks[rule["id"]](intake, today)
    ]
    return GapReport(
        use_case_id=intake.use_case_id,
        tier=intake.governance.tier,
        evaluated_on=today,
        policy_version=policy["version"],
        ready_for_promotion=not any(g.severity is Severity.BLOCKS_PROMOTION for g in gaps),
        gaps=gaps,
    )


__all__ = [
    "POLICY_FILE_VARIABLE",
    "PYTHON_CHECKS",
    "Check",
    "CheckError",
    "compile_checks",
    "evaluate",
    "load_policy",
]
