"""
NiData UI Guides and Tooltips Module
Provides interactive tooltips and step-by-step guides for the intake form.
"""

import streamlit as st
from typing import Dict, Any, Optional, Callable, List
from dataclasses import dataclass, field


@dataclass
class FieldTooltip:
    """Definition for a field tooltip."""
    title: str
    description: str
    examples: List[str] = field(default_factory=list)
    best_practices: List[str] = field(default_factory=list)
    warning: Optional[str] = None
    is_mandatory: bool = False
    link: Optional[str] = None


@dataclass
class StepGuide:
    """Definition for a step guide."""
    step_number: int
    title: str
    description: str
    tips: List[str] = field(default_factory=list)
    mandatory_items: List[str] = field(default_factory=list)
    warning: Optional[str] = None
    next_step_preview: Optional[str] = None
    estimated_time: str = "5-10 minutes"


# =============================================================================
# FIELD TOOLTIPS DEFINITIONS
# =============================================================================

FIELD_TOOLTIPS: Dict[str, FieldTooltip] = {
    # Basic Information Fields
    'use_case_name': FieldTooltip(
        title='Use Case Name',
        description='A clear, descriptive name that identifies this data ingestion initiative.',
        examples=[
            'Customer 360 Data Integration',
            'Sales Pipeline Analytics Feed',
            'Credit Risk Scoring Data Lake'
        ],
        best_practices=[
            'Use business-friendly terminology',
            'Include the data domain or subject area',
            'Keep it concise but descriptive (10-100 characters)',
            'Avoid acronyms unless widely understood'
        ],
        is_mandatory=True
    ),

    'business_domain': FieldTooltip(
        title='Business Domain',
        description='The primary business area or function this use case serves.',
        examples=[
            'Corporate Banking',
            'Retail Banking',
            'Credit & Risk',
            'Finance'
        ],
        best_practices=[
            'Select the domain that owns the business requirement',
            'If multiple domains, choose the primary stakeholder',
            'This affects routing and approval workflows'
        ],
        is_mandatory=True
    ),

    'priority': FieldTooltip(
        title='Priority Level',
        description='Indicates the urgency and business importance of this use case.',
        examples=[
            'CRITICAL - Regulatory or compliance deadline',
            'HIGH - Key business initiative',
            'MEDIUM - Standard enhancement',
            'LOW - Nice to have'
        ],
        best_practices=[
            'CRITICAL: Affects regulatory compliance, customer safety, or major revenue',
            'HIGH: Significant business value, executive visibility',
            'MEDIUM: Standard business need with clear value',
            'LOW: Improvement with no pressing deadline'
        ],
        warning='Priority determines SLA and resource allocation. Be realistic.',
        is_mandatory=True
    ),

    'description': FieldTooltip(
        title='Description',
        description='Detailed explanation of what this use case aims to achieve.',
        examples=[
            'Ingest customer transaction data from core banking system to enable real-time fraud detection...'
        ],
        best_practices=[
            'Describe the business problem being solved',
            'Explain what data is needed and why',
            'Mention expected outcomes and success criteria',
            'Minimum 50 characters required'
        ],
        is_mandatory=True
    ),

    'business_justification': FieldTooltip(
        title='Business Justification',
        description='The business rationale and expected benefits of this initiative.',
        examples=[
            'This initiative will reduce manual data entry by 60%, saving approximately $200K annually...'
        ],
        best_practices=[
            'Quantify benefits where possible (cost savings, revenue impact)',
            'Explain the cost of inaction',
            'Link to strategic initiatives or OKRs',
            'Minimum 50 characters required'
        ],
        is_mandatory=True
    ),

    # Source System Fields
    'system_name': FieldTooltip(
        title='Source System Name',
        description='The name of the system or application providing the data.',
        examples=[
            'Core Banking System (CBS)',
            'Salesforce CRM',
            'SAP ERP',
            'Customer Data Platform'
        ],
        best_practices=[
            'Use the official system name',
            'Include version if relevant',
            'Add environment (PROD/UAT) if needed'
        ],
        is_mandatory=True
    ),

    'primary_key': FieldTooltip(
        title='Primary Key (MANDATORY)',
        description='The column(s) that uniquely identify each row in this table.',
        examples=[
            'customer_id',
            'order_id + line_number (composite)',
            'transaction_id'
        ],
        best_practices=[
            'Choose stable, immutable columns',
            'Prefer surrogate keys for dimension tables',
            'Document composite keys clearly',
            'Avoid using business keys that might change'
        ],
        warning='MANDATORY: Every source table MUST have a Primary Key defined to proceed with submission.',
        is_mandatory=True
    ),

    'foreign_key': FieldTooltip(
        title='Foreign Key',
        description='Columns that reference primary keys in other tables.',
        examples=[
            'customer_id -> customers.customer_id',
            'product_code -> products.product_code'
        ],
        best_practices=[
            'Document the referenced table and column',
            'Specify the relationship type (1:1, 1:N, N:M)',
            'Note if the FK is enforced at source'
        ],
        warning='All foreign key relationships must be documented for data quality validation.',
        is_mandatory=True
    ),

    # Data Quality Fields
    'rule_name': FieldTooltip(
        title='Data Quality Rule Name',
        description='A descriptive name for this validation rule.',
        examples=[
            'Customer Email Format Check',
            'Account Balance Non-Negative',
            'Transaction Date Not Future'
        ],
        best_practices=[
            'Use descriptive names that explain the rule',
            'Include the field being validated',
            'Prefix with rule type (e.g., VAL_, CHK_)'
        ],
        is_mandatory=True
    ),

    'rule_logic': FieldTooltip(
        title='Rule Logic/Expression',
        description='The validation logic or SQL expression for this rule.',
        examples=[
            'email LIKE \'%@%.%\'',
            'balance >= 0',
            'transaction_date <= CURRENT_DATE'
        ],
        best_practices=[
            'Use standard SQL syntax where possible',
            'Include NULL handling if relevant',
            'Document any external references'
        ],
        is_mandatory=True
    ),

    # Dimensional Model Fields
    'target_table': FieldTooltip(
        title='Target Table Name',
        description='The name of the destination table in the data platform.',
        examples=[
            'dim_customer',
            'fact_transactions',
            'bridge_customer_product'
        ],
        best_practices=[
            'Follow naming conventions (dim_, fact_, bridge_)',
            'Use lowercase with underscores',
            'Include the business entity name'
        ],
        is_mandatory=True
    ),

    'grain': FieldTooltip(
        title='Grain/Granularity',
        description='The level of detail for each row in the table.',
        examples=[
            'One row per customer',
            'One row per transaction per day',
            'One row per product per store per day'
        ],
        best_practices=[
            'Be specific about what constitutes a unique row',
            'Consider temporal grain for fact tables',
            'Document any aggregation levels'
        ]
    ),

    'scd_type': FieldTooltip(
        title='Slowly Changing Dimension Type',
        description='How historical changes to dimension attributes are handled.',
        examples=[
            'Type 1 - Overwrite (no history)',
            'Type 2 - Add new row (full history)',
            'Type 3 - Add new column (limited history)'
        ],
        best_practices=[
            'Type 1: Use when history is not needed',
            'Type 2: Use when full audit trail is required',
            'Type 3: Use when only previous value matters',
            'Consider hybrid approaches for different attributes'
        ]
    ),

    # Stakeholder Fields
    'stakeholder_name': FieldTooltip(
        title='Stakeholder Name',
        description='Full name of the person involved in this use case.',
        is_mandatory=True
    ),

    'stakeholder_role': FieldTooltip(
        title='Stakeholder Role',
        description='The role this person plays in the use case.',
        examples=[
            'Business Owner',
            'Technical Lead',
            'Data Steward',
            'Executive Sponsor'
        ],
        best_practices=[
            'Ensure at least one Business Owner',
            'Ensure at least one Technical Owner',
            'Include approvers for sign-off'
        ]
    ),

    'is_approver': FieldTooltip(
        title='Is Approver',
        description='Whether this stakeholder has approval authority.',
        warning='At least one approver is MANDATORY for submission.',
        is_mandatory=True
    )
}


