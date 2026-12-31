"""The check kinds a policy file can declare without Python.

A primitive is a kind, the field path it reads, an optional ``when``
condition, and the wording of each issue it can raise. The policy file
supplies all of that; this module supplies only the comparison. Wording is a
``str.format`` template. Every template may use ``{intake}``; the others each
primitive offers are listed on it.

A primitive is validated twice when the policy loads: its own fields by
Pydantic, with unknown keys rejected, and each path against the intake
contract, so a typo fails at start-up with the check and the path named.
"""

from __future__ import annotations

import re
from datetime import date
from enum import Enum
from typing import Any, ClassVar, Literal, get_args, get_origin

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from delivery.contracts.governance import Person
from delivery.contracts.intake import UseCaseIntake
from delivery.governance.checks.paths import (
    PathError,
    is_list_path,
    is_missing,
    plain,
    resolve,
    resolve_one,
    strip_optional,
    validate_path,
)
from delivery.governance.classification import (
    ColumnFlag,
    Sensitivity,
    flag_column,
    sensitivity_types,
)
from delivery.pipeline.intake_rows import columns_of, table_name


class PrimitiveError(ValueError):
    """A check block in the policy file does not describe a valid primitive."""


def flags_of(intake: UseCaseIntake) -> list[tuple[str, ColumnFlag]]:
    """Every flagged source column as (table name, flag)."""
    use_case = intake.model_dump()
    return [
        (table_name(table), flag)
        for table in use_case["source_tables"]
        for column in columns_of(use_case, table)
        if (flag := flag_column(column)) is not None
    ]


class When(BaseModel):
    """A condition on one plain field: the check runs only when it holds."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    path: str
    equals: Any = None
    one_of: list[Any] | None = Field(default=None, alias="in")

    @model_validator(mode="after")
    def _one_comparison(self) -> When:
        if (self.equals is None) == (self.one_of is None):
            raise ValueError("`when` needs exactly one of `equals` or `in`")
        if is_list_path(self.path):
            raise ValueError("`when.path` must be a plain path, not one with '[]'")
        return self

    def comparisons(self) -> list[Any]:
        return [self.equals] if self.one_of is None else list(self.one_of)

    def check_contract(self, model: type[BaseModel]) -> None:
        """The path exists, and each compared value is one the field can hold."""
        raw = validate_path(model, self.path)
        annotation = strip_optional(raw)
        allowed: list[Any] | None = None
        if isinstance(annotation, type) and issubclass(annotation, Enum):
            allowed = [member.value for member in annotation]
        elif get_origin(annotation) is Literal:  # a choice fact
            allowed = list(get_args(annotation))
        if allowed is not None:
            if annotation is not raw:  # the field may be unanswered, so null is a fair comparison
                allowed.append(None)
            wrong = [value for value in self.comparisons() if value not in allowed]
            if wrong:
                raise PathError(
                    f"`when` on {self.path!r} compares with {wrong!r}, which the field "
                    f"can never hold. Allowed: {', '.join(map(str, allowed))}."
                )

    def value(self, intake: UseCaseIntake) -> Any:
        return plain(resolve_one(intake, self.path))

    def holds(self, intake: UseCaseIntake) -> bool:
        value = self.value(intake)
        if self.one_of is not None:
            return value in self.one_of
        return value == self.equals


class Primitive(BaseModel):
    """What every kind shares. Subclasses set ``kind`` and implement ``issues``."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    kind: str
    when: When | None = None

    # Template names a subclass adds to ``intake``, ``condition`` and ``condition_label``.
    offers: ClassVar[tuple[str, ...]] = ()

    def paths(self) -> list[str]:
        """Every path this primitive reads, for validation against the contract."""
        return [self.when.path] if self.when else []

    def check_contract(self, model: type[BaseModel]) -> None:
        for path in self.paths():
            validate_path(model, path)
        if self.when is not None:
            self.when.check_contract(model)

    def __call__(self, intake: UseCaseIntake, today: date) -> list[str]:
        context: dict[str, Any] = {"intake": intake}
        if self.when is not None:
            if not self.when.holds(intake):
                return []
            condition = self.when.value(intake)
            context["condition"] = condition
            context["condition_label"] = str(condition).replace("_", " ")
        return self.issues(intake, today, context)

    def issues(self, intake: UseCaseIntake, today: date, context: dict[str, Any]) -> list[str]:
        raise NotImplementedError

    @staticmethod
    def say(template: str, context: dict[str, Any], **extra: Any) -> str:
        return template.format(**context, **extra)


