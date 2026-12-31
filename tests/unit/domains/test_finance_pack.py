"""The finance pack: it loads, every outcome is reachable, and the floors hold in every profile."""

from __future__ import annotations

from datetime import date

import pytest

from delivery.contracts import UseCaseIntake
from delivery.domains import load_pack
from delivery.domains.facts import load_facts
from delivery.governance import classification, profile
from delivery.governance.classification import MaskStrategy, flag_column, use_profile
from delivery.governance.evaluate import evaluate
from delivery.governance.policy import load_policy
from delivery.governance.tree import load_tree

TODAY = date(2026, 12, 15)

# One set of answers per outcome of trees/customer_data_risk.yaml.
# Least to most restrictive, which is also the reverse of the order the tree asks them in.
REACHES = {
    "standard": {
        "market_sensitive": "No",
        "feeds_statements": "No",
        "customer_identifiable": "Yes",
        "beyond_servicing": "No",
    },
    "secondary_use": {
        "market_sensitive": "No",
        "feeds_statements": "No",
        "customer_identifiable": "Yes",
        "beyond_servicing": "Yes",
    },
    "financial_reporting": {"market_sensitive": "No", "feeds_statements": "Yes"},
    "market_sensitive_source": {"market_sensitive": "Yes"},
}


@pytest.fixture(autouse=True)
def _finance(activate_pack):
    activate_pack("finance")


def _intake(**facts) -> UseCaseIntake:
    return UseCaseIntake.model_validate(
        {
            "use_case_id": "UC-FIN-T-001",
            "use_case_name": "A finance prototype",
            "source_tables": [{"table_name": "accounts", "schema_name": "core"}],
            "source_columns": [
                {"table_name": "accounts", "column_name": "account_id"},
                {"table_name": "accounts", "column_name": "card_number"},
                {"table_name": "accounts", "column_name": "ssn"},
            ],
            "governance": {
                "owner": {"name": "Jordan Avery", "email": "javery@example.com"},
                "requestor": {"name": "Priya Natarajan"},
                "domain_facts": facts,
            },
        }
    )


# --- the pack loads and is self-consistent --------------------------------------------------


def test_the_finance_pack_loads_and_every_outcome_resolves_under_every_appetite():
    assert load_pack("finance").project_tree == "customer_data_risk"
    assert profile.validate_pack_profiles("finance") == [
        "standard",
        "secondary_use",
        "financial_reporting",
        "market_sensitive_source",
    ]
    assert load_policy()["version"] == 1


def test_every_tree_question_is_a_fact_and_every_other_fact_has_a_section():
    schema, tree = load_facts("finance"), load_tree("customer_data_risk", "finance")

    assert {fact.id for fact in schema.unsectioned()} == set(tree.nodes)
    assert [section.id for section in schema.sections] == [
        "initiative",
        "requester",
        "customer_information",
        "card_data",
        "markets_and_controls",
    ]
    assert "compliance opinion" in schema.intro


def test_every_check_that_reads_a_fact_reads_one_the_pack_declares():
    declared = set(load_facts("finance").by_id)
    for rule in load_policy()["checks"]:
        block = rule.get("check") or {}
        for path in (block.get("path", ""), (block.get("when") or {}).get("path", "")):
            if path.startswith("governance.domain_facts."):
                assert path.removeprefix("governance.domain_facts.") in declared, rule["id"]


@pytest.mark.parametrize(("outcome", "answers"), sorted(REACHES.items()))
def test_each_outcome_is_reached_by_its_answers(outcome, answers):
    resolved = profile.resolve_profile(appetite="balanced", answers=answers)

    assert resolved.outcome == outcome and resolved.complete


def test_unsure_takes_the_careful_branch_at_every_node():
    unsure = {node: "Unsure" for node in load_tree("customer_data_risk", "finance").nodes}

    assert profile.resolve_profile(answers=unsure).outcome == "market_sensitive_source"
    no_markets = {**unsure, "market_sensitive": "No"}
    assert profile.resolve_profile(answers=no_markets).outcome == "financial_reporting"
    no_statements = {**no_markets, "feeds_statements": "No"}
    assert profile.resolve_profile(answers=no_statements).outcome == "secondary_use"


