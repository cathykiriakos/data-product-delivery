"""Column sensitivity types: the one definition artifacts and intake both read.

The types themselves come from the active domain pack's ``sensitivity.yaml``
(see ``delivery.domains``). This module validates that file, enforces the floors
no pack may loosen, and holds the matching and decision rules.

A match here is a suggestion made from a column name. It is not a finding that
a column holds sensitive data, and the absence of a match is not a clearance.
Generated documents say so in the pack's disclaimer.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from enum import StrEnum
from functools import cache
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from delivery.domains import (
    SHARED_FOLDER,
    PackError,
    active_pack,
    active_pack_id,
    read_pack_yaml,
    read_shared_yaml,
)


def disclaimer() -> str:
    """The active pack's disclaimer, carried by every generated document."""
    return active_pack().disclaimer


class Sensitivity(StrEnum):
    RESTRICTED = "RESTRICTED"
    CONFIDENTIAL = "CONFIDENTIAL"


class MaskStrategy(StrEnum):
    """What the generated design does with a flagged column."""

    HASH = "HASH"  # one-way hash, still joinable
    REDACT = "REDACT"  # replaced with a fixed marker
    YEAR_ONLY = "YEAR_ONLY"  # a date reduced to its year
    LAST4 = "LAST4"  # all but the last four characters hidden
    REMOVE = "REMOVE"  # left out of every generated table and view
    KEEP = "KEEP"  # shown in clear, on a named person's recorded decision


# The strategies that replace a value with an expression in a masked view.
MASKING = frozenset(
    {MaskStrategy.HASH, MaskStrategy.REDACT, MaskStrategy.YEAR_ONLY, MaskStrategy.LAST4}
)


@dataclass(frozen=True)
class SensitivityType:
    code: str
    label: str
    sensitivity: Sensitivity
    strategy: MaskStrategy
    # Each phrase is a run of name tokens that must appear together, in order.
    phrases: tuple[tuple[str, ...], ...]


def _phrases(*names: str) -> tuple[tuple[str, ...], ...]:
    return tuple(tuple(name.split("_")) for name in names)


# --- loading a pack's types, and the floors no pack may loosen -------------------

GOVERNMENT_ID = "GOVERNMENT_ID"
OWNER_MARKED = "OWNER_MARKED"


class _TypeSpec(BaseModel):
    """One entry in a pack's ``sensitivity.yaml``."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]*$")
    label: str = Field(min_length=1)
    sensitivity: Sensitivity
    strategy: MaskStrategy
    phrases: list[str] = Field(min_length=1)

    @field_validator("phrases")
    @classmethod
    def _phrases_are_lower_snake(cls, phrases: list[str]) -> list[str]:
        for phrase in phrases:
            if not re.fullmatch(r"[a-z0-9]+(_[a-z0-9]+)*", str(phrase)):
                raise ValueError(f"phrase {phrase!r} must be lower-case tokens joined by _")
        return phrases


class _Include(BaseModel):
    """``- include: core`` in a pack's list: the shared types go here, in their order.

    ``add_phrases`` adds a pack's own names for a shared type, such as
    ``student_name`` for ``NAME``. A pack cannot change anything else about a
    shared type; if it needs to, it defines its own type instead.
    """

    model_config = ConfigDict(extra="forbid")

    include: Literal["core"]
    add_phrases: dict[str, list[str]] = Field(default_factory=dict)


class _SensitivityFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    types: list[_TypeSpec | _Include] = Field(min_length=1)


class _SharedFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    types: list[_TypeSpec] = Field(min_length=1)


def _shared_types(where: str) -> list[_TypeSpec]:
    try:
        return _SharedFile.model_validate(read_shared_yaml("sensitivity.yaml")).types
    except ValidationError as error:
        raise PackError(f"{SHARED_FOLDER}/sensitivity.yaml is not valid:\n{error}") from error


def _expand(entries: list[_TypeSpec | _Include], where: str) -> list[_TypeSpec]:
    """Splice the shared types in where a pack writes ``include: core``."""
    expanded: list[_TypeSpec] = []
    for entry in entries:
        if isinstance(entry, _TypeSpec):
            expanded.append(entry)
            continue
        shared = _shared_types(where)
        codes = {spec.code for spec in shared}
        unknown = sorted(set(entry.add_phrases) - codes)
        if unknown:
            raise PackError(
                f"{where}: add_phrases names {', '.join(unknown)}, which the shared types "
                f"do not define (they are: {', '.join(sorted(codes))})."
            )
        for spec in shared:
            extra = entry.add_phrases.get(spec.code, [])
            if extra:
                try:  # the added phrases obey the same rule as any other
                    spec = _TypeSpec.model_validate(
                        {**spec.model_dump(), "phrases": [*spec.phrases, *extra]}
                    )
                except ValidationError as error:
                    raise PackError(f"{where}: add_phrases for {spec.code}:\n{error}") from error
            expanded.append(spec)
    return expanded


def expanded_types(pack_id: str | None = None) -> dict[str, Any]:
    """A pack's ``sensitivity.yaml`` with every include spliced in, as plain data."""
    pack_id = pack_id or active_pack_id()
    where = f"{pack_id}/sensitivity.yaml"
    try:
        parsed = _SensitivityFile.model_validate(read_pack_yaml("sensitivity.yaml", pack_id))
    except ValidationError as error:
        raise PackError(f"{where} is not valid:\n{error}") from error
    return {"types": [spec.model_dump() for spec in _expand(parsed.types, where)]}