def _plain_path(path: str, field: str) -> str:
    if is_list_path(path):
        raise ValueError(f"`{field}` must be a plain path, not one with '[]'")
    return path


class FactAnswered(Primitive):
    """A field has a value. ``missing`` is said when it has none, ``unsure`` when
    the recorded answer is ``unsure``. Give one or both."""

    kind: Literal["fact_answered"]
    path: str
    missing: str | None = None
    unsure: str | None = None

    offers = ("value",)

    @model_validator(mode="after")
    def _something_to_say(self) -> FactAnswered:
        _plain_path(self.path, "path")
        if self.missing is None and self.unsure is None:
            raise ValueError("fact_answered needs `missing`, `unsure` or both")
        return self

    def paths(self) -> list[str]:
        return [*super().paths(), self.path]

    def issues(self, intake: UseCaseIntake, today: date, context: dict[str, Any]) -> list[str]:
        value = resolve_one(intake, self.path)
        if is_missing(value):
            return [self.say(self.missing, context, value=value)] if self.missing else []
        if plain(value) == "unsure" and self.unsure:
            return [self.say(self.unsure, context, value=value)]
        return []


class Requirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    missing: str

    @model_validator(mode="after")
    def _plain(self) -> Requirement:
        _plain_path(self.path, "requires[].path")
        return self


class FactAnsweredWithBasis(Primitive):
    """A yes, no or unsure question. ``unsure`` is said for an unsure answer. A
    yes needs every field in ``requires`` recorded; each missing one is said."""

    kind: Literal["fact_answered_with_basis"]
    path: str
    unsure: str
    requires: list[Requirement] = Field(min_length=1)

    @model_validator(mode="after")
    def _plain(self) -> FactAnsweredWithBasis:
        _plain_path(self.path, "path")
        return self

    def paths(self) -> list[str]:
        return [*super().paths(), self.path, *(r.path for r in self.requires)]

    def issues(self, intake: UseCaseIntake, today: date, context: dict[str, Any]) -> list[str]:
        answer = plain(resolve_one(intake, self.path))
        if answer == "unsure":
            return [self.say(self.unsure, context)]
        if answer != "yes":
            return []
        return [
            self.say(requirement.missing, context)
            for requirement in self.requires
            if is_missing(resolve_one(intake, requirement.path))
        ]


class DateNotPassed(Primitive):
    """A date field is today or later. ``passed`` is said when it is earlier.
    ``missing``, if given, is said when the field is empty. The path may step
    into a list, in which case each element is checked and offered as ``item``."""

    kind: Literal["date_not_passed"]
    path: str
    passed: str
    missing: str | None = None

    offers = ("item", "value", "date")

    def paths(self) -> list[str]:
        return [*super().paths(), self.path]

    def check_contract(self, model: type[BaseModel]) -> None:
        super().check_contract(model)
        if strip_optional(validate_path(model, self.path)) is not date:
            raise PathError(f"{self.path!r} is not a date field")

    def issues(self, intake: UseCaseIntake, today: date, context: dict[str, Any]) -> list[str]:
        found = []
        for item, value in resolve(intake, self.path):
            if value is None:
                if self.missing:
                    found.append(self.say(self.missing, context, item=item, value=None, date=""))
            elif value < today:
                found.append(
                    self.say(self.passed, context, item=item, value=value, date=value.isoformat())
                )
        return found


