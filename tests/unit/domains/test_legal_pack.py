"""The legal pack: it loads, every outcome is reachable, and the floors hold in every profile."""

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

# One set of answers per outcome of trees/matter_risk.yaml.
REACHES = {
    "aggregate_only": {"identifiable": "No"},
    "standard": {"identifiable": "Yes", "leaves_firm": "No", "privileged_or_sealed": "No"},
    "external_sharing": {"identifiable": "Yes", "leaves_firm": "Yes"},
    "privileged_source": {
        "identifiable": "Yes",
        "leaves_firm": "No",
        "privileged_or_sealed": "Yes",
    },
}


@pytest.fixture(autouse=True)
def _legal(activate_pack):
    activate_pack("legal")


def _intake(**facts) -> UseCaseIntake:
    return UseCaseIntake.model_validate(
        {
            "use_case_id": "UC-LEG-T-001",
            "use_case_name": "A legal prototype",
            "source_tables": [{"table_name": "matters", "schema_name": "mms"}],
            "source_columns": [
                {"table_name": "matters", "column_name": "matter_id"},
                {"table_name": "matters", "column_name": "work_product_notes"},
                {"table_name": "matters", "column_name": "tax_id"},
            ],
            "governance": {
                "owner": {"name": "Jordan Avery", "email": "javery@example.com"},
                "requestor": {"name": "Priya Natarajan"},
                "domain_facts": facts,
            },
        }
    )


# --- the pack loads and is self-consistent --------------------------------------------------


def test_the_legal_pack_loads_and_every_outcome_resolves_under_every_appetite():
    assert load_pack("legal").project_tree == "matter_risk"
    assert profile.validate_pack_profiles("legal") == [
        "aggregate_only",
        "standard",
        "external_sharing",
        "privileged_source",
    ]
    assert load_policy()["version"] == 1


def test_every_tree_question_is_a_fact_and_every_other_fact_has_a_section():
    schema, tree = load_facts("legal"), load_tree("matter_risk", "legal")

    assert {fact.id for fact in schema.unsectioned()} == set(tree.nodes)
    assert [section.id for section in schema.sections] == [
        "engagement",
        "requester",
        "privilege",
        "orders_and_holds",
    ]
    assert "privilege" in schema.intro


def test_every_check_that_reads_a_fact_reads_one_the_pack_declares():
    declared = set(load_facts("legal").by_id)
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
    unsure = {node: "Unsure" for node in load_tree("matter_risk", "legal").nodes}

    assert profile.resolve_profile(answers=unsure).outcome == "external_sharing"
    inside = {**unsure, "leaves_firm": "No"}
    assert profile.resolve_profile(answers=inside).outcome == "privileged_source"


# --- the floors hold in every profile -------------------------------------------------------


@pytest.mark.parametrize("appetite", profile.APPETITES)
@pytest.mark.parametrize("outcome", sorted(REACHES))
def test_work_product_and_a_tax_identifier_are_removed_in_every_profile(appetite, outcome):
    resolved = profile.resolve_profile(appetite=appetite, answers=REACHES[outcome])

    with use_profile(resolved):
        work_product = flag_column({"column_name": "work_product_notes"})
        tax_id = flag_column({"column_name": "tax_id"})
    assert work_product.strategy is MaskStrategy.REMOVE
    assert work_product.code == "PRIVILEGED_CONTENT"
    assert tax_id.strategy is MaskStrategy.REMOVE and tax_id.code == "GOVERNMENT_ID"
    assert resolved.check_severity["restricted_columns_decided"].value == "blocks_promotion"


def test_the_privileged_source_outcome_forbids_keeping_privileged_content_in_clear():
    resolved = profile.resolve_profile(answers=REACHES["privileged_source"])
    column = {
        "column_name": "work_product_notes",
        "masking_strategy": "KEEP",
        "decision_by": "Jordan Avery",
        "decision_reason": "Needed",
    }

    flag = flag_column(column, resolved)

    assert flag.decided is False and flag.strategy is MaskStrategy.REMOVE
    assert "not allowed under the current risk profile" in flag.problem