def _check_floors(specs: list[_TypeSpec], where: str) -> None:
    """Raise when a pack loosens a protection that holds in every domain."""
    codes = [spec.code for spec in specs]
    duplicates = sorted({code for code in codes if codes.count(code) > 1})
    if duplicates:
        raise PackError(f"{where}: type codes listed twice: {', '.join(duplicates)}.")
    if OWNER_MARKED in codes:
        raise PackError(f"{where}: {OWNER_MARKED} is reserved for columns the owner marks.")
    by_code = {spec.code: spec for spec in specs}
    government_id = by_code.get(GOVERNMENT_ID)
    if government_id is None:
        raise PackError(f"{where}: every pack must define {GOVERNMENT_ID}.")
    if (
        government_id.sensitivity is not Sensitivity.RESTRICTED
        or government_id.strategy is not MaskStrategy.REMOVE
    ):
        raise PackError(f"{where}: {GOVERNMENT_ID} must be RESTRICTED with strategy REMOVE.")
    kept = [spec.code for spec in specs if spec.strategy is MaskStrategy.KEEP]
    if kept:
        raise PackError(
            f"{where}: KEEP needs a named decision and cannot be a default ({', '.join(kept)})."
        )


def load_sensitivity_types(pack_id: str | None = None) -> tuple[SensitivityType, ...]:
    """The validated sensitivity types of a pack, the active pack by default, in order."""
    pack_id = pack_id or active_pack_id()
    return parse_sensitivity_types(
        read_pack_yaml("sensitivity.yaml", pack_id), f"{pack_id}/sensitivity.yaml"
    )


def parse_sensitivity_types(data: Any, where: str) -> tuple[SensitivityType, ...]:
    """Validate the contents of a ``sensitivity.yaml``, splice in any include, apply the floors."""
    try:
        parsed = _SensitivityFile.model_validate(data)
    except ValidationError as error:
        raise PackError(f"{where} is not valid:\n{error}") from error
    specs = _expand(parsed.types, where)
    _check_floors(specs, where)
    return tuple(
        SensitivityType(
            spec.code, spec.label, spec.sensitivity, spec.strategy, _phrases(*spec.phrases)
        )
        for spec in specs
    )


# Order matters: the first type with a matching phrase wins, so the more
# specific types come first ("email_address" is an email, not an address).
# The types are read once per pack, when first needed, so that one process
# serves the pack chosen at start-up and a test can switch packs.
@cache
def _types_of(pack_id: str) -> tuple[SensitivityType, ...]:
    return load_sensitivity_types(pack_id)


