"""Read and edit the pick lists the screens offer.

A list lives in the repository. When there is no database, or a list is empty
there, the screens fall back to the list in the configuration file, which is
read-only.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from delivery.persistence.port import ReferenceValue, Repository
from delivery.persistence.setup import code_for, reference_values


class DuplicateValue(ValueError):
    """The list already has a value with this code."""


def pick_list(
    repository: Repository | None, config: Mapping[str, Any], list_name: str
) -> list[ReferenceValue]:
    """The values of a list, in order."""
    stored = repository.list_reference(list_name) if repository is not None else []
    if stored:
        return stored
    return reference_values((config.get("reference_data") or {}).get(list_name) or [])


def add_value(
    repository: Repository, config: Mapping[str, Any], list_name: str, label: str
) -> ReferenceValue:
    """Add a value at the end of a list. Raises ``DuplicateValue`` or ``ValueError``."""
    label = label.strip()
    if not label:
        raise ValueError("a value needs a name")
    current = pick_list(repository, config, list_name)
    code = code_for(label)
    if code in {value.code for value in current}:
        raise DuplicateValue(f"{label!r} is already in the list")
    added = ReferenceValue(code, label, max((v.sort_order for v in current), default=0) + 1)
    repository.replace_reference_list(list_name, [*current, added])
    return added


def remove_value(
    repository: Repository, config: Mapping[str, Any], list_name: str, code: str
) -> None:
    """Remove a value. Stored use cases keep the value they recorded."""
    current = pick_list(repository, config, list_name)
    repository.replace_reference_list(list_name, [v for v in current if v.code != code])
