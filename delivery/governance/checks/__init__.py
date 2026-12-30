"""Turn the ``checks`` list of a policy file into callables.

Each rule in a policy file is either a primitive, declared under ``check`` as
a kind plus a field path plus wording, or the id of a Python check registered
in ``delivery.governance.checks.python``. ``compile_checks`` resolves every
rule and fails with the rule named if a kind, a key, a path or an id is wrong,
so a bad policy file is rejected when it is loaded.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from delivery.domains import PackError
from delivery.governance.checks.primitives import KINDS, Primitive, PrimitiveError, build
from delivery.governance.checks.python import PYTHON_CHECKS, Check, python_check


class CheckError(PackError):
    """A rule in the policy file names no check that exists."""


def compile_checks(policy: Mapping[str, Any]) -> dict[str, Check]:
    """One callable per rule in ``policy["checks"]``, keyed by rule id, in file order."""
    rules = policy.get("checks")
    if not isinstance(rules, list):
        raise CheckError("the policy has no `checks` list")
    compiled: dict[str, Check] = {}
    for rule in rules:
        rule_id = rule.get("id") if isinstance(rule, Mapping) else None
        if not isinstance(rule_id, str) or not rule_id:
            raise CheckError("every check needs an `id`")
        if rule_id in compiled:
            raise CheckError(f"check {rule_id!r} is listed twice")
        if "check" in rule:
            try:
                compiled[rule_id] = build(rule["check"])
            except PrimitiveError as error:
                raise CheckError(f"check {rule_id!r}: {error}") from error
        elif rule_id in PYTHON_CHECKS:
            compiled[rule_id] = PYTHON_CHECKS[rule_id]
        else:
            raise CheckError(
                f"check {rule_id!r} has no `check` block and no Python check is registered "
                f"under that id. Kinds: {', '.join(sorted(KINDS))}. "
                f"Python checks: {', '.join(sorted(PYTHON_CHECKS))}."
            )
    return compiled


__all__ = [
    "KINDS",
    "PYTHON_CHECKS",
    "Check",
    "CheckError",
    "Primitive",
    "compile_checks",
    "python_check",
]