class PersonNamed(Primitive):
    """A free-text field names somebody. ``missing`` is said when it is blank."""

    kind: Literal["person_named"]
    path: str
    missing: str

    @model_validator(mode="after")
    def _plain(self) -> PersonNamed:
        _plain_path(self.path, "path")
        return self

    def paths(self) -> list[str]:
        return [*super().paths(), self.path]

    def issues(self, intake: UseCaseIntake, today: date, context: dict[str, Any]) -> list[str]:
        if is_missing(resolve_one(intake, self.path)):
            return [self.say(self.missing, context)]
        return []


# A local part that names a team or a shared mailbox, not a person.
_GROUP_MAILBOX = re.compile(
    r"(^|[-_.])(team|office|admin|group|dept|department|list|help|info|support|data|noreply)"
    r"($|[-_.])"
)


class NamedIndividualNotGroup(Primitive):
    """A person field names one individual. ``missing`` is said when nobody is
    named, ``group`` when the person is marked as a group or the address is a
    shared mailbox. ``{value}`` is the person."""

    kind: Literal["named_individual_not_group"]
    path: str
    missing: str
    group: str

    offers = ("value",)

    @model_validator(mode="after")
    def _plain(self) -> NamedIndividualNotGroup:
        _plain_path(self.path, "path")
        return self

    def paths(self) -> list[str]:
        return [*super().paths(), self.path]

    def check_contract(self, model: type[BaseModel]) -> None:
        super().check_contract(model)
        if strip_optional(validate_path(model, self.path)) is not Person:
            raise PathError(f"{self.path!r} is not a person field")

    def issues(self, intake: UseCaseIntake, today: date, context: dict[str, Any]) -> list[str]:
        person: Person | None = resolve_one(intake, self.path)
        if person is None:
            return [self.say(self.missing, context, value=None)]
        local_part = person.email.split("@")[0].lower()
        if person.is_group or _GROUP_MAILBOX.search(local_part):
            return [self.say(self.group, context, value=person)]
        return []


class ColumnDecisionsComplete(Primitive):
    """Flagged source columns carry a decision. ``scope: restricted`` reports
    each restricted column with no accepted decision; ``scope: not_restricted``
    reports each other flagged column whose stated decision was not accepted.
    ``action_labels`` names the default applied per masking strategy, with
    ``default`` for the rest."""

    kind: Literal["column_decisions_complete"]
    scope: Literal["restricted", "not_restricted"]
    message: str
    action_labels: dict[str, str] = Field(default_factory=dict)

    offers = ("table", "column", "action", "problem", "problem_note")

    def issues(self, intake: UseCaseIntake, today: date, context: dict[str, Any]) -> list[str]:
        found = []
        for table, flag in flags_of(intake):
            restricted = flag.sensitivity is Sensitivity.RESTRICTED
            if self.scope == "restricted":
                reportable = restricted and not flag.decided
            else:
                reportable = bool(flag.problem) and not restricted
            if not reportable:
                continue
            action = self.action_labels.get(
                flag.strategy.value, self.action_labels.get("default", "")
            )
            found.append(
                self.say(
                    self.message,
                    context,
                    table=table,
                    column=flag.column_name,
                    action=action,
                    problem=flag.problem or "",
                    problem_note=f" {flag.problem}" if flag.problem else "",
                )
            )
        return found