# --- the checks read the legal facts --------------------------------------------------------


def _blocking(intake: UseCaseIntake) -> set[str]:
    report = evaluate(intake, TODAY)
    return {gap.check for gap in report.gaps if gap.severity.value == "blocks_promotion"}


def test_an_unanswered_legal_intake_blocks_on_privilege_confidentiality_and_orders():
    blocking = _blocking(_intake())

    assert {
        "privilege_answered",
        "client_confidentiality_addressed",
        "protective_order_answered",
        "restricted_columns_decided",
    } <= blocking
    assert "supervisor_named" not in blocking  # no role recorded, so no supervisor is asked for


def test_a_paralegal_without_a_supervising_attorney_is_a_blocking_gap_not_a_refusal():
    intake = _intake(requestor_role="paralegal")

    assert "supervisor_named" in _blocking(intake)
    assert "supervisor_named" not in _blocking(_intake(requestor_role="partner"))
    assert "supervisor_named" not in _blocking(
        _intake(requestor_role="paralegal", supervising_attorney="Jordan Avery")
    )


def test_a_yes_on_privilege_needs_a_reviewer_and_a_held_source_needs_records_told():
    without = _intake(contains_privileged_material="yes", legal_hold="yes")
    report = evaluate(without, TODAY)
    issues = {gap.check: gap.issue for gap in report.gaps}

    assert "privilege_reviewed_by" not in issues
    assert issues["privilege_answered"].startswith("Who reviewed the privileged material")
    assert issues["records_manager_informed"].startswith("A source is under a legal hold")

    answered = _intake(
        contains_privileged_material="yes",
        privilege_reviewed_by="Office of the General Counsel, R. Chen",
        legal_hold="yes",
        records_manager_informed="Records management, D. Hassan",
    )
    checks = {gap.check for gap in evaluate(answered, TODAY).gaps}
    assert not {"privilege_answered", "records_manager_informed"} & checks


def test_data_that_leaves_the_firm_cannot_rest_on_internal_use_only():
    conflict = _intake(leaves_firm="Yes", client_consent="internal_use_only")
    gaps = {gap.check: gap for gap in evaluate(conflict, TODAY).gaps}
    gap = gaps["external_sharing_has_a_client_basis"]

    assert gap.severity.value == "blocks_promotion"
    assert "recorded as internal use only" in gap.issue
    assert "client_confidentiality_addressed" not in gaps  # answered, so only the conflict shows

    unsure_where = _intake(leaves_firm="Unsure", client_consent="internal_use_only")
    assert "external_sharing_has_a_client_basis" in _blocking(unsure_where)

    inside = _intake(leaves_firm="No", client_consent="internal_use_only")
    assert "external_sharing_has_a_client_basis" not in _blocking(inside)

    covered = _intake(leaves_firm="Yes", client_consent="covered_by_engagement_terms")
    assert "external_sharing_has_a_client_basis" not in _blocking(covered)


def test_saying_no_privilege_with_privileged_looking_columns_is_an_advisory_gap():
    report = evaluate(_intake(contains_privileged_material="no"), TODAY)
    gap = next(gap for gap in report.gaps if gap.check == "privileged_names_checked")

    assert gap.severity.value == "advisory"
    assert "matters.work_product_notes" in gap.issue


def test_an_education_fact_is_refused_under_the_legal_pack():
    with pytest.raises(ValueError, match="'irb_protocol' is not a fact of this pack"):
        _intake(irb_protocol="IRB24-0917")


def test_the_disclaimer_names_privilege_and_denies_being_a_clearance():
    text = classification.disclaimer()

    assert "privilege" in text and "has not been cleared" in text and "not a determination" in text
