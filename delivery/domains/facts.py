"""The domain facts a pack declares in ``facts.yaml``.

A fact is a question the wizard asks beyond the core governance block. Its
answer is recorded on the intake as ``governance.domain_facts[id]`` and read
by the checks in the pack's policy. The schema here says which ids exist,
what kind of value each holds, and which intake field a fact replaced before
D4 (``was``), so that a stored intake written then still loads. It also says
how the wizard asks them: the sections, in order, and the step each section
sits on. A fact with no section is a question of the pack's decision tree,
which the wizard asks as the tree is walked (D5).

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

# Which step of the wizard a section is asked on. The project and people steps
# hold the core governance fields every domain records; a pack may add a few
# questions to each. Everything else is asked on the domain step.
Placement = Literal["project", "people", "domain"]


class FactError(PackError):
    """A fact id the pack does not declare, or a value its kind cannot hold."""


class Option(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str = Field(min_length=1)
    label: str = Field(min_length=1)


class Section(BaseModel):
    """A group of facts the wizard asks together, in the order declared."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    title: str = ""
    intro: str = ""
    placement: Placement = "domain"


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
    section: str | None = Field(
        default=None,
        description=(
            "The section the wizard asks this fact in. A fact with no section is a question "
            "of the pack's decision tree, asked as the tree is walked."
        ),
    )
    expiry: bool = Field(
        default=False,
        description=(
            "A date on which an authority the project relies on lapses: an ethics approval, "
            "a court order, a licence. The earliest such date, with the expiry of each "
            "agreement, is the use case's `expires_on`. Only a date fact may set this."
        ),
    )

    @model_validator(mode="after")
    def _options_match_the_kind(self) -> Fact:
        if self.expiry and self.kind != "date":
            raise ValueError(f"fact {self.id!r} is {self.kind} and marked as an expiry")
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
    intro: str = Field(
        default="", description="Shown at the top of the domain step, before the questions."
    )
    sections: list[Section] = Field(default_factory=list)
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
        section_ids = [section.id for section in self.sections]
        if len(set(section_ids)) != len(section_ids):
            raise ValueError("section ids repeat")
        for fact in self.facts:
            if fact.section is not None and fact.section not in section_ids:
                raise ValueError(f"fact {fact.id!r} names a section that is not declared")
        return self

    @property
    def by_id(self) -> dict[str, Fact]:
        return {fact.id: fact for fact in self.facts}

    def facts_in(self, section_id: str) -> list[Fact]:
        """The facts of one section, in the order declared."""
        return [fact for fact in self.facts if fact.section == section_id]

    def sections_for(self, placement: Placement) -> list[Section]:
        """The sections asked on one step of the wizard, in the order declared."""
        return [section for section in self.sections if section.placement == placement]

    def unsectioned(self) -> list[Fact]:
        """The facts no section asks: the questions of the decision tree."""
        return [fact for fact in self.facts if fact.section is None]

    def expiry_facts(self) -> list[Fact]:
        """The date facts on which an authority of the project lapses."""
        return [fact for fact in self.facts if fact.expiry]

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


__all__ = [
    "FACTS_FILE",
    "Fact",
    "FactError",
    "FactSchema",
    "Option",
    "Placement",
    "Section",
    "load_facts",
    "parse_facts",
]
