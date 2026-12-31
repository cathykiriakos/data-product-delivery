"""The finance demo: built by the code from its extracts, the same every time."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from delivery import demo
from delivery.contracts.governance import Severity
from delivery.governance import flag_column
from delivery.governance.evaluate import evaluate
from delivery.persistence import InMemoryRepository
from delivery.profiling import profile_file
from delivery.services import quarantine as quarantine_service

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO_DIR = REPO_ROOT / "tests" / "fixtures" / "account_attrition"
TODAY = date(2026, 12, 15)
USE_CASE_ID = "UC-FIN-2026-001"


@pytest.fixture(autouse=True)
def _finance_pack_in_tmp(activate_pack, in_tmp_cwd):
    """The finance pack is active, and artifacts are written relative to the working directory."""
    activate_pack("finance")


@pytest.fixture
def intake():
    return demo.build_intake(DEMO_DIR)


# --- the demo regenerates ------------------------------------------------------------------------


def test_the_committed_intake_and_golden_artifacts_are_what_the_code_generates():
    assert demo.differences(DEMO_DIR) == []


def test_the_demo_refuses_to_build_under_another_pack(activate_pack):
    activate_pack("legal")

    with pytest.raises(demo.WrongPack, match="written for the 'finance' pack.*PACK=finance"):
        demo.build_intake(DEMO_DIR)


def test_one_command_writes_validated_artifacts(tmp_path):
    assert demo.main(["--dir", str(DEMO_DIR), "--output-dir", str(tmp_path / "out")]) == 0

    produced = tmp_path / "out" / USE_CASE_ID
    assert (produced / "validation_report.json").is_file()
    summary = (produced / "delivery_summary.md").read_text(encoding="utf-8")
    assert "cardholder data" in summary  # the finance pack's disclaimer
    assert "FERPA" not in summary and "protective order" not in summary


@pytest.mark.parametrize("platform", ["postgres", "databricks"])
def test_the_demo_runs_on_both_platforms(intake, tmp_path, platform):
    result = demo.generate(intake, tmp_path, platform)

    assert result.completed, result.state.errors


# --- every table and column comes from a file ----------------------------------------------------


def test_no_table_or_column_is_typed_by_hand(intake):
    profiled = {}
    for extract in sorted((DEMO_DIR / "extracts").iterdir()):
        for table in profile_file(extract.name, extract.read_bytes()).tables:
            profiled[table.table_name] = [column.name for column in table.columns]

    assert sorted(profiled) == ["accounts", "customers", "transactions"]
    for table in intake.source_tables:
        columns = [
            column["column_name"]
            for column in intake.source_columns
            if column["table_name"] == table["table_name"]
        ]
        assert columns == profiled[table["table_name"]]


# --- governance under the finance pack -----------------------------------------------------------


def _flag(intake, table, column):
    row = next(
        row
        for row in intake.source_columns
        if (row["table_name"], row["column_name"]) == (table, column)
    )
    return flag_column(row)


def test_the_finance_types_flag_the_account_columns(intake):
    assert _flag(intake, "accounts", "card_number").code == "CARD_NUMBER"
    assert _flag(intake, "accounts", "account_number").code == "ACCOUNT_NUMBER"
    assert _flag(intake, "accounts", "credit_limit").code == "BALANCE"
    assert _flag(intake, "customers", "credit_score").code == "CREDIT_SCORE"
    assert _flag(intake, "customers", "annual_income").code == "INCOME"
    assert _flag(intake, "transactions", "merchant_name").code == "TRANSACTION_DETAIL"
    assert _flag(intake, "customers", "customer_name").code == "NAME"  # a pack phrase
    assert _flag(intake, "customers", "date_of_birth").code == "DATE_OF_BIRTH"  # a shared type
    assert _flag(intake, "accounts", "opening_channel") is None


def test_the_demo_expires_with_its_data_use_agreement(intake):
    assert intake.governance.earliest_expiry() == date(2027, 12, 31)


def test_the_tree_answers_in_the_demo_reach_the_secondary_use_outcome(intake):
    report = evaluate(intake, TODAY)

    assert report.risk_profile.pack == "finance"
    assert report.risk_profile.outcome == "secondary_use"
    assert report.risk_profile.sandbox_expiry_days == 60
    assert report.risk_profile.mask_default["ACCOUNT_NUMBER"] == "REDACT"
    assert report.risk_profile.check_severity["privacy_basis_confirmed"].value == "blocks_promotion"


def test_the_only_thing_blocking_promotion_is_the_undecided_card_number(intake):
    gaps = evaluate(intake, TODAY).gaps
    blocking = [gap for gap in gaps if gap.severity is Severity.BLOCKS_PROMOTION]

    assert [gap.check for gap in blocking] == ["restricted_columns_decided"]
    assert "accounts.card_number" in blocking[0].issue
    assert intake.governance.fact("privacy_confirmed_by") == "Privacy office, T. Moreau"
    assert intake.governance.fact("purpose_of_use") == "internal_analytics"


def test_the_card_number_is_left_out_of_the_design_and_the_rest_is_masked(intake):
    ddl = (DEMO_DIR / "golden" / "ddl_complete.sql").read_text(encoding="utf-8")

    assert '"card_number"' not in ddl
    assert '"account_number"' in ddl and '"credit_score"' in ddl and "masked" in ddl.lower()
    assert '"opening_channel"' in ddl and '"product"' in ddl

    (item,) = quarantine_service.sync(InMemoryRepository(), intake, TODAY)
    assert (item.label, item.sensitivity_type) == ("accounts.card_number", "CARD_NUMBER")
    assert item.resolve_by == date(2026, 12, 29)  # the pack's fourteen days
    assert item.notices[0].recipients == [
        "Jordan Avery <javery@example.com>",
        "Data engineering team",
    ]