class ColumnsConsistentWithFact(Primitive):
    """No flagged column has one of ``codes`` as its sensitivity type. Use with
    ``when`` on the fact the columns would contradict. ``{columns}`` lists up to
    five of them."""

    kind: Literal["columns_consistent_with_fact"]
    codes: list[str] = Field(min_length=1)
    message: str

    offers = ("columns", "count")

    def check_contract(self, model: type[BaseModel]) -> None:
        super().check_contract(model)
        known = {entry.code for entry in sensitivity_types()}
        unknown = [code for code in self.codes if code not in known]
        if unknown:
            raise PathError(
                f"codes {unknown!r} are not sensitivity types of the active pack. "
                f"Known: {', '.join(sorted(known))}."
            )

    def issues(self, intake: UseCaseIntake, today: date, context: dict[str, Any]) -> list[str]:
        suggested = sorted(
            f"{table}.{flag.column_name}"
            for table, flag in flags_of(intake)
            if flag.code in set(self.codes)
        )
        if not suggested:
            return []
        shown = ", ".join(suggested[:5]) + (" and others" if len(suggested) > 5 else "")
        return [self.say(self.message, context, columns=shown, count=len(suggested))]


class FactOneOf(Primitive):
    """A recorded answer is one of ``in``. ``otherwise`` is said for any other
    answer. A missing or unsure answer is left to ``fact_answered``; use ``when``
    to make the acceptable answers depend on another fact."""

    kind: Literal["fact_one_of"]
    path: str
    one_of: list[Any] = Field(alias="in", min_length=1)
    otherwise: str

    offers = ("value", "value_label")

    @model_validator(mode="after")
    def _plain(self) -> FactOneOf:
        _plain_path(self.path, "path")
        return self

    def paths(self) -> list[str]:
        return [*super().paths(), self.path]

    def check_contract(self, model: type[BaseModel]) -> None:
        super().check_contract(model)
        When(path=self.path, one_of=self.one_of).check_contract(model)

    def issues(self, intake: UseCaseIntake, today: date, context: dict[str, Any]) -> list[str]:
        value = plain(resolve_one(intake, self.path))
        if is_missing(value) or value == "unsure" or value in self.one_of:
            return []
        label = str(value).replace("_", " ")
        return [self.say(self.otherwise, context, value=value, value_label=label)]


class ListNonempty(Primitive):
    """A list field has at least one entry. ``missing`` is said when it is empty."""

    kind: Literal["list_nonempty"]
    path: str
    missing: str

    @model_validator(mode="after")
    def _plain(self) -> ListNonempty:
        _plain_path(self.path, "path")
        return self

    def paths(self) -> list[str]:
        return [*super().paths(), self.path]

    def check_contract(self, model: type[BaseModel]) -> None:
        super().check_contract(model)
        annotation = strip_optional(validate_path(model, self.path))
        if getattr(annotation, "__origin__", None) is not list:
            raise PathError(f"{self.path!r} is not a list field")

    def issues(self, intake: UseCaseIntake, today: date, context: dict[str, Any]) -> list[str]:
        if is_missing(resolve_one(intake, self.path)):
            return [self.say(self.missing, context)]
        return []


KINDS: dict[str, type[Primitive]] = {
    "fact_answered": FactAnswered,
    "fact_answered_with_basis": FactAnsweredWithBasis,
    "date_not_passed": DateNotPassed,
    "person_named": PersonNamed,
    "named_individual_not_group": NamedIndividualNotGroup,
    "column_decisions_complete": ColumnDecisionsComplete,
    "columns_consistent_with_fact": ColumnsConsistentWithFact,
    "list_nonempty": ListNonempty,
    "fact_one_of": FactOneOf,
}


def build(block: Any, model: type[BaseModel] = UseCaseIntake) -> Primitive:
    """A primitive from a policy ``check`` block, validated against ``model``."""
    if not isinstance(block, dict):
        raise PrimitiveError("`check` must be a mapping with a `kind`")
    kind = block.get("kind")
    if not isinstance(kind, str) or kind not in KINDS:
        raise PrimitiveError(f"unknown check kind {kind!r}. Kinds: {', '.join(sorted(KINDS))}")
    try:
        primitive = KINDS[kind].model_validate(block)
    except ValidationError as error:
        raise PrimitiveError(f"the {kind} block is not valid:\n{error}") from error
    try:
        primitive.check_contract(model)
    except PathError as error:
        raise PrimitiveError(str(error)) from error
    return primitive
