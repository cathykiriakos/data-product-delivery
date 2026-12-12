"""
NiData Gatekeeper Summary UI Component
Renders the completion score and intake gate status in Streamlit.
"""

import streamlit as st
from typing import Dict, Any, Optional
import json

try:
    from completion_scorer import CompletionScorer, GatekeeperSummary
except ImportError:
    CompletionScorer = None


class GatekeeperSummaryUI:
    """
    Streamlit UI component for rendering the Gatekeeper Summary panel.
    Shows completion metrics, gate status, and recommendations.
    """

    # Color scheme for status indicators
    STATUS_COLORS = {
        'PASSED': '#22c55e',      # Green
        'PENDING_REVIEW': '#f59e0b',  # Amber
        'BLOCKED': '#ef4444',     # Red
        'COMPLETE': '#22c55e',
        'PARTIAL': '#f59e0b',
        'EMPTY': '#94a3b8'        # Gray
    }

    RISK_COLORS = {
        'LOW': '#22c55e',
        'MEDIUM': '#f59e0b',
        'HIGH': '#f97316',
        'CRITICAL': '#ef4444'
    }

    def __init__(self, config: Optional[Dict] = None):
        """Initialize the UI component."""
        self.config = config or {}

    def render(self, use_case_data: Dict[str, Any]) -> Optional[Dict]:
        """
        Render the complete Gatekeeper Summary panel.

        Args:
            use_case_data: Dictionary containing all use case form data

        Returns:
            Dictionary with the calculated summary data
        """
        if CompletionScorer is None:
            st.error("Completion scorer module not available")
            return None

        # Calculate score
        scorer = CompletionScorer()
        summary = scorer.calculate_score(use_case_data)
        summary_dict = scorer.to_dict(summary)

        # Render the UI
        self._render_header(summary)
        self._render_metrics_row(summary)
        self._render_gate_status(summary)
        self._render_section_breakdown(summary)
        self._render_recommendations(summary, summary_dict)
        self._render_impact_analysis(summary)

        return summary_dict

    def render_compact(self, use_case_data: Dict[str, Any]) -> Optional[Dict]:
        """
        Render a compact version of the summary (for sidebar or header).

        Args:
            use_case_data: Dictionary containing all use case form data

        Returns:
            Dictionary with the calculated summary data
        """
        if CompletionScorer is None:
            return None

        scorer = CompletionScorer()
        summary = scorer.calculate_score(use_case_data)
        summary_dict = scorer.to_dict(summary)

        # Compact metrics
        col1, col2, col3 = st.columns(3)

        with col1:
            self._render_gauge_mini(summary.overall_percentage)

        with col2:
            status_color = self.STATUS_COLORS.get(summary.gate_status, '#94a3b8')
            st.markdown(
                f'<div style="text-align: center;">'
                f'<span style="color: {status_color}; font-weight: bold;">'
                f'{summary.gate_status}</span>'
                f'<br/><small>Gate Status</small></div>',
                unsafe_allow_html=True
            )

        with col3:
            st.markdown(
                f'<div style="text-align: center;">'
                f'<span style="font-weight: bold;">'
                f'{summary.mandatory_gates_passed}/{summary.mandatory_gates_total}</span>'
                f'<br/><small>Gates Passed</small></div>',
                unsafe_allow_html=True
            )

        return summary_dict

    def _render_header(self, summary: GatekeeperSummary):
        """Render the summary header."""
        st.markdown("---")
        st.markdown("## Intake Gate Status")

        # Status badge
        status_color = self.STATUS_COLORS.get(summary.gate_status, '#94a3b8')
        eligibility_text = "Ready for Submission" if summary.submission_eligible else "Not Ready"
        eligibility_icon = "check_circle" if summary.submission_eligible else "block"

        st.markdown(
            f"""
            <div style="
                background: linear-gradient(135deg, {status_color}22, {status_color}11);
                border-left: 4px solid {status_color};
                padding: 1rem;
                border-radius: 8px;
                margin-bottom: 1rem;
            ">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div>
                        <span style="font-size: 1.5rem; font-weight: bold; color: {status_color};">
                            {summary.gate_status}
                        </span>
                        <span style="margin-left: 1rem; color: #6b7280;">
                            {eligibility_text}
                        </span>
                    </div>
                    <div style="font-size: 2rem; font-weight: bold;">
                        {summary.overall_percentage:.0f}%
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

    def _render_metrics_row(self, summary: GatekeeperSummary):
        """Render the main metrics row."""
        col1, col2, col3, col4 = st.columns(4)

        with col1:
            self._render_gauge(summary.overall_percentage, "Overall Completion")

        with col2:
            st.metric(
                label="Sections Complete",
                value=f"{summary.sections_complete}/{summary.sections_total}",
                delta=None
            )

        with col3:
            st.metric(
                label="Mandatory Gates",
                value=f"{summary.mandatory_gates_passed}/{summary.mandatory_gates_total}",
                delta="All Passed" if summary.mandatory_gates_passed == summary.mandatory_gates_total else "Action Required"
            )

        with col4:
            risk_color = self.RISK_COLORS.get(summary.risk_assessment.value, '#94a3b8')
            st.markdown(
                f"""
                <div style="
                    background-color: {risk_color}22;
                    padding: 0.5rem 1rem;
                    border-radius: 8px;
                    text-align: center;
                ">
                    <div style="color: #6b7280; font-size: 0.875rem;">Risk Level</div>
                    <div style="color: {risk_color}; font-size: 1.25rem; font-weight: bold;">
                        {summary.risk_assessment.value}
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )

    def _render_gauge(self, percentage: float, label: str):
        """Render a circular gauge for percentage."""
        # Determine color based on percentage
        if percentage >= 80:
            color = '#22c55e'
        elif percentage >= 60:
            color = '#f59e0b'
        else:
            color = '#ef4444'

        # SVG gauge
        st.markdown(
            f"""
            <div style="text-align: center;">
                <svg width="120" height="120" viewBox="0 0 120 120">
                    <!-- Background circle -->
                    <circle cx="60" cy="60" r="50" fill="none" stroke="#e5e7eb" stroke-width="10"/>
                    <!-- Progress circle -->
                    <circle cx="60" cy="60" r="50" fill="none" stroke="{color}" stroke-width="10"
                        stroke-dasharray="{percentage * 3.14} 314"
                        stroke-linecap="round"
                        transform="rotate(-90 60 60)"/>
                    <!-- Percentage text -->
                    <text x="60" y="60" text-anchor="middle" dy="0.35em"
                        font-size="24" font-weight="bold" fill="{color}">
                        {percentage:.0f}%
                    </text>
                </svg>
                <div style="color: #6b7280; font-size: 0.875rem; margin-top: -0.5rem;">
                    {label}
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

    def _render_gauge_mini(self, percentage: float):
        """Render a mini gauge for compact view."""
        if percentage >= 80:
            color = '#22c55e'
        elif percentage >= 60:
            color = '#f59e0b'
        else:
            color = '#ef4444'

        st.markdown(
            f"""
            <div style="text-align: center;">
                <svg width="60" height="60" viewBox="0 0 60 60">
                    <circle cx="30" cy="30" r="25" fill="none" stroke="#e5e7eb" stroke-width="5"/>
                    <circle cx="30" cy="30" r="25" fill="none" stroke="{color}" stroke-width="5"
                        stroke-dasharray="{percentage * 1.57} 157"
                        stroke-linecap="round"
                        transform="rotate(-90 30 30)"/>
                    <text x="30" y="30" text-anchor="middle" dy="0.35em"
                        font-size="12" font-weight="bold" fill="{color}">
                        {percentage:.0f}%
                    </text>
                </svg>
            </div>
            """,
            unsafe_allow_html=True
        )

    def _render_gate_status(self, summary: GatekeeperSummary):
        """Render the mandatory gates status."""
        st.markdown("### Mandatory Gates")

        cols = st.columns(len(summary.gates_detail))

        for i, gate in enumerate(summary.gates_detail):
            with cols[i]:
                icon = "check_circle" if gate['passed'] else "cancel"
                color = '#22c55e' if gate['passed'] else '#ef4444'

                st.markdown(
                    f"""
                    <div style="
                        background-color: {color}11;
                        border: 1px solid {color}44;
                        padding: 0.75rem;
                        border-radius: 8px;
                        text-align: center;
                    ">
                        <div style="color: {color}; font-size: 1.5rem;">
                            {'&#10003;' if gate['passed'] else '&#10007;'}
                        </div>
                        <div style="font-size: 0.75rem; color: #374151; font-weight: 500;">
                            {gate['gate_name']}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

                if not gate['passed']:
                    st.caption(gate.get('message', 'Action required'))

    def _render_section_breakdown(self, summary: GatekeeperSummary):
        """Render the section-by-section breakdown."""
        st.markdown("### Section Completion")

        for section_key, section in summary.section_scores.items():
            col1, col2, col3 = st.columns([3, 1, 1])

            with col1:
                # Progress bar
                status_color = self.STATUS_COLORS.get(section.status, '#94a3b8')

                st.markdown(
                    f"""
                    <div style="margin-bottom: 0.5rem;">
                        <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem;">
                            <span style="font-weight: 500;">{section.display_name}</span>
                            <span style="color: {status_color};">{section.status}</span>
                        </div>
                        <div style="
                            background-color: #e5e7eb;
                            border-radius: 4px;
                            height: 8px;
                            overflow: hidden;
                        ">
                            <div style="
                                background-color: {status_color};
                                width: {section.completion_percentage}%;
                                height: 100%;
                                border-radius: 4px;
                                transition: width 0.3s ease;
                            "></div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

            with col2:
                st.markdown(f"**{section.completion_percentage:.0f}%**")

            with col3:
                st.markdown(f"*Weight: {section.weight:.0%}*")

            # Show missing fields if incomplete
            if section.missing_fields and section.status != 'COMPLETE':
                with st.expander(f"Missing in {section.display_name}"):
                    for field in section.missing_fields[:5]:
                        st.write(f"- {field.replace('_', ' ').title()}")

    def _render_recommendations(self, summary: GatekeeperSummary, summary_dict: Dict):
        """Render the recommendations section."""
        st.markdown("### Recommendations")

        # Main recommendation
        if summary.submission_eligible:
            st.success(summary.recommendation)
        elif summary.gate_status == 'PENDING_REVIEW':
            st.warning(summary.recommendation)
        else:
            st.error(summary.recommendation)

        # Detailed recommendations
        details = summary_dict.get('recommendation_details', {})

        if details.get('priority_actions'):
            with st.expander("Priority Actions", expanded=True):
                for action in details['priority_actions']:
                    severity_color = '#ef4444' if action.get('severity') == 'CRITICAL' else '#f59e0b'
                    st.markdown(
                        f"""
                        <div style="
                            border-left: 3px solid {severity_color};
                            padding-left: 1rem;
                            margin-bottom: 0.5rem;
                        ">
                            <strong>{action['action']}</strong><br/>
                            <small style="color: #6b7280;">{action['reason']}</small>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )

        if details.get('suggestions'):
            with st.expander("Suggestions"):
                for suggestion in details['suggestions']:
                    st.write(f"**{suggestion['section']}** ({suggestion['completion']:.0f}%)")
                    for missing in suggestion.get('missing', []):
                        st.write(f"  - Add: {missing}")

        if details.get('next_steps'):
            with st.expander("Next Steps"):
                for step in details['next_steps']:
                    st.write(f"- {step}")

    def _render_impact_analysis(self, summary: GatekeeperSummary):
        """Render the impact analysis section."""
        col1, col2, col3 = st.columns(3)

        with col1:
            st.markdown("#### Impacted Units")
            for unit in summary.impacted_units:
                st.write(f"- {unit}")

        with col2:
            st.markdown("#### Transformations")
            if summary.required_transformations:
                for transform in summary.required_transformations:
                    st.write(f"- {transform}")
            else:
                st.write("*No transformations defined*")

        with col3:
            st.markdown("#### Governance")
            for standard in summary.governance_standards:
                st.write(f"- {standard}")

        # Effort estimate
        st.markdown("---")
        st.markdown(
            f"""
            <div style="
                background-color: #f3f4f6;
                padding: 1rem;
                border-radius: 8px;
                display: flex;
                justify-content: space-between;
                align-items: center;
            ">
                <div>
                    <strong>Estimated Implementation Effort</strong>
                    <br/>
                    <small style="color: #6b7280;">
                        Based on complexity factors and defined requirements
                    </small>
                </div>
                <div style="font-size: 1.5rem; font-weight: bold;">
                    {summary.estimated_effort_hours:.0f} hours
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )


def render_gatekeeper_summary(use_case_data: Dict[str, Any], compact: bool = False) -> Optional[Dict]:
    """
    Convenience function to render the gatekeeper summary.

    Args:
        use_case_data: Dictionary containing all use case form data
        compact: If True, render compact version

    Returns:
        Dictionary with the calculated summary data
    """
    ui = GatekeeperSummaryUI()
    if compact:
        return ui.render_compact(use_case_data)
    return ui.render(use_case_data)
