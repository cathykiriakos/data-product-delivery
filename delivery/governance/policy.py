"""Load the promotion policy of the active pack.

The policy is ``policy.yaml`` in the active domain pack, or the file named by
``DELIVERY_POLICY_FILE``. It is read once per process, and every check in it
is compiled at that point, so a policy that names a check kind, a key, a field
path or a Python check that does not exist fails here with the rule named.

This module is the one place the policy is read. ``evaluate``, ``profile``,
``quarantine`` and ``tiers`` all import it from here.
"""

from __future__ import annotations

import os
from functools import cache
from pathlib import Path
from typing import Any

import yaml

from delivery.domains import read_pack_yaml
from delivery.governance.checks import Check, compile_checks

# Names a policy file to use in place of the one shipped in this package.
POLICY_FILE_VARIABLE = "DELIVERY_POLICY_FILE"


@cache
def load_policy() -> dict[str, Any]:
    """The policy: the file in ``DELIVERY_POLICY_FILE``, or the active pack's ``policy.yaml``."""
    override = os.environ.get(POLICY_FILE_VARIABLE, "").strip()
    if override:
        policy = yaml.safe_load(Path(override).read_text(encoding="utf-8"))
    else:
        policy = read_pack_yaml("policy.yaml")
    compile_checks(policy)
    return policy


@cache
def shipped_checks() -> dict[str, Check]:
    """The compiled checks of the shipped policy, built once."""
    return compile_checks(load_policy())


def check_ids(policy: dict[str, Any]) -> list[str]:
    return [rule["id"] for rule in policy["checks"]]


__all__ = ["POLICY_FILE_VARIABLE", "check_ids", "load_policy", "shipped_checks"]
