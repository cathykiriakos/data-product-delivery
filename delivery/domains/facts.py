"""The domain facts a pack declares in ``facts.yaml``.

A fact is a question the wizard asks beyond the core governance block. Its
answer is recorded on the intake as ``governance.domain_facts[id]`` and read
by the checks in the pack's policy. The schema here says which ids exist,
what kind of value each holds, and which intake field a fact replaced before
D4 (``was``), so that a stored intake written then still loads.

This module knows nothing about the intake contract. The contract imports it
to validate the facts against the active pack.
"""

from __future__ import annotations

import copy
from datetime import date
from functools import cache
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from delivery.domains import PackError, active_pack_id, read_pack_yaml

FACTS_FILE = "facts.yaml"

FactKind = Literal["choice", "text", "date"]


class FactError(PackError):
    """A fact id the pack does not declare, or a value its kind cannot hold."""


class Option(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str = Field(min_length=1)
    label: str = Field(min_length=1)


class Fact(BaseModel):
    """One question of a pack."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    label: str = Field(min_length=1)
    kind: FactKind
    options: list[Option] = Field(default_factory=list)
    default: str | None = None
    help: str = ""
    was: str | None = Field(
        default=None,
        description="The dotted governance path this fact replaced before D4, if any.",
    )

    @model_validator(mode="after")
    def _options_match_the_kind(self) -> Fact:
        if self.kind == "choice":
            if len(self.options) < 2:
                raise ValueError(f"fact {self.id!r} is a choice with fewer than two options")
            values = [option.value for option in self.options]
            if len(set(values)) != len(values):
                raise ValueError(f"fact {self.id!r} repeats an option value")
            if self.default is not None and self.default not in values:
                raise ValueError(f"fact {self.id!r} has a default that is not an option")
        elif self.options:
            raise ValueError(f"fact {self.id!r} is {self.kind} and lists options")
        elif self.default is not None:
            raise ValueError(f"fact {self.id!r} is {self.kind} and has a default")
        return self

    @property
    def values(self) -> list[str]:
        return [option.value for option in self.options]

    def annotation(self) -> Any:
        """The type a check sees at ``governance.domain_facts.<id>``."""
        if self.kind == "choice":
            return Literal[tuple(self.values)] | None  # type: ignore[valid-type]
        if self.kind == "date":
            return date | None
        return str | None

    def coerce(self, value: Any, where: str) -> str | date | None:
        """``value`` as this fact holds it, or ``FactError`` naming the fact."""
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        if self.kind == "date":
            if isinstance(value, date):
                return value
            try:
                return date.fromisoformat(str(value).strip())
            except ValueError as error:
                raise FactError(f"{self.label}: enter a date as YYYY-MM-DD") from error
        if not isinstance(value, str):
            raise FactError(f"{self.label}: expected text, not {type(value).__name__}")
        value = value.strip()
        if self.kind == "choice" and value not in self.values:
            raise FactError(
                f"{self.label}: {value!r} is not one of the options "
                f"({', '.join(self.values)})."
            )
        return value


class FactSchema(BaseModel):
    """Every fact of one pack, by id."""

    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)
    facts: list[Fact]

    @model_validator(mode="after")
    def _ids_are_unique(self) -> FactSchema:
        ids = [fact.id for fact in self.facts]
        repeated = sorted({i for i in ids if ids.count(i) > 1})
        if repeated:
            raise ValueError(f"fact ids repeat: {', '.join(repeated)}")
        paths = [fact.was for fact in self.facts if fact.was]
        if len(set(paths)) != len(paths):
            raise ValueError("two facts name the same `was` path")
        return self

    @property
    def by_id(self) -> dict[str, Fact]:
        return {fact.id: fact for fact in self.facts}

    def get(self, fact_id: str, where: str) -> Fact:
        fact = self.by_id.get(fact_id)
        if fact is None:
            raise FactError(
                f"{where}: {fact_id!r} is not a fact of this pack. "
                f"The facts are: {', '.join(sorted(self.by_id))}."
            )
        return fact

    def coerce_all(self, values: dict[str, Any], where: str) -> dict[str, str | date | None]:
        """Every recorded fact validated and converted, unknown ids failing, then the
        default of each unanswered fact that has one."""
        coerced = {key: self.get(key, where).coerce(value, where) for key, value in values.items()}
        for fact in self.facts:
            if fact.default is not None and coerced.get(fact.id) is None:
                coerced[fact.id] = fact.default
        return coerced

    def migrate(self, governance: dict[str, Any]) -> dict[str, Any]:
        """Move pre-D4 fields named by ``was`` into ``domain_facts``.

        Works on a deep copy of the raw governance mapping, so the caller's
        data is untouched. A path is popped from where it was, and an empty
        block left behind is removed.
        """
        governance = copy.deepcopy(governance)
        facts = dict(governance.get("domain_facts") or {})
        moved = False
        for fact in self.facts:
            if not fact.was:
                continue
            *blocks, leaf = fact.was.split(".")
            holder: Any = governance
            for block in blocks:
                holder = holder.get(block) if isinstance(holder, dict) else None
            if isinstance(holder, dict) and leaf in holder:
                value = holder.pop(leaf)
                if fact.id not in facts and value not in (None, ""):
                    facts[fact.id] = value
                moved = True
        emptied = {fact.was.split(".")[0] for fact in self.facts if fact.was and "." in fact.was}
        for block in emptied:
            if governance.get(block) == {}:
                governance.pop(block)
        if moved or facts:
            governance["domain_facts"] = facts
        return governance


def parse_facts(data: object, where: str) -> FactSchema:
    try:
        return FactSchema.model_validate(data)
    except ValidationError as error:
        raise FactError(f"{where} is not valid:\n{error}") from error


@cache
def load_facts(pack_id: str | None = None) -> FactSchema:
    """The facts of a pack, the active pack by default, read once per process."""
    pack_id = pack_id or active_pack_id()
    return parse_facts(read_pack_yaml(FACTS_FILE, pack_id), f"{pack_id}/{FACTS_FILE}")


__all__ = ["FACTS_FILE", "Fact", "FactError", "FactSchema", "Option", "load_facts", "parse_facts"]
