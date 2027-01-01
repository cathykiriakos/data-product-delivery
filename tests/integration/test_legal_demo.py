"""The legal demo: built by the code from its extracts, the same every time."""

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
DEMO_DIR = REPO_ROOT / "tests" / "fixtures" / "matter_outcomes"
TODAY = date(2026, 12, 15)
USE_CASE_ID = "UC-LEG-2026-001"


@pytest.fixture(autouse=True)
def _legal_pack_in_tmp(activate_pack, in_tmp_cwd):
    """The legal pack is active, and artifacts are written relative to the working directory."""
    activate_pack("legal")


@pytest.fixture
def intake():
    return demo.build_intake(DEMO_DIR)


# --- the demo regenerates ------------------------------------------------------------------------


def test_the_committed_intake_and_golden_artifacts_are_what_the_code_generates():
    assert demo.differences(DEMO_DIR) == []


def test_the_demo_refuses_to_build_under_another_pack(activate_pack):
    activate_pack("education")

    with pytest.raises(demo.WrongPack, match="written for the 'legal' pack.*PACK=legal"):
        demo.build_intake(DEMO_DIR)


def test_the_education_demo_refuses_to_build_under_the_legal_pack():
    with pytest.raises(demo.WrongPack, match="written for the 'education' pack"):
        demo.build_intake()


def test_one_command_writes_validated_artifacts(tmp_path):
    assert demo.main(["--dir", str(DEMO_DIR), "--output-dir", str(tmp_path / "out")]) == 0

    produced = tmp_path / "out" / USE_CASE_ID
    assert (produced / "validation_report.json").is_file()
    summary = (produced / "delivery_summary.md").read_text(encoding="utf-8")
    assert "determination of privilege" in summary  # the legal pack's disclaimer
    assert "FERPA" not in summary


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

    assert sorted(profiled) == ["client_intake", "matters", "time_entries"]
    for table in intake.source_tables:
        columns = [
            column["column_name"]
            for column in intake.source_columns
            if column["table_name"] == table["table_name"]
        ]
        assert columns == profiled[table["table_name"]]


# --- governance under the legal pack -------------------------------------------------------------


def _flag(intake, table, column):
    row = next(
        row
        for row in intake.source_columns
        if (row["table_name"], row["column_name"]) == (table, column)
    )
    return flag_column(row)


def test_the_legal_types_flag_the_matter_columns(intake):
    assert _flag(intake, "time_entries", "work_product_notes").code == "PRIVILEGED_CONTENT"
    assert _flag(intake, "time_entries", "narrative").code == "MATTER_NARRATIVE"
    assert _flag(intake, "matters", "opposing_party").code == "PARTY"
    assert _flag(intake, "matters", "docket_number").code == "MATTER_ID"
    assert _flag(intake, "time_entries", "billing_rate").code == "FINANCIAL_TERMS"
    assert _flag(intake, "matters", "responsible_attorney").code == "NAME"  # a pack phrase
    assert _flag(intake, "client_intake", "tax_id").code == "GOVERNMENT_ID"  # a shared type
    assert _flag(intake, "matters", "practice_area") is None


def test_the_demo_expires_with_its_agreement(intake):
    assert intake.governance.earliest_expiry() == date(2027, 12, 31)


def test_the_tree_answers_in_the_demo_reach_the_privileged_source_outcome(intake):
    report = evaluate(intake, TODAY)

    assert report.risk_profile.pack == "legal"
    assert report.risk_profile.outcome == "privileged_source"
    assert report.risk_profile.quarantine.resolve_within_days == 7
    assert report.risk_profile.keep_in_clear_allowed["PRIVILEGED_CONTENT"] is False
    assert report.risk_profile.mask_default["MATTER_NARRATIVE"] == "REMOVE"


def test_the_only_thing_blocking_promotion_is_the_undecided_tax_identifier(intake):
    gaps = evaluate(intake, TODAY).gaps
    blocking = [gap for gap in gaps if gap.severity is Severity.BLOCKS_PROMOTION]

    assert [gap.check for gap in blocking] == ["restricted_columns_decided"]
    assert "client_intake.tax_id" in blocking[0].issue
    assert intake.governance.fact("privilege_reviewed_by") == (
        "Office of the General Counsel, R. Chen"
    )
    assert intake.governance.fact("client_consent") == "internal_use_only"


def test_privileged_content_and_the_tax_identifier_are_left_out_of_the_design(intake):
    ddl = (DEMO_DIR / "golden" / "ddl_complete.sql").read_text(encoding="utf-8")

    assert '"work_product_notes"' not in ddl and '"narrative"' not in ddl
    assert '"tax_id"' not in ddl
    assert '"matter_description"' in ddl and "masked" in ddl.lower()
    assert '"practice_area"' in ddl

    (item,) = quarantine_service.sync(InMemoryRepository(), intake, TODAY)
    assert (item.label, item.sensitivity_type) == ("client_intake.tax_id", "GOVERNMENT_ID")
    assert item.resolve_by == date(2026, 12, 22)  # the outcome's seven days, not fourteen
    assert item.notices[0].recipients == [
        "Jordan Avery <javery@example.com>",
        "Data engineering team",
    ]
