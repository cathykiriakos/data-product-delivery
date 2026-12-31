"""Dotted paths into the intake contract.

A check in a policy file names the field it reads as a path such as
``governance.domain_facts.irb_expiry``. A segment ending in ``[]`` steps into each
element of a list, so ``governance.agreements[].expiry`` reads every
agreement's end date.

``validate_path`` walks the contract's own field annotations, so a path that
names a field the contract does not have fails when the policy is loaded, not
when the first intake is evaluated.
"""

from __future__ import annotations

import types
import typing
from datetime import date
from enum import Enum
from typing import Any, get_args, get_origin

from pydantic import BaseModel

from delivery.domains.facts import FactError, load_facts


class PathError(ValueError):
    """A path does not fit the contract it is read from."""


def strip_optional(annotation: Any) -> Any:
    """``X | None`` becomes ``X``. Anything else is returned as it is."""
    origin = get_origin(annotation)
    if origin is typing.Union or origin is types.UnionType:
        present = [arg for arg in get_args(annotation) if arg is not type(None)]
        if len(present) == 1:
            return present[0]
    return annotation


def _is_model(annotation: Any) -> bool:
    return isinstance(annotation, type) and issubclass(annotation, BaseModel)


def validate_path(model: type[BaseModel], path: str) -> Any:
    """The annotation of the field at the end of ``path``, or ``PathError``."""
    if not path or any(not segment.removesuffix("[]") for segment in path.split(".")):
        raise PathError(f"{path!r} is not a dotted field path")
    current: Any = model
    for segment in path.split("."):
        each = segment.endswith("[]")
        name = segment.removesuffix("[]")
        current = strip_optional(current)
        if get_origin(current) is dict:  # the domain facts: the step is a fact id
            if each:
                raise PathError(f"{path!r}: {name!r} is a fact, so '[]' does not apply")
            try:
                current = load_facts().get(name, path).annotation()
            except FactError as error:
                raise PathError(str(error)) from error
            continue
        if not _is_model(current):
            raise PathError(f"{path!r}: {name!r} is read from a value with no named fields")
        if name not in current.model_fields:
            raise PathError(f"{path!r}: {current.__name__} has no field {name!r}")
        current = current.model_fields[name].annotation
        if each:
            current = strip_optional(current)
            if get_origin(current) is not list:
                raise PathError(f"{path!r}: {name!r} is not a list, so '[]' does not apply")
            (current,) = get_args(current)
    return current


def is_list_path(path: str) -> bool:
    return "[]" in path


def resolve(obj: Any, path: str) -> list[tuple[Any, Any]]:
    """The values at ``path`` as ``(item, value)`` pairs.

    A plain path gives one pair with ``item`` ``None``. A path with ``[]``
    gives one pair per list element, where ``item`` is the element the value
    was read from. A ``None`` on the way gives a ``None`` value, so a check
    sees "missing" rather than an error when an optional block is absent.
    """
    pairs: list[tuple[Any, Any]] = [(None, obj)]
    for segment in path.split("."):
        each = segment.endswith("[]")
        name = segment.removesuffix("[]")
        advanced: list[tuple[Any, Any]] = []
        for item, current in pairs:
            if current is None:
                value = None
            elif isinstance(current, dict):
                value = current.get(name)
            else:
                value = getattr(current, name)
            if each:
                advanced.extend((element, element) for element in (value or []))
            else:
                advanced.append((item, value))
        pairs = advanced
    return pairs


def resolve_one(obj: Any, path: str) -> Any:
    """The single value at a plain path."""
    [(_, value)] = resolve(obj, path)
    return value


def plain(value: Any) -> Any:
    """A value as the policy file would write it: enums as their value, dates as ISO text."""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, date):
        return value.isoformat()
    return value


def is_missing(value: Any) -> bool:
    """Nothing recorded: ``None``, blank text, or an empty collection."""
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, list | tuple | set | dict):
        return len(value) == 0
    return False
