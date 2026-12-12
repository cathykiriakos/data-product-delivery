"""Output contracts for the seven delivery agents.

Each model matches what the deterministic agent returns today for both the
full and the minimal characterization fixtures. A list that is empty for a
sparse intake is an empty list, never a missing field, so no field here is
optional.
"""

from __future__ import annotations

from typing import Any

from pydantic import ConfigDict, Field

from nidata.contracts.base import Contract, Part

# --- shared parts ------------------------------------------------------------


class NamedItem(Part):
    name: str
    description: str


# --- 1. assessment and discovery ---------------------------------------------


class CompletenessBreakdown(Part):
    use_case_name: bool
    description: bool
    source_systems: bool
    source_tables: bool
    source_columns: bool
    target_tables: bool
    functional_requirements: bool
    nonfunctional_requirements: bool
    data_quality_rules: bool
    transformation_rules: bool
    stakeholders: bool


class Gap(Part):
    severity: str
    description: str


class AssessmentDiscoveryOutput(Contract):
    use_case_name: str
    business_objective: str
    completeness_score: float
    completeness_breakdown: CompletenessBreakdown
    bi_platforms: list[str]
    bi_calculated_fields_count: int
    gaps: list[Gap]
    source_systems_count: int
    source_tables_count: int
    functional_requirements_count: int
    nonfunctional_requirements_count: int
    recommendation: str


# --- 2. data architect -------------------------------------------------------


class BronzeTable(Part):
    table_name: str
    columns: list[dict[str, Any]]
    source_system: str


class SilverTable(Part):
    table_name: str
    columns: list[dict[str, Any]]


class PiiStrategy(Part):
    detection: str
    masking: str
    governance: str
    audit: str


class DataArchitectOutput(Contract):
    use_case_name: str
    pattern: str
    bronze_tables: list[BronzeTable]
    silver_tables: list[SilverTable]
    gold_tables: list[str]
    networking: list[NamedItem]
    security: list[NamedItem]
    rbac: list[NamedItem]
    pii_strategy: PiiStrategy
    nfrs: list[NamedItem]


# --- 3. data modeling --------------------------------------------------------


class Relationship(Part):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    from_: str = Field(alias="from")
    to: str
    type: str
    join_key: str


class ConceptualModel(Part):
    entities: list[str]
    relationships: list[Relationship]


class DimensionColumn(Part):
    name: str
    type: str
    nullable: bool
    comment: str


class FactColumn(DimensionColumn):
    is_measure: bool


class Dimension(Part):
    table_name: str
    scd_type: str
    description: str
    columns: list[DimensionColumn]


class Fact(Part):
    table_name: str
    grain: str
    description: str
    partition_column: str
    columns: list[FactColumn]


class GrainDefinition(Part):
    fact_table: str
    grain: str


class DataModelingOutput(Contract):
    conceptual_model: ConceptualModel
    dimensions: list[Dimension]
    facts: list[Fact]
    grain_definitions: list[GrainDefinition]


# --- 4. senior data engineering ----------------------------------------------


class PiiMasking(Part):
    column_name: str
    table_name: str
    pii_type: str
    strategy: str
    masking_sql: str
    access_level: str
    view_sql: str


class LayerTransform(Part):
    pattern: str
    steps: list[str]


class LayerTransforms(Part):
    bronze_to_silver: LayerTransform
    silver_to_gold: LayerTransform
    gold_to_semantic: LayerTransform
    transformation_count: int


class Pipeline(Part):
    name: str
    description: str
    schedule: str
    trigger: str
    source: str
    target: str
    cluster_type: str


class LineageChain(Part):
    source: str
    bronze: str
    silver: str
    gold: str
    type: str


class SemanticView(Part):
    view_name: str
    view_sql: str


class AccuracyMetadata(Part):
    validation_approach: str
    tolerance_percent: float
    automated_checks: bool


class ValidityMetadata(Part):
    schema_validation: str
    business_rule_validation: str
    freshness_check: str


class PipelineTest(Part):
    name: str
    description: str
    sql: str


class SeniorDataEngineeringOutput(Contract):
    pii_masking: list[PiiMasking]
    layer_transforms: LayerTransforms
    pipelines: list[Pipeline]
    lineage_chains: list[LineageChain]
    semantic_views: list[SemanticView]
    accuracy_metadata: AccuracyMetadata
    validity_metadata: ValidityMetadata
    pipeline_tests: list[PipelineTest]


# --- 5. quality engineering --------------------------------------------------


class DqRule(Part):
    rule_name: str
    rule_type: str
    rule_sql: str
    severity: str
    target_column: str


class DdlValidation(Part):
    requirement_id: str
    requirement_text: str
    ddl_coverage: str
    notes: str


class ReconciliationTest(Part):
    test_name: str
    bi_field_name: str
    tolerance: float
    validation_sql: str


class TestCoverageSummary(Part):
    __test__ = False  # not a pytest test class

    data_quality: int
    ddl_etl_validation: int
    bi_reconciliation: int
    pii_masking: int


class QualityEngineeringOutput(Contract):
    total_tests: int
    dq_rule_count: int
    recon_test_count: int
    ddl_validation_count: int
    dq_rules: list[DqRule]
    ddl_validations: list[DdlValidation]
    reconciliation_tests: list[ReconciliationTest]
    pii_columns: list[PiiMasking]
    test_coverage_summary: TestCoverageSummary


# --- 6. BSA ------------------------------------------------------------------


class UserStory(Part):
    title: str
    persona: str
    want: str
    so_that: str
    acceptance_criteria: str
    acceptance_criteria_list: list[str]
    story_points: int
    priority: str


class Feature(Part):
    title: str
    description: str
    user_stories: list[UserStory]


class Epic(Part):
    title: str
    description: str
    business_value: str
    features: list[Feature]


class Spike(Part):
    title: str
    description: str
    timebox: str
    expected_outcome: str


class BsaOutput(Contract):
    epics: list[Epic]
    spikes: list[Spike]


# --- 7. review and summary ---------------------------------------------------


class AlignmentBreakdown(Part):
    requirements_completeness: float
    architecture_coverage: float
    data_model: float
    engineering_design: float
    test_coverage: float
    sdlc_artifacts: float


class ReviewFinding(Part):
    severity: str
    agent: str
    finding: str


class PathStep(Part):
    action: str
    owner: str
    priority: str
    agent: str


class AgentSummary(Part):
    status: str
    key_metric: str


class ReviewSummaryOutput(Contract):
    status: str
    alignment_score: float
    alignment_breakdown: AlignmentBreakdown
    audit_status: str
    audit_findings: list[ReviewFinding]
    path_to_100: list[PathStep]
    executive_summary: str
    agent_summary: dict[str, AgentSummary]


# --- registry ----------------------------------------------------------------

# Agent name, in chain order, to the contract its output must satisfy.
AGENT_CONTRACTS: dict[str, type[Contract]] = {
    "assessment_discovery": AssessmentDiscoveryOutput,
    "data_architect": DataArchitectOutput,
    "data_modeling": DataModelingOutput,
    "senior_data_engineering": SeniorDataEngineeringOutput,
    "quality_engineering": QualityEngineeringOutput,
    "bsa": BsaOutput,
    "review_summary": ReviewSummaryOutput,
}
