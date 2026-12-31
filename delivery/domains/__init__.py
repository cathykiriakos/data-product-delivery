"""Domain packs: where the facts that differ between domains live.

A pack is a folder under ``delivery/domains/`` holding YAML files. This module
finds the active pack, reads its files and validates ``pack.yaml``. It knows
nothing about what the other files mean: the governance modules that read them
validate them.

The active pack is named by ``DELIVERY_DOMAIN_PACK`` and defaults to
``education``. It is read once per process. Whoever installs the platform
picks the pack. The platform never infers one from the data or the intake.

This module imports nothing from ``delivery.governance`` or ``delivery.contracts``,
so both can import it without a cycle.
"""

from __future__ import annotations

import os
from functools import cache
from importlib import resources
from importlib.resources.abc import Traversable

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

PACK_VARIABLE = "DELIVERY_DOMAIN_PACK"
DEFAULT_PACK = "education"

# Not a pack: the folder of definitions every pack may include, such as the
# person identifier types in core/sensitivity.yaml (ADR 0020). It has no
# pack.yaml, so it cannot be chosen as the active pack.
SHARED_FOLDER = "core"

# Every generated document must carry the disclaimer, and it must deny being a
# clearance in these words. A pack whose disclaimer drops one fails to load.
DISCLAIMER_MUST_SAY = ("suggestions", "not a determination", "has not been cleared")


class PackError(ValueError):
    """A pack is missing, or one of its files is not valid."""


class Pack(BaseModel):
    """The identity of a domain pack, from its ``pack.yaml``."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    label: str = Field(min_length=1)
    version: int = Field(ge=1)
    disclaimer: str = Field(min_length=1)
    project_tree: str | None = Field(
        default=None, description="The tree under trees/ a project answers, if the pack has one."
    )


def available_packs() -> list[str]:
    """The ids of the packs shipped in this package, sorted. The shared folder is not one."""
    root = resources.files(__name__)
    return sorted(
        entry.name
        for entry in root.iterdir()
        if entry.is_dir() and entry.joinpath("pack.yaml").is_file()
    )


def active_pack_id() -> str:
    """The pack named by ``DELIVERY_DOMAIN_PACK``, or the default."""
    return os.environ.get(PACK_VARIABLE, "").strip() or DEFAULT_PACK


def _folder(pack_id: str) -> Traversable:
    folder = resources.files(__name__).joinpath(pack_id)
    if not folder.joinpath("pack.yaml").is_file():
        raise PackError(
            f"No domain pack named {pack_id!r}. Available: {', '.join(available_packs())}."
        )
    return folder


def read_pack_text(file_name: str, pack_id: str | None = None) -> str:
    """The text of one file in a pack, the active pack by default."""
    pack_id = pack_id or active_pack_id()
    path = _folder(pack_id).joinpath(file_name)
    if not path.is_file():
        raise PackError(f"Domain pack {pack_id!r} has no {file_name}.")
    return path.read_text(encoding="utf-8")


def read_pack_yaml(file_name: str, pack_id: str | None = None) -> dict:
    """One YAML file in a pack, parsed. The top level must be a mapping."""
    pack_id = pack_id or active_pack_id()
    data = yaml.safe_load(read_pack_text(file_name, pack_id))
    if not isinstance(data, dict):
        raise PackError(f"{pack_id}/{file_name} must hold a mapping at the top level.")
    return data


def read_shared_yaml(file_name: str) -> dict:
    """One YAML file in the shared ``core`` folder, parsed."""
    path = resources.files(__name__).joinpath(SHARED_FOLDER, file_name)
    if not path.is_file():
        raise PackError(f"The shared folder {SHARED_FOLDER}/ has no {file_name}.")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise PackError(f"{SHARED_FOLDER}/{file_name} must hold a mapping at the top level.")
    return data


def load_pack(pack_id: str | None = None) -> Pack:
    """The validated ``pack.yaml`` of a pack, the active pack by default."""
    pack_id = pack_id or active_pack_id()
    return parse_pack(read_pack_yaml("pack.yaml", pack_id), pack_id)


def parse_pack(data: object, pack_id: str) -> Pack:
    """Validate the contents of a ``pack.yaml`` for the pack folder ``pack_id``."""
    try:
        pack = Pack.model_validate(data)
    except ValidationError as error:
        raise PackError(f"{pack_id}/pack.yaml is not valid:\n{error}") from error
    if pack.id != pack_id:
        raise PackError(f"{pack_id}/pack.yaml says its id is {pack.id!r}.")
    missing = [phrase for phrase in DISCLAIMER_MUST_SAY if phrase not in pack.disclaimer]
    if missing:
        raise PackError(
            f"The disclaimer in {pack_id}/pack.yaml must say: {', '.join(missing)}."
        )
    return pack


@cache
def active_pack() -> Pack:
    """The active pack, loaded once per process."""
    return load_pack()


__all__ = [
    "DEFAULT_PACK",
    "PACK_VARIABLE",
    "SHARED_FOLDER",
    "Pack",
    "PackError",
    "active_pack",
    "active_pack_id",
    "available_packs",
    "load_pack",
    "parse_pack",
    "read_pack_text",
    "read_pack_yaml",
    "read_shared_yaml",
]
