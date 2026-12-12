"""
NiData Intake Gate Integration Module
Integrates validation, scoring, and gatekeeper summary into the Streamlit app.
"""

import streamlit as st
from typing import Dict, Any, Optional
import json

# Import intake gate components
try:
    from intake_validator import IntakeValidator, validate_intake
    VALIDATOR_AVAILABLE = True
except ImportError:
    VALIDATOR_AVAILABLE = False

try:
    from completion_scorer import CompletionScorer, calculate_completion
    SCORER_AVAILABLE = True
except ImportError:
    SCORER_AVAILABLE = False

try:
    from gatekeeper_summary import GatekeeperSummaryUI, render_gatekeeper_summary
    SUMMARY_UI_AVAILABLE = True
except ImportError:
    SUMMARY_UI_AVAILABLE = False

try:
    from source_discovery_agent import SourceDiscoveryAgent, discover_sources
    DISCOVERY_AVAILABLE = True
except ImportError:
    DISCOVERY_AVAILABLE = False

try:
    from ui_guides import (
        render_tooltip, render_step_guide, render_validation_help,
        FIELD_TOOLTIPS, STEP_GUIDES
    )
    GUIDES_AVAILABLE = True
except ImportError:
    GUIDES_AVAILABLE = False


class IntakeGateIntegration:
    """
    Integrates intake gate functionality into the NiData Streamlit app.
    Provides methods to render validation, scoring, and discovery UI.
    """

    def __init__(self, config: Optional[Dict] = None):
        """Initialize the integration module."""
        self.config = config or {}
        self._init_session_state()

    def _init_session_state(self):
        """Initialize session state for intake gate features."""
        if 'validation_results' not in st.session_state:
            st.session_state.validation_results = None

        if 'completion_score' not in st.session_state:
            st.session_state.completion_score = None

        if 'discovery_results' not in st.session_state:
            st.session_state.discovery_results = None

        if 'gate_reviewed' not in st.session_state:
            st.session_state.gate_reviewed = False

    def validate_current_data(self, use_case_data: Dict[str, Any]) -> Dict:
        """
        Run validation on current use case data.

        Args:
            use_case_data: Dictionary with form data

        Returns:
            Validation results dictionary
        """
        if not VALIDATOR_AVAILABLE:
            st.warning("Validation module not available")
            return {}

        results = validate_intake(use_case_data)
        st.session_state.validation_results = results
        return results

    def calculate_score(self, use_case_data: Dict[str, Any]) -> Dict:
        """
        Calculate completion score for use case data.

        Args:
            use_case_data: Dictionary with form data

        Returns:
            Completion score dictionary
        """
        if not SCORER_AVAILABLE:
            st.warning("Scoring module not available")
            return {}

        score = calculate_completion(use_case_data)
        st.session_state.completion_score = score
        return score

    def run_discovery(self, use_case_data: Dict[str, Any]) -> Dict:
        """
        Run source discovery on use case data.

        Args:
            use_case_data: Dictionary with form data

        Returns:
            Discovery results dictionary
        """
        if not DISCOVERY_AVAILABLE:
            st.warning("Discovery module not available")
            return {}

        results = discover_sources(use_case_data)
        st.session_state.discovery_results = results
        return results

    def render_step_guide_sidebar(self, step_number: int):
        """Render step guide in sidebar."""
        if GUIDES_AVAILABLE:
            render_step_guide(step_number)

    def render_compact_score_header(self, use_case_data: Dict[str, Any]):
        """
        Render compact completion score in the header area.

        Args:
            use_case_data: Dictionary with form data
        """
        if not SCORER_AVAILABLE:
            return

        score = self.calculate_score(use_case_data)

        if not score:
            return

        # Compact header display
        col1, col2, col3, col4 = st.columns([1, 1, 1, 1])

        overall_pct = score.get('overall_percentage', 0)

        # Determine color
        if overall_pct >= 80:
            color = '#22c55e'
        elif overall_pct >= 60:
            color = '#f59e0b'
        else:
            color = '#ef4444'

        with col1:
            st.markdown(
                f"""
                <div style="text-align: center; padding: 0.5rem;">
                    <div style="font-size: 1.5rem; font-weight: bold; color: {color};">
                        {overall_pct:.0f}%
                    </div>
                    <div style="font-size: 0.75rem; color: #6b7280;">Complete</div>
                </div>
                """,
                unsafe_allow_html=True
            )

        with col2:
            gate_status = score.get('gate_status', 'UNKNOWN')
            gate_color = '#22c55e' if gate_status == 'PASSED' else '#ef4444'
            st.markdown(
                f"""
                <div style="text-align: center; padding: 0.5rem;">
                    <div style="font-size: 1rem; font-weight: bold; color: {gate_color};">
                        {gate_status}
                    </div>
                    <div style="font-size: 0.75rem; color: #6b7280;">Gate Status</div>
                </div>
                """,
                unsafe_allow_html=True
            )

        with col3:
            gates_passed = score.get('mandatory_gates_passed', 0)
            gates_total = score.get('mandatory_gates_total', 0)
            st.markdown(
                f"""
                <div style="text-align: center; padding: 0.5rem;">
                    <div style="font-size: 1rem; font-weight: bold;">
                        {gates_passed}/{gates_total}
                    </div>
                    <div style="font-size: 0.75rem; color: #6b7280;">Gates</div>
                </div>
                """,
                unsafe_allow_html=True
            )

        with col4:
            sections = score.get('sections_complete', 0)
            total = score.get('sections_total', 9)
            st.markdown(
                f"""
                <div style="text-align: center; padding: 0.5rem;">
                    <div style="font-size: 1rem; font-weight: bold;">
                        {sections}/{total}
                    </div>
                    <div style="font-size: 0.75rem; color: #6b7280;">Sections</div>
                </div>
                """,
                unsafe_allow_html=True
            )

    def render_gate_review_step(self, use_case_data: Dict[str, Any]) -> bool:
        """
        Render the Gatekeeper Review step (Step 10).

        Args:
            use_case_data: Dictionary with form data

        Returns:
            True if submission is allowed, False otherwise
        """
        st.markdown("## Intake Gate Review")
        st.write("Review your use case completion status before submission.")

        # Run validation and scoring
        with st.spinner("Analyzing submission..."):
            score = self.calculate_score(use_case_data)
            validation = self.validate_current_data(use_case_data)
            discovery = self.run_discovery(use_case_data)

        if not score:
            st.error("Unable to calculate completion score")
            return False

        # Render full gatekeeper summary
        if SUMMARY_UI_AVAILABLE:
            render_gatekeeper_summary(use_case_data)
        else:
            self._render_basic_summary(score, validation)

        # Show discovery results
        if discovery and discovery.get('gaps'):
            self._render_discovery_gaps(discovery)

        if discovery and discovery.get('sample_requests'):
            self._render_sample_requests(discovery)

        # Submission eligibility
        st.markdown("---")
        submission_eligible = score.get('submission_eligible', False)

        if submission_eligible:
            st.success("Use case is ready for submission!")
            st.session_state.gate_reviewed = True
            return True
        else:
            st.error("Use case cannot be submitted yet. Please address the issues above.")

            # Show specific blockers
            self._render_blockers(score, validation)
            return False

    def _render_basic_summary(self, score: Dict, validation: Dict):
        """Render basic summary when full UI is not available."""
        overall = score.get('overall_percentage', 0)

        st.metric("Overall Completion", f"{overall:.1f}%")
        st.write(f"Gate Status: **{score.get('gate_status', 'UNKNOWN')}**")
        st.write(f"Gates Passed: {score.get('mandatory_gates_passed', 0)}/{score.get('mandatory_gates_total', 0)}")

        # Section breakdown
        st.markdown("### Section Scores")
        for section_key, section in score.get('section_scores', {}).items():
            st.progress(section.get('completion_percentage', 0) / 100)
            st.caption(f"{section.get('display_name', section_key)}: {section.get('completion_percentage', 0):.0f}%")

    def _render_discovery_gaps(self, discovery: Dict):
        """Render discovered gaps."""
        gaps = discovery.get('gaps', [])

        if not gaps:
            return

        st.markdown("### Identified Gaps")

        for gap in gaps:
            severity_color = {
                'CRITICAL': '#ef4444',
                'HIGH': '#f97316',
                'MEDIUM': '#f59e0b',
                'LOW': '#6b7280'
            }.get(gap.get('severity', 'MEDIUM'), '#6b7280')

            with st.expander(f"{gap.get('gap_type', 'Gap')} - {gap.get('source_name', 'Unknown')}"):
                st.markdown(
                    f"""
                    <div style="border-left: 3px solid {severity_color}; padding-left: 1rem;">
                        <strong>Severity:</strong> {gap.get('severity', 'MEDIUM')}<br/>
                        <strong>Description:</strong> {gap.get('description', '')}<br/>
                        <strong>Suggested Fix:</strong> {gap.get('suggested_fix', '')}
                    </div>
                    """,
                    unsafe_allow_html=True
                )

    def _render_sample_requests(self, discovery: Dict):
        """Render sample data requests."""
        requests = discovery.get('sample_requests', [])

        if not requests:
            return

        st.markdown("### Sample Data Requests")
        st.write("The following information would help complete your source definitions:")

        for req in requests:
            with st.expander(f"{req.get('title', 'Sample Request')}"):
                st.write(req.get('instruction', ''))

                if req.get('template'):
                    st.code(req['template'], language='sql')

                # File upload option
                uploaded_file = st.file_uploader(
                    f"Upload for {req.get('system_name', 'source')}",
                    type=['csv', 'xlsx', 'json', 'sql', 'txt'],
                    key=f"upload_{req.get('request_id', 'default')}"
                )

                if uploaded_file:
                    st.success(f"File uploaded: {uploaded_file.name}")
                    # Would process the file here

    def _render_blockers(self, score: Dict, validation: Dict):
        """Render specific blockers preventing submission."""
        st.markdown("### What's Blocking Submission")

        # Failed gates
        gates = score.get('gates_detail', [])
        failed_gates = [g for g in gates if not g.get('passed')]

        if failed_gates:
            st.markdown("#### Mandatory Gates Not Passed")
            for gate in failed_gates:
                st.error(f"- **{gate.get('gate_name', 'Unknown')}**: {gate.get('message', 'Action required')}")

                # Show help for this gate
                if GUIDES_AVAILABLE:
                    with st.expander(f"How to fix: {gate.get('gate_name')}"):
                        render_validation_help(gate.get('gate_code', ''))

        # Low completion sections
        sections = score.get('section_scores', {})
        critical_sections = [
            (k, v) for k, v in sections.items()
            if v.get('completion_percentage', 0) < 50 and v.get('status') != 'COMPLETE'
        ]

        if critical_sections:
            st.markdown("#### Sections Needing Attention")
            for section_key, section in critical_sections:
                st.warning(
                    f"- **{section.get('display_name', section_key)}**: "
                    f"{section.get('completion_percentage', 0):.0f}% complete"
                )
                if section.get('missing_fields'):
                    st.caption(f"  Missing: {', '.join(section['missing_fields'][:3])}")

    def render_validation_inline(self, section_key: str, use_case_data: Dict[str, Any]):
        """
        Render inline validation messages for a specific section.

        Args:
            section_key: Key of the section to validate
            use_case_data: Dictionary with form data
        """
        if not VALIDATOR_AVAILABLE:
            return

        # Run validation
        results = validate_intake(use_case_data)

        # Filter to this section
        section_result = results.get('section_results', {}).get(section_key, {})

        if section_result.get('failed_validations'):
            for validation in section_result['failed_validations']:
                if validation.get('severity') == 'CRITICAL':
                    st.error(f"- {validation.get('message', 'Validation failed')}")
                elif validation.get('severity') == 'ERROR':
                    st.warning(f"- {validation.get('message', 'Validation failed')}")

    def can_submit(self, use_case_data: Dict[str, Any]) -> bool:
        """
        Check if use case can be submitted.

        Args:
            use_case_data: Dictionary with form data

        Returns:
            True if submission is allowed
        """
        if not SCORER_AVAILABLE:
            return True  # Allow if scoring not available

        score = calculate_completion(use_case_data)
        return score.get('submission_eligible', False)


# Create singleton instance
_intake_gate = None


def get_intake_gate(config: Optional[Dict] = None) -> IntakeGateIntegration:
    """Get or create the intake gate integration instance."""
    global _intake_gate
    if _intake_gate is None:
        _intake_gate = IntakeGateIntegration(config)
    return _intake_gate


def render_gate_review(use_case_data: Dict[str, Any]) -> bool:
    """Convenience function to render gate review."""
    gate = get_intake_gate()
    return gate.render_gate_review_step(use_case_data)


def render_score_header(use_case_data: Dict[str, Any]):
    """Convenience function to render score header."""
    gate = get_intake_gate()
    gate.render_compact_score_header(use_case_data)