def sensitivity_types(pack_id: str | None = None) -> tuple[SensitivityType, ...]:
    """The sensitivity types of a pack, the active pack by default, in match order."""
    return _types_of(pack_id or active_pack_id())


def _by_code() -> dict[str, SensitivityType]:
    return {entry.code: entry for entry in sensitivity_types()}


def _tokens(column_name: str) -> list[str]:
    """Lower-case name tokens. Splits on punctuation and on camelCase."""
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", column_name)
    spaced = re.sub(r"([A-Z])([A-Z][a-z])", r"\1 \2", spaced)  # SSNValue -> SSN Value
    return [token for token in re.split(r"[^a-z0-9]+", spaced.lower()) if token]


def _contains(tokens: list[str], phrase: tuple[str, ...]) -> bool:
    width = len(phrase)
    return any(tuple(tokens[i : i + width]) == phrase for i in range(len(tokens) - width + 1))


def classify_column(column_name: str) -> SensitivityType | None:
    """The sensitivity type a column name suggests, or None."""
    tokens = _tokens(column_name)
    for entry in sensitivity_types():
        if any(_contains(tokens, phrase) for phrase in entry.phrases):
            return entry
    return None


def suggested_type(column: dict[str, Any]) -> SensitivityType | None:
    """The type suggested for an intake column row: by its name, then by its values.

    ``profiled_type`` is set when a file was profiled and the values of a
    column matched a sensitive pattern its name did not give away. Values shaped
    like a government identifier win over the name, so the column is left out.
    """
    by_values = _by_code().get(str(column.get("profiled_type") or "").strip().upper())
    if by_values is not None and by_values.code == GOVERNMENT_ID:
        return by_values
    by_name = classify_column(str(column.get("column_name") or ""))
    if by_name is not None:
        return by_name
    return by_values


def sensitivity_type(code: str) -> SensitivityType:
    """Look a type up by its code. Raises KeyError for an unknown code."""
    return _by_code()[code]


# --- the risk profile in force -------------------------------------------------------

# The resolved profile for the run or review in progress. ``flag_column`` reads
# its masking defaults when the caller passes no profile. It is any object with
# ``mask_default`` and ``keep_in_clear_allowed`` mappings; the contract lives in
# ``delivery.contracts.risk_profile``, which this module cannot import.
_ACTIVE_PROFILE: ContextVar[Any | None] = ContextVar("delivery_active_profile", default=None)


def active_profile() -> Any | None:
    """The profile set by ``use_profile`` for this context, or None."""
    return _ACTIVE_PROFILE.get()


@contextmanager
def use_profile(profile: Any | None) -> Iterator[None]:
    """Make ``profile`` the one every column decision in this block is held to."""
    token = _ACTIVE_PROFILE.set(profile)
    try:
        yield
    finally:
        _ACTIVE_PROFILE.reset(token)


# --- one column, with the decision recorded for it ------------------------------

NOT_SENSITIVE = "NOT_SENSITIVE"

SUGGESTED = "suggested"
OWNER = "owner"

# A hash without a secret key can be reversed for a short identifier by trying
# every value, and the last four digits of one are still sensitive.
_UNSAFE_FOR_GOVERNMENT_ID = frozenset({MaskStrategy.HASH, MaskStrategy.LAST4})


@dataclass(frozen=True)
class ColumnFlag:
    """The sensitivity of one intake column and what the design does with it.

    ``strategy`` is always safe to apply. When ``decided`` is false it is the
    fail-closed default, not something a person chose, and ``problem`` says why
    a stated decision was not accepted, if one was stated.
    """

    column_name: str
    code: str
    label: str
    sensitivity: Sensitivity
    strategy: MaskStrategy
    source: str  # "suggested" from the name, or "owner" when the owner marked it
    decided: bool
    decided_by: str = ""
    reason: str = ""
    problem: str = ""


def _enum_or_none(enum: type[StrEnum], value: Any) -> Any:
    text = str(value or "").strip().upper()
    return enum(text) if text in enum.__members__ else None


