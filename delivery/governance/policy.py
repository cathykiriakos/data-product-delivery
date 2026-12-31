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

from delivery.domains import active_pack_id, read_pack_yaml
from delivery.governance.checks import Check, compile_checks

# Names a policy file to use in place of the one shipped in this package.
POLICY_FILE_VARIABLE = "DELIVERY_POLICY_FILE"


def load_policy(pack_id: str | None = None) -> dict[str, Any]:
    """The policy of a pack, the active pack by default, read once per pack.

    For the active pack, the file in ``DELIVERY_POLICY_FILE`` replaces the pack's
    ``policy.yaml`` when it is set.
    """
    return _policy_of(pack_id or active_pack_id())


@cache
def _policy_of(pack_id: str) -> dict[str, Any]:
    override = os.environ.get(POLICY_FILE_VARIABLE, "").strip()
    if override and pack_id == active_pack_id():
        policy = yaml.safe_load(Path(override).read_text(encoding="utf-8"))
    else:
        policy = read_pack_yaml("policy.yaml", pack_id)
    compile_checks(policy)
    return policy


@cache
def shipped_checks() -> dict[str, Check]:
    """The compiled checks of the shipped policy, built once."""
    return compile_checks(load_policy())


def check_ids(policy: dict[str, Any]) -> list[str]:
    return [rule["id"] for rule in policy["checks"]]


__all__ = ["POLICY_FILE_VARIABLE", "check_ids", "load_policy", "shipped_checks"]