# =============================================================================
# STEP GUIDES DEFINITIONS
# =============================================================================

STEP_GUIDES: Dict[int, StepGuide] = {
    1: StepGuide(
        step_number=1,
        title='Basic Information',
        description='Start by defining the core details of your data ingestion use case. This information helps route and prioritize your request.',
        tips=[
            'Choose a descriptive name that clearly identifies the initiative',
            'Select the correct business domain - this affects approval routing',
            'Be realistic about priority - it determines SLA and resources',
            'Write detailed descriptions to help reviewers understand the need'
        ],
        mandatory_items=[
            'Use Case Name (min 10 characters)',
            'Business Domain',
            'Priority Level',
            'Description (min 50 characters)',
            'Business Justification (min 50 characters)'
        ],
        next_step_preview='Next: Define your source systems and data connections'
    ),

    2: StepGuide(
        step_number=2,
        title='Source Systems',
        description='Identify all data sources that will feed into this use case. Document connection details and table structures.',
        tips=[
            'CRITICAL: Define Primary Keys for EVERY table',
            'Document all Foreign Key relationships',
            'Include system owners and technical contacts',
            'Note any CDC or real-time capabilities'
        ],
        mandatory_items=[
            'At least one source system',
            'Primary Key defined for each table'
        ],
        warning='Primary Keys are MANDATORY for submission. The intake gate will block if PK is not defined.',
        next_step_preview='Next: Document functional requirements'
    ),

    3: StepGuide(
        step_number=3,
        title='Functional Requirements',
        description='Document what the data ingestion needs to accomplish from a business perspective.',
        tips=[
            'Use MoSCoW prioritization (Must, Should, Could, Won\'t)',
            'Be specific about acceptance criteria',
            'Include data freshness requirements',
            'Document any downstream dependencies'
        ],
        mandatory_items=['At least one functional requirement'],
        next_step_preview='Next: Define data quality rules'
    ),

    4: StepGuide(
        step_number=4,
        title='Data Quality Rules',
        description='Define validation rules to ensure data integrity and quality.',
        tips=[
            'Cover completeness, accuracy, and consistency',
            'Define severity levels for each rule',
            'Specify actions on failure (fail, warn, quarantine)',
            'Include referential integrity checks'
        ],
        mandatory_items=['At least one data quality rule'],
        warning='Data quality rules are MANDATORY for the intake gate.',
        next_step_preview='Next: Specify technical requirements'
    ),

    5: StepGuide(
        step_number=5,
        title='Technical Requirements',
        description='Specify the technical specifications for data ingestion.',
        tips=[
            'Consider peak load scenarios',
            'Document encryption and masking needs',
            'Specify data format preferences',
            'Note any compression requirements'
        ],
        mandatory_items=['Ingestion Frequency'],
        next_step_preview='Next: Define transformation rules'
    ),

    6: StepGuide(
        step_number=6,
        title='Transformation Rules',
        description='Document how source data should be transformed for the target.',
        tips=[
            'Start simple - complex transformations can be added later',
            'Document source-to-target mappings clearly',
            'Include calculation formulas',
            'Note any lookup or enrichment requirements'
        ],
        mandatory_items=[],  # Optional section
        next_step_preview='Next: Design the dimensional model'
    ),

    7: StepGuide(
        step_number=7,
        title='Dimensional Model',
        description='Define the target table structure and design.',
        tips=[
            'Follow dimensional modeling best practices',
            'Choose appropriate SCD type for dimensions',
            'Define grain clearly',
            'Consider partitioning and clustering'
        ],
        mandatory_items=['Target Table Name', 'Table Type'],
        next_step_preview='Next: Set performance and SLA requirements'
    ),

    8: StepGuide(
        step_number=8,
        title='Performance & SLA',
        description='Define performance requirements and service level agreements.',
        tips=[
            'Be realistic about latency requirements',
            'Consider data volume growth',
            'Define recovery time objectives',
            'Specify availability requirements'
        ],
        mandatory_items=['Max Latency', 'SLA Availability'],
        next_step_preview='Next: Add stakeholders and submit'
    ),

    9: StepGuide(
        step_number=9,
        title='Stakeholders & Approvals',
        description='Identify all stakeholders and assign approvers for sign-off.',
        tips=[
            'Include both business and technical owners',
            'Assign at least one approver',
            'Add data stewards if applicable',
            'Include executive sponsor for high-priority items'
        ],
        mandatory_items=['At least one stakeholder', 'At least one approver'],
        warning='An approver is MANDATORY for submission.',
        next_step_preview='Final step - Review and submit your use case!'
    )
}