def _text(column: dict[str, Any], key: str) -> str:
    return str(column.get(key) or "").strip()


def flag_column(column: dict[str, Any], profile: Any | None = None) -> ColumnFlag | None:
    """The flag for one intake column row, or None when it is not sensitive.

    The name, or the profiled values, give a suggestion. Four keys on the row record a decision:

    - ``sensitivity``: ``RESTRICTED`` or ``CONFIDENTIAL`` marks the column
      whatever its name says. ``NOT_SENSITIVE`` removes a suggestion.
    - ``masking_strategy``: one of the ``MaskStrategy`` values.
    - ``decision_by`` and ``decision_reason``: who decided and why. Both are
      needed to keep a column in clear, and to mark a column not sensitive
      when its name suggests a restricted type.

    Until a decision is recorded the design fails closed. A column flagged
    from its name gets the default masking for its type, as the risk profile
    sets it (the one passed, else the one active in this context, else the
    type's own). A column the owner marked restricted, and any government
    identifier, is left out. A profile may also forbid keeping a type in
    clear; a KEEP decision on such a column is not accepted.
    """
    profile = profile if profile is not None else _ACTIVE_PROFILE.get()
    written = _text(column, "column_name")
    if not written:
        return None
    name = written.lower()
    stated = _text(column, "sensitivity").upper()
    decided_by = _text(column, "decision_by")
    reason = _text(column, "decision_reason")
    named = bool(decided_by and reason)

    suggestion = suggested_type(column)  # the name as written: camelCase splits first
    marked = _enum_or_none(Sensitivity, stated)
    problem = ""
    if stated == NOT_SENSITIVE:
        suggests_restricted = (
            suggestion is not None and suggestion.sensitivity is Sensitivity.RESTRICTED
        )
        if not suggests_restricted or named:
            return None
        problem = "Marking this column not sensitive needs a name and a reason."
    if suggestion is None and marked is None:
        return None

    code = suggestion.code if suggestion else OWNER_MARKED
    chosen = _enum_or_none(MaskStrategy, column.get("masking_strategy"))
    if chosen is MaskStrategy.KEEP and not named:
        problem = "Keeping this column in clear needs a name and a reason."
    elif chosen is MaskStrategy.KEEP and not _keep_allowed(profile, code):
        problem = (
            "Keeping this column in clear is not allowed under the current risk profile. "
            "Mask it or remove it."
        )
    elif code == GOVERNMENT_ID and chosen in _UNSAFE_FOR_GOVERNMENT_ID:
        problem = (
            "A government identifier cannot be hashed or shortened. "
            "Remove it, redact it, or keep it with a named decision."
        )
    decided = chosen is not None and not problem

    if decided:
        strategy = chosen
    elif marked is Sensitivity.RESTRICTED:
        strategy = MaskStrategy.REMOVE
    elif suggestion is not None:
        strategy = _default_strategy(profile, suggestion)
    else:
        strategy = MaskStrategy.REDACT
    return ColumnFlag(
        column_name=name,
        code=code,
        label=suggestion.label if suggestion else "Marked by the data owner",
        sensitivity=marked or suggestion.sensitivity,
        strategy=strategy,
        source=OWNER if marked else SUGGESTED,
        decided=decided,
        decided_by=decided_by if decided else "",
        reason=reason if decided else "",
        problem=problem,
    )


def _default_strategy(profile: Any | None, suggestion: SensitivityType) -> MaskStrategy:
    """The masking an undecided column of this type gets: the profile's, else the type's."""
    defaults = getattr(profile, "mask_default", None) or {}
    named = defaults.get(suggestion.code)
    return MaskStrategy(named) if named else suggestion.strategy


def _keep_allowed(profile: Any | None, code: str) -> bool:
    allowed = getattr(profile, "keep_in_clear_allowed", None) or {}
    return bool(allowed.get(code, True))


def is_removed(column: dict[str, Any]) -> bool:
    """True when the design leaves this column out."""
    flag = flag_column(column)
    return flag is not None and flag.strategy is MaskStrategy.REMOVE
