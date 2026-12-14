"""Column sensitivity types: the one definition artifacts and intake both read.

A match here is a suggestion made from a column name. It is not a finding that
a column holds an education record or personal data, and the absence of a match
is not a clearance. Generated documents say so in the same words.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

DISCLAIMER = (
    "Sensitivity flags are suggestions based on column names. They are not a determination "
    "under FERPA or any other rule, and a column without a flag has not been cleared. "
    "Confirm the classification of each source with the data owner and the privacy office."
)


class Sensitivity(StrEnum):
    RESTRICTED = "RESTRICTED"
    CONFIDENTIAL = "CONFIDENTIAL"


class MaskStrategy(StrEnum):
    HASH = "HASH"  # one-way hash, still joinable
    REDACT = "REDACT"  # replaced with a fixed marker
    YEAR_ONLY = "YEAR_ONLY"  # a date reduced to its year
    LAST4 = "LAST4"  # all but the last four characters hidden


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
        MaskStrategy.HASH,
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


def sensitivity_type(code: str) -> SensitivityType:
    """Look a type up by its code. Raises KeyError for an unknown code."""
    return _BY_CODE[code]