class TooltipRenderer:
    """Renders tooltips for form fields."""

    @staticmethod
    def render_field_with_tooltip(
        field_key: str,
        widget_func: Callable,
        **widget_kwargs
    ) -> Any:
        """
        Render a form field with an interactive tooltip.

        Args:
            field_key: Key to look up tooltip definition
            widget_func: Streamlit widget function to call
            **widget_kwargs: Arguments to pass to the widget

        Returns:
            The widget's return value
        """
        tooltip = FIELD_TOOLTIPS.get(field_key)

        if not tooltip:
            # No tooltip defined, just render the widget
            return widget_func(**widget_kwargs)

        col1, col2 = st.columns([20, 1])

        with col1:
            result = widget_func(**widget_kwargs)

        with col2:
            # Info button with popover
            with st.popover("?", help=tooltip.description):
                TooltipRenderer._render_tooltip_content(tooltip)

        return result

    @staticmethod
    def _render_tooltip_content(tooltip: FieldTooltip):
        """Render the content inside a tooltip popover."""
        st.markdown(f"**{tooltip.title}**")

        if tooltip.is_mandatory:
            st.markdown("*Required field*")

        st.write(tooltip.description)

        if tooltip.warning:
            st.warning(tooltip.warning)

        if tooltip.examples:
            st.markdown("**Examples:**")
            for example in tooltip.examples:
                st.markdown(f"- `{example}`")

        if tooltip.best_practices:
            st.markdown("**Best Practices:**")
            for practice in tooltip.best_practices:
                st.markdown(f"- {practice}")

        if tooltip.link:
            st.markdown(f"[Learn more]({tooltip.link})")