def test_each_outcome_carries_every_setting_of_the_outcomes_below_it():
    """The tree exits at the first risk it meets, so a later risk must never be stricter."""
    rank = {"REMOVE": 5, "REDACT": 4, "LAST4": 3, "YEAR_ONLY": 2, "HASH": 1, "KEEP": 0}
    resolved = [profile.resolve_profile(answers=REACHES[outcome]) for outcome in REACHES]

    for lighter, stricter in zip(resolved, resolved[1:], strict=False):
        where = f"{stricter.outcome} vs {lighter.outcome}"
        for check, severity in lighter.check_severity.items():
            if severity.value == "blocks_promotion":
                assert stricter.check_severity[check].value == "blocks_promotion", (where, check)
        for code, strategy in lighter.mask_default.items():
            assert rank[stricter.mask_default[code]] >= rank[strategy], (where, code)
        for code, allowed in lighter.keep_in_clear_allowed.items():
            assert stricter.keep_in_clear_allowed[code] <= allowed, (where, code)
        assert stricter.quarantine.resolve_within_days <= lighter.quarantine.resolve_within_days
        assert stricter.sandbox_expiry_days <= lighter.sandbox_expiry_days, where


# --- the floors hold in every profile -------------------------------------------------------


@pytest.mark.parametrize("appetite", profile.APPETITES)
@pytest.mark.parametrize("outcome", sorted(REACHES))
def test_a_card_number_and_a_government_identifier_are_removed_in_every_profile(
    appetite, outcome
):
    resolved = profile.resolve_profile(appetite=appetite, answers=REACHES[outcome])

    with use_profile(resolved):
        card = flag_column({"column_name": "card_number"})
        ssn = flag_column({"column_name": "ssn"})
    assert card.strategy is MaskStrategy.REMOVE and card.code == "CARD_NUMBER"
    assert ssn.strategy is MaskStrategy.REMOVE and ssn.code == "GOVERNMENT_ID"
    assert resolved.check_severity["restricted_columns_decided"].value == "blocks_promotion"


def test_the_conservative_appetite_forbids_keeping_a_card_number_in_clear():
    resolved = profile.resolve_profile(appetite="conservative", answers=REACHES["standard"])
    column = {
        "column_name": "card_number",
        "masking_strategy": "KEEP",
        "decision_by": "Jordan Avery",
        "decision_reason": "Needed",
    }

    flag = flag_column(column, resolved)

    assert flag.decided is False and flag.strategy is MaskStrategy.REMOVE
    assert "not allowed under the current risk profile" in flag.problem


def test_the_market_sensitive_outcome_removes_position_data_and_shortens_the_clock():
    resolved = profile.resolve_profile(answers=REACHES["market_sensitive_source"])

    assert resolved.mask_default["POSITION_DATA"] == "REMOVE"
    assert resolved.keep_in_clear_allowed["POSITION_DATA"] is False
    assert resolved.quarantine.resolve_within_days == 7
    assert resolved.check_severity["market_sensitivity_answered"].value == "blocks_promotion"


def test_the_financial_reporting_outcome_makes_the_design_checks_block():
    resolved = profile.resolve_profile(answers=REACHES["financial_reporting"])

    for check in ("controls_owner_named", "quality_rule_present", "primary_keys_defined"):
        assert resolved.check_severity[check].value == "blocks_promotion", check


# --- the checks read the finance facts ------------------------------------------------------


def _blocking(intake: UseCaseIntake) -> set[str]:
    report = evaluate(intake, TODAY)
    return {gap.check for gap in report.gaps if gap.severity.value == "blocks_promotion"}


def test_an_unanswered_finance_intake_blocks_on_customer_card_and_market_questions():
    blocking = _blocking(_intake())

    assert {
        "customer_information_answered",
        "purpose_of_use_recorded",
        "privacy_notice_basis_recorded",
        "card_data_answered",
        "market_sensitivity_answered",
        "restricted_columns_decided",
    } <= blocking
    assert "sponsor_named" not in blocking  # no role recorded, so no sponsor is asked for
    assert "privacy_basis_confirmed" not in blocking  # no basis claimed yet


