"""Evaluate an intake against the promotion policy and return a gap report.

``evaluate`` is a pure function of the intake, the policy, the risk profile
and a date. It reads nothing else and writes nothing. The policy file decides
what each check reads and its wording; the profile decides each check's
severity (``delivery.governance.profile``); the check kinds that do the
comparing are in ``delivery.governance.checks``.

Import this module by name (``delivery.governance.evaluate``). The package root
does not import it, so the contracts can depend on the sensitivity types
without a cycle.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Any

from delivery.contracts.governance import Gap, GapReport, Group, Severity
from delivery.contracts.intake import UseCaseIntake
from delivery.contracts.risk_profile import RiskProfile
from delivery.governance.checks import PYTHON_CHECKS, Check, CheckError, compile_checks
from delivery.governance.classification import use_profile
from delivery.governance.policy import POLICY_FILE_VARIABLE, load_policy, shipped_checks
from delivery.governance.profile import profile_for, resolve_profile, tree_answers


def evaluate(
    intake: UseCaseIntake | dict[str, Any],
    today: date,
    policy: dict[str, Any] | None = None,
    *,
    profile: RiskProfile | None = None,
    appetite: str | None = None,
    answers: Mapping[str, str] | None = None,
) -> GapReport:
    """The gaps an intake has against the policy on a given day.

    A raw dictionary is validated against the intake contract first, so an
    intake the contract rejects raises here and never gets a report.

    The severity of each gap comes from the profile. Pass one, or pass the
    ``appetite`` and the tree ``answers`` to build it from; with neither, the
    configured appetite and the tree answers in the intake's domain facts apply.
    """
    if not isinstance(intake, UseCaseIntake):
        intake = UseCaseIntake.model_validate(intake)
    if policy is None:
        policy, checks = load_policy(), shipped_checks()
    else:
        checks = compile_checks(policy)
    if profile is None:
        if answers is None:
            answers = tree_answers(intake)  # the intake's own answers, under any policy
        if policy is load_policy():
            profile = profile_for(intake, appetite) if answers is None else None
        if profile is None:
            profile = resolve_profile(policy, appetite=appetite, answers=answers)

    with use_profile(profile):  # the column checks read the profile's masking defaults
        gaps = [
            Gap(
                check=rule["id"],
                group=Group(rule["group"]),
                severity=profile.check_severity.get(rule["id"], Severity(rule["severity"])),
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
        risk_profile=profile,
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
