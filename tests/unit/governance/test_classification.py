"""Column sensitivity suggestions: what a name matches, and what it must not."""

from __future__ import annotations

import pytest

from delivery.governance import (
    MaskStrategy,
    Sensitivity,
    classify_column,
    disclaimer,
    sensitivity_type,
    sensitivity_types,
)


@pytest.mark.parametrize(
    ("column", "code"),
    [
        ("student_id", "STUDENT_ID"),
        ("netid", "STUDENT_ID"),
        ("NetID", "STUDENT_ID"),
        ("studentId", "STUDENT_ID"),
        ("advisor_student_id", "STUDENT_ID"),
        ("ssn", "GOVERNMENT_ID"),
        ("social_security_number", "GOVERNMENT_ID"),
        ("cumulative_gpa", "EDUCATION_RECORD"),
        ("final_grade", "EDUCATION_RECORD"),
        ("financial_aid_amount", "EDUCATION_RECORD"),
        ("date_of_birth", "DATE_OF_BIRTH"),
        ("dob", "DATE_OF_BIRTH"),
        ("email", "EMAIL"),
        ("email_address", "EMAIL"),
        ("home_address", "ADDRESS"),
        ("zip", "ADDRESS"),
        ("phone", "PHONE"),
        ("mobile_number", "PHONE"),
        ("first_name", "NAME"),
        ("Last Name", "NAME"),
        ("disability_status", "HEALTH"),
        ("ethnicity", "DEMOGRAPHIC"),
        ("pell_eligible", "DEMOGRAPHIC"),
    ],
)
def test_column_name_suggests_a_type(column, code):
    assert classify_column(column).code == code


@pytest.mark.parametrize(
    "column",
    [
        "workbook_name",  # a name, but not a personal one
        "course_code",
        "term_code",
        "belonging_score",
        "credits",
        "upgrade_path",  # contains "grade" inside a longer token
        "president",  # contains "sid"
        "addressable_market",  # contains "address" inside a longer token
        "transaction_id",
        "",
    ],
)
def test_ordinary_column_name_is_not_flagged(column):
    assert classify_column(column) is None


def test_email_address_is_an_email_not_an_address():
    assert classify_column("email_address").code == "EMAIL"


def test_no_banking_types_remain():
    codes = {entry.code for entry in sensitivity_types()}

    assert codes.isdisjoint({"CREDIT_CARD", "BANK_ACCOUNT", "FINANCIAL"})
    assert classify_column("credit_card_number") is None
    assert classify_column("iban") is None


def test_education_records_are_restricted_and_redacted():
    entry = sensitivity_type("EDUCATION_RECORD")

    assert entry.sensitivity is Sensitivity.RESTRICTED
    assert entry.strategy is MaskStrategy.REDACT


def test_every_type_has_a_strategy_a_label_and_phrases():
    for entry in sensitivity_types():
        assert entry.label
        assert entry.phrases
        assert isinstance(entry.strategy, MaskStrategy)


def test_unknown_code_raises():
    with pytest.raises(KeyError):
        sensitivity_type("CREDIT_CARD")


def test_disclaimer_denies_being_a_clearance():
    assert "suggestions" in disclaimer()
    assert "not a determination" in disclaimer()
    assert "has not been cleared" in disclaimer()