def test_no_customer_information_means_the_use_and_notice_questions_are_not_asked():
    blocking = _blocking(_intake(contains_customer_information="no"))

    assert not {"purpose_of_use_recorded", "privacy_notice_basis_recorded"} & blocking


def test_an_analyst_without_a_business_sponsor_is_a_blocking_gap_not_a_refusal():
    assert "sponsor_named" in _blocking(_intake(requestor_role="analyst"))
    assert "sponsor_named" not in _blocking(_intake(requestor_role="business_owner"))
    assert "sponsor_named" not in _blocking(
        _intake(requestor_role="analyst", business_sponsor="Jordan Avery")
    )


def test_customer_information_with_no_customer_information_as_the_basis_is_a_conflict():
    conflict = _intake(
        contains_customer_information="yes", privacy_notice_basis="no_customer_information"
    )
    gaps = {gap.check: gap for gap in evaluate(conflict, TODAY).gaps}
    gap = gaps["customer_information_basis_consistent"]

    assert gap.severity.value == "blocks_promotion"
    assert "recorded as no customer information" in gap.issue
    assert "privacy_notice_basis_recorded" not in gaps  # answered, so only the conflict shows

    fine = _intake(
        contains_customer_information="no", privacy_notice_basis="no_customer_information"
    )
    assert "customer_information_basis_consistent" not in _blocking(fine)


def test_a_claimed_basis_needs_a_name_from_the_privacy_office():
    claimed = _intake(contains_customer_information="yes", privacy_notice_basis="covered_by_notice")
    report = evaluate(claimed, TODAY)
    issues = {gap.check: gap.issue for gap in report.gaps}

    assert issues["privacy_basis_confirmed"].startswith("Who in the privacy office confirmed")

    confirmed = _intake(
        contains_customer_information="yes",
        privacy_notice_basis="covered_by_notice",
        privacy_confirmed_by="Privacy office, T. Moreau",
    )
    assert "privacy_basis_confirmed" not in _blocking(confirmed)


def test_card_data_and_market_sensitivity_each_need_a_basis_when_answered_yes():
    without = _intake(card_data_in_scope="yes", material_nonpublic_information="yes")
    issues = {gap.check: gap.issue for gap in evaluate(without, TODAY).gaps}

    assert issues["card_data_answered"].startswith("Who confirmed the card data scope")
    assert issues["market_sensitivity_answered"].startswith("The information barrier")

    answered = _intake(
        card_data_in_scope="yes",
        card_data_reviewed_by="Compliance, L. Okafor",
        material_nonpublic_information="yes",
        information_barrier_reference="Restricted list, 2026-12",
    )
    checks = {gap.check for gap in evaluate(answered, TODAY).gaps}
    assert not {"card_data_answered", "market_sensitivity_answered"} & checks


def test_financial_reporting_and_models_are_advisory_until_an_outcome_says_otherwise():
    report = evaluate(_intake(feeds_financial_reporting="yes", trains_model="yes"), TODAY)
    gaps = {gap.check: gap for gap in report.gaps}

    assert gaps["controls_owner_named"].severity.value == "advisory"
    assert gaps["model_risk_reviewed"].severity.value == "advisory"
    assert "financial_reporting_answered" not in gaps  # answered yes, so only the owner is asked


def test_saying_no_card_data_with_card_looking_columns_is_an_advisory_gap():
    report = evaluate(_intake(card_data_in_scope="no"), TODAY)
    gap = next(gap for gap in report.gaps if gap.check == "card_names_checked")

    assert gap.severity.value == "advisory"
    assert "accounts.card_number" in gap.issue


def test_a_legal_fact_is_refused_under_the_finance_pack():
    with pytest.raises(ValueError, match="'legal_hold' is not a fact of this pack"):
        _intake(legal_hold="yes")


def test_the_disclaimer_names_cardholder_data_and_denies_being_a_clearance():
    text = classification.disclaimer()

    assert "cardholder data" in text and "material nonpublic information" in text
    assert "has not been cleared" in text
    assert "privilege" not in text and "FERPA" not in text
