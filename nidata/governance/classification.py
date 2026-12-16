"""Column sensitivity types: the one definition artifacts and intake both read.

A match here is a suggestion made from a column name. It is not a finding that
a column holds an education record or personal data, and the absence of a match
is not a clearance. Generated documents say so in the same words.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

DISCLAIMER = (
    "Sensitivity flags are suggestions based on column names. They are not a determination "
    "under FERPA or any other rule, and a column without a flag has not been cleared. "
    "Masking a column lowers risk and does not make the data de-identified. "
    "Confirm the classification of each source with the office that manages it and the "
    "privacy office."
)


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


# Order matters: the first type with a matching phrase wins, so the more
# specific types come first ("email_address" is an email, not an address).
SENSITIVITY_TYPES: tuple[SensitivityType, ...] = (
    SensitivityType(
        "GOVERNMENT_ID",
        "Government identifier",
        Sensitivity.RESTRICTED,
        MaskStrategy.REMOVE,
        _phrases("ssn", "social_security", "tax_id", "tin", "itin", "passport", "visa_number"),
    ),
    SensitivityType(
        "STUDENT_ID",
        "Student or campus identifier",
        Sensitivity.CONFIDENTIAL,
        MaskStrategy.HASH,
        _phrases(
            "student_id",
            "student_number",
            "netid",
            "net_id",
            "campus_id",
            "emplid",
            "banner_id",
            "ucid",
            "applicant_id",
        ),
    ),
    SensitivityType(
        "EDUCATION_RECORD",
        "Likely education record",
        Sensitivity.RESTRICTED,
        MaskStrategy.REDACT,
        _phrases(
            "grade",
            "gpa",
            "transcript",
            "academic_standing",
            "academic_status",
            "probation",
            "disciplinary",
            "conduct",
            "financial_aid",
            "fafsa",
            "efc",
            "tuition_balance",
            "account_balance",
            "test_score",
            "sat",
            "act_score",
            "gre",
        ),
    ),
    SensitivityType(
        "HEALTH",
        "Health or disability information",
        Sensitivity.RESTRICTED,
        MaskStrategy.REDACT,
        _phrases(
            "diagnosis", "medical", "health", "prescription", "disability", "accommodation"
        ),
    ),
    SensitivityType(
        "DATE_OF_BIRTH",
        "Date of birth",
        Sensitivity.CONFIDENTIAL,
        MaskStrategy.YEAR_ONLY,
        _phrases("dob", "date_of_birth", "birth_date", "birthdate"),
    ),
    SensitivityType(
        "EMAIL",
        "Email address",
        Sensitivity.CONFIDENTIAL,
        MaskStrategy.HASH,
        _phrases("email", "e_mail"),
    ),
    SensitivityType(
        "PHONE",
        "Phone number",
        Sensitivity.CONFIDENTIAL,
        MaskStrategy.LAST4,
        _phrases("phone", "telephone", "mobile", "cell"),
    ),
    SensitivityType(
        "NAME",
        "Personal name",
        Sensitivity.CONFIDENTIAL,
        MaskStrategy.HASH,
        _phrases(
            "first_name",
            "last_name",
            "middle_name",
            "full_name",
            "preferred_name",
            "student_name",
            "fname",
            "lname",
            "surname",
        ),
    ),
    SensitivityType(
        "ADDRESS",
        "Postal address",
        Sensitivity.CONFIDENTIAL,
        MaskStrategy.REDACT,
        _phrases("address", "addr", "street", "zip", "zipcode", "postal"),
    ),
    SensitivityType(
        "DEMOGRAPHIC",
        "Demographic attribute",
        Sensitivity.CONFIDENTIAL,
        MaskStrategy.REDACT,
        _phrases(
            "race",
            "ethnicity",
            "gender",
            "sex",
            "citizenship",
            "visa_status",
            "first_generation",
            "pell",
            "veteran",
        ),
    ),
)

_BY_CODE = {entry.code: entry for entry in SENSITIVITY_TYPES}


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
    for entry in SENSITIVITY_TYPES:
        if any(_contains(tokens, phrase) for phrase in entry.phrases):
            return entry
    return None


def suggested_type(column: dict[str, Any]) -> SensitivityType | None:
    """The type suggested for an intake column row: by its name, then by its values.

    ``profiled_type`` is set when a file was profiled and the values of a
    column matched a sensitive pattern its name did not give away.
    """
    by_name = classify_column(str(column.get("column_name") or ""))
    if by_name is not None:
        return by_name
    return _BY_CODE.get(str(column.get("profiled_type") or "").strip().upper())


def sensitivity_type(code: str) -> SensitivityType:
    """Look a type up by its code. Raises KeyError for an unknown code."""
    return _BY_CODE[code]


# --- one column, with the decision recorded for it ------------------------------

OWNER_MARKED = "OWNER_MARKED"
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


def flag_column(column: dict[str, Any]) -> ColumnFlag | None:
    """The flag for one intake column row, or None when it is not sensitive.

    The name, or the profiled values, give a suggestion. Four keys on the row record a decision:

    - ``sensitivity``: ``RESTRICTED`` or ``CONFIDENTIAL`` marks the column
      whatever its name says. ``NOT_SENSITIVE`` removes a suggestion.
    - ``masking_strategy``: one of the ``MaskStrategy`` values.
    - ``decision_by`` and ``decision_reason``: who decided and why. Both are
      needed to keep a column in clear, and to mark a column not sensitive
      when its name suggests a restricted type.

    Until a decision is recorded the design fails closed. A column flagged
    from its name gets the default masking for its type. A column the owner
    marked restricted, and any government identifier, is left out.
    """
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
    elif code == "GOVERNMENT_ID" and chosen in _UNSAFE_FOR_GOVERNMENT_ID:
        problem = (
            "A government identifier cannot be hashed or shortened. "
            "Remove it, redact it, or keep it with a named decision."
        )
    decided = chosen is not None and not problem

    if decided:
        strategy = chosen
    elif marked is Sensitivity.RESTRICTED:
        strategy = MaskStrategy.REMOVE
    else:
        strategy = suggestion.strategy if suggestion else MaskStrategy.REDACT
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


def is_removed(column: dict[str, Any]) -> bool:
    """True when the design leaves this column out."""
    flag = flag_column(column)
    return flag is not None and flag.strategy is MaskStrategy.REMOVE