class StepGuideRenderer:
    """Renders step guides in the sidebar."""

    @staticmethod
    def render_current_step_guide(step_number: int):
        """
        Render the guide for the current step in the sidebar.

        Args:
            step_number: Current step number (1-9)
        """
        guide = STEP_GUIDES.get(step_number)

        if not guide:
            return

        st.sidebar.markdown("---")
        st.sidebar.markdown(f"### {guide.title}")
        st.sidebar.write(guide.description)

        if guide.tips:
            st.sidebar.markdown("**Tips:**")
            for tip in guide.tips:
                st.sidebar.markdown(f"- {tip}")

        if guide.warning:
            st.sidebar.warning(guide.warning)

        if guide.mandatory_items:
            with st.sidebar.expander("Mandatory Items"):
                for item in guide.mandatory_items:
                    st.write(f"- {item}")

        if guide.next_step_preview:
            st.sidebar.caption(guide.next_step_preview)

        st.sidebar.caption(f"Estimated time: {guide.estimated_time}")

    @staticmethod
    def render_step_overview():
        """Render an overview of all steps."""
        st.markdown("### Use Case Intake Steps")

        for step_num, guide in STEP_GUIDES.items():
            mandatory_count = len(guide.mandatory_items)
            mandatory_text = f" ({mandatory_count} required)" if mandatory_count else ""

            with st.expander(f"Step {step_num}: {guide.title}{mandatory_text}"):
                st.write(guide.description)

                if guide.tips:
                    st.markdown("**Key Points:**")
                    for tip in guide.tips[:3]:  # Show first 3 tips
                        st.markdown(f"- {tip}")

                if guide.warning:
                    st.warning(guide.warning)


class ValidationHelpRenderer:
    """Renders contextual help for validation errors."""

    VALIDATION_HELP = {
        'primary_key_all_sources': {
            'title': 'Primary Key Required',
            'description': 'Every source table must have at least one Primary Key column defined.',
            'how_to_fix': [
                'Go to Step 2: Source Systems',
                'For each table, identify the column(s) that uniquely identify a row',
                'Mark these columns as "Primary Key"',
                'For composite keys, mark all relevant columns'
            ]
        },
        'foreign_key_documented': {
            'title': 'Foreign Key Documentation Required',
            'description': 'All foreign key relationships must be properly documented.',
            'how_to_fix': [
                'Go to Step 2: Source Systems',
                'For each FK column, specify the referenced table',
                'Specify the referenced column',
                'Verify the reference exists in your source definitions'
            ]
        },
        'dq_rule_per_source': {
            'title': 'Data Quality Rules Required',
            'description': 'At least one data quality rule must be defined.',
            'how_to_fix': [
                'Go to Step 4: Data Quality Rules',
                'Add at least one validation rule',
                'Define the rule logic and failure action',
                'Consider rules for completeness, accuracy, and consistency'
            ]
        },
        'owner_identified': {
            'title': 'Owners Must Be Identified',
            'description': 'Business and technical owners must be specified.',
            'how_to_fix': [
                'Go to Step 1: Basic Information',
                'Enter the Business Owner name',
                'Enter the Technical Owner name',
                'Ensure contact information is valid'
            ]
        },
        'approver_assigned': {
            'title': 'Approver Must Be Assigned',
            'description': 'At least one stakeholder must be designated as an approver.',
            'how_to_fix': [
                'Go to Step 9: Stakeholders',
                'Add a stakeholder who has approval authority',
                'Check the "Approver" checkbox for at least one person'
            ]
        }
    }

    @staticmethod
    def render_validation_help(gate_code: str):
        """
        Render help content for a validation failure.

        Args:
            gate_code: The code of the failed validation gate
        """
        help_content = ValidationHelpRenderer.VALIDATION_HELP.get(gate_code)

        if not help_content:
            st.warning("Unknown validation issue")
            return

        st.markdown(f"### {help_content['title']}")
        st.write(help_content['description'])

        st.markdown("**How to Fix:**")
        for i, step in enumerate(help_content['how_to_fix'], 1):
            st.markdown(f"{i}. {step}")


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================

def render_tooltip(field_key: str, widget_func: Callable, **kwargs) -> Any:
    """
    Convenience function to render a field with tooltip.

    Args:
        field_key: Key to look up tooltip
        widget_func: Widget function to render
        **kwargs: Widget arguments

    Returns:
        Widget return value
    """
    return TooltipRenderer.render_field_with_tooltip(field_key, widget_func, **kwargs)


def render_step_guide(step_number: int):
    """
    Convenience function to render step guide in sidebar.

    Args:
        step_number: Current step (1-9)
    """
    StepGuideRenderer.render_current_step_guide(step_number)


def render_validation_help(gate_code: str):
    """
    Convenience function to render validation help.

    Args:
        gate_code: Failed gate code
    """
    ValidationHelpRenderer.render_validation_help(gate_code)
