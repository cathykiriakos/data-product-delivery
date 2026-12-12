"""
NiData Streamlit Artifact Viewer
=================================

Streamlit page for visualizing multi-agent delivery artifacts.
Can be integrated into the main NiData app or run standalone.

Displays:
- Executive Summary (Markdown)
- DDL Scripts (SQL with syntax highlighting)
- Test Suite (Python)
- SDLC Artifacts (Markdown)
- Feedback Loop / Miss Analysis
- Agent Pipeline Status
"""

import streamlit as st
import os
import json
import glob
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

# Try to import the delivery orchestrator for live execution
try:
    from multi_agent_delivery import MultiAgentDeliveryOrchestrator, DELIVERY_AGENTS
    DELIVERY_AVAILABLE = True
except ImportError:
    DELIVERY_AVAILABLE = False

try:
    from feedback_loop import FeedbackLoop
    FEEDBACK_AVAILABLE = True
except ImportError:
    FEEDBACK_AVAILABLE = False


def render_artifact_viewer(config: Optional[Dict] = None, output_dir: str = "output"):
    """
    Render the artifact viewer panel.

    Can be called from the main Streamlit app or run standalone.
    """
    st.markdown("## Multi-Agent Delivery Artifacts")

    # Discover available use cases with output
    use_case_dirs = _discover_use_cases(output_dir)

    if not use_case_dirs:
        st.info("No delivery artifacts found. Run the multi-agent pipeline to generate artifacts.")
        _render_pipeline_launcher(config, output_dir)
        return

    # Use case selector
    selected_uc = st.selectbox(
        "Select Use Case",
        options=list(use_case_dirs.keys()),
        format_func=lambda x: f"{x} ({use_case_dirs[x]['file_count']} files)",
    )

    if selected_uc:
        uc_dir = use_case_dirs[selected_uc]["path"]
        _render_artifact_tabs(selected_uc, uc_dir, config)


def _discover_use_cases(output_dir: str) -> Dict[str, Dict]:
    """Discover use cases with generated artifacts."""
    results = {}
    if not os.path.exists(output_dir):
        return results
    for entry in sorted(os.listdir(output_dir)):
        full_path = os.path.join(output_dir, entry)
        if os.path.isdir(full_path) and not entry.startswith("_"):
            files = []
            for root, _, fnames in os.walk(full_path):
                for f in fnames:
                    files.append(os.path.join(root, f))
            if files:
                results[entry] = {"path": full_path, "file_count": len(files), "files": files}
    return results


def _render_artifact_tabs(use_case_id: str, uc_dir: str, config: Optional[Dict]):
    """Render tabbed view of all artifacts for a use case."""
    tabs = st.tabs([
        "Summary",
        "DDL Script",
        "Test Suite",
        "SDLC Artifacts",
        "Lineage",
        "Feedback Loop",
        "Pipeline Status",
    ])

    # Tab 1: Executive Summary
    with tabs[0]:
        _render_markdown_file(uc_dir, "delivery_summary.md", "Executive Summary")

    # Tab 2: DDL Script
    with tabs[1]:
        _render_sql_file(uc_dir, "sql/ddl_complete.sql", "DDL Script")

    # Tab 3: Test Suite
    with tabs[2]:
        _render_python_file(uc_dir, "tests/test_suite.py", "Test Suite")

    # Tab 4: SDLC
    with tabs[3]:
        _render_markdown_file(uc_dir, "sdlc_artifacts.md", "SDLC Artifacts")

    # Tab 5: Lineage
    with tabs[4]:
        _render_json_file(uc_dir, "metadata/lineage_metadata.json", "Lineage Metadata")

    # Tab 6: Feedback Loop
    with tabs[5]:
        _render_feedback_loop(use_case_id, config)

    # Tab 7: Pipeline Status
    with tabs[6]:
        _render_pipeline_status(use_case_id, uc_dir)


def _render_markdown_file(uc_dir: str, rel_path: str, title: str):
    """Render a Markdown artifact."""
    filepath = os.path.join(uc_dir, rel_path)
    if os.path.exists(filepath):
        with open(filepath, "r") as f:
            content = f.read()
        st.markdown(content)

        # Download button
        st.download_button(
            label=f"Download {title}",
            data=content,
            file_name=os.path.basename(rel_path),
            mime="text/markdown",
        )
    else:
        st.warning(f"{title} not found. Run the delivery pipeline to generate.")


def _render_sql_file(uc_dir: str, rel_path: str, title: str):
    """Render a SQL artifact with syntax highlighting."""
    filepath = os.path.join(uc_dir, rel_path)
    if os.path.exists(filepath):
        with open(filepath, "r") as f:
            content = f.read()

        st.markdown(f"**{title}** ({len(content)} characters, {content.count(chr(10))} lines)")
        st.code(content, language="sql")

        st.download_button(
            label=f"Download {title}",
            data=content,
            file_name=os.path.basename(rel_path),
            mime="text/plain",
        )
    else:
        st.warning(f"{title} not found. Run the delivery pipeline to generate.")


def _render_python_file(uc_dir: str, rel_path: str, title: str):
    """Render a Python artifact with syntax highlighting."""
    filepath = os.path.join(uc_dir, rel_path)
    if os.path.exists(filepath):
        with open(filepath, "r") as f:
            content = f.read()

        st.markdown(f"**{title}** ({len(content)} characters, {content.count(chr(10))} lines)")
        st.code(content, language="python")

        st.download_button(
            label=f"Download {title}",
            data=content,
            file_name=os.path.basename(rel_path),
            mime="text/x-python",
        )
    else:
        st.warning(f"{title} not found. Run the delivery pipeline to generate.")


def _render_json_file(uc_dir: str, rel_path: str, title: str):
    """Render a JSON artifact with expandable tree."""
    filepath = os.path.join(uc_dir, rel_path)
    if os.path.exists(filepath):
        with open(filepath, "r") as f:
            content = f.read()
        try:
            data = json.loads(content)
            st.json(data)
        except json.JSONDecodeError:
            st.code(content, language="json")

        st.download_button(
            label=f"Download {title}",
            data=content,
            file_name=os.path.basename(rel_path),
            mime="application/json",
        )
    else:
        st.warning(f"{title} not found. Run the delivery pipeline to generate.")


def _render_feedback_loop(use_case_id: str, config: Optional[Dict]):
    """Render the feedback loop / miss analysis panel."""
    st.markdown("### Feedback Loop / Miss Analysis")

    feedback_file = os.path.join("output", "_feedback_loop", f"misses_{use_case_id}.jsonl")
    if os.path.exists(feedback_file):
        records = []
        with open(feedback_file, "r") as f:
            for line in f:
                try:
                    records.append(json.loads(line.strip()))
                except json.JSONDecodeError:
                    continue

        if records:
            # Summary metrics
            total = len(records)
            unresolved = sum(1 for r in records if not r.get("resolved"))
            col1, col2, col3 = st.columns(3)
            col1.metric("Total Misses", total)
            col2.metric("Unresolved", unresolved)
            col3.metric("Resolved", total - unresolved)

            # Breakdown by severity
            st.markdown("#### By Severity")
            severities = {}
            for r in records:
                sev = r.get("severity", "UNKNOWN")
                severities[sev] = severities.get(sev, 0) + 1
            for sev, count in sorted(severities.items()):
                st.markdown(f"- **{sev}**: {count}")

            # Detail table
            st.markdown("#### Miss Details")
            for r in records:
                status_icon = "RESOLVED" if r.get("resolved") else "OPEN"
                with st.expander(f"[{r.get('severity', '')}] {r.get('description', '')[:80]} - {status_icon}"):
                    st.markdown(f"**Agent:** {r.get('agent_name', '')}  ")
                    st.markdown(f"**Category:** {r.get('category', '')}  ")
                    st.markdown(f"**Expected:** {r.get('expected_outcome', '')}  ")
                    st.markdown(f"**Actual:** {r.get('actual_outcome', '')}  ")
                    if r.get("root_cause"):
                        st.markdown(f"**Root Cause:** {r.get('root_cause', '')}  ")
                    if r.get("remediation"):
                        st.markdown(f"**Remediation:** {r.get('remediation', '')}  ")
                    if r.get("user_feedback"):
                        st.markdown(f"**User Feedback:** {r.get('user_feedback', '')}  ")
        else:
            st.success("No misses recorded for this use case.")
    else:
        st.info("No feedback data available. Misses will be recorded as the pipeline runs.")

    # User feedback form
    st.markdown("---")
    st.markdown("### Submit Feedback")
    with st.form("feedback_form"):
        agent_name = st.selectbox("Agent", [a["name"] for a in DELIVERY_AGENTS] if DELIVERY_AVAILABLE else ["general"])
        feedback_text = st.text_area("Feedback", placeholder="Describe what needs improvement...")
        severity = st.select_slider("Severity", options=["LOW", "MEDIUM", "HIGH", "CRITICAL"])
        submitted = st.form_submit_button("Submit Feedback")

        if submitted and feedback_text:
            if FEEDBACK_AVAILABLE:
                fb = FeedbackLoop(config or {}, platform="generic")
                fb.record_user_feedback(
                    workflow_id="manual",
                    use_case_id=use_case_id,
                    agent_name=agent_name,
                    feedback_text=feedback_text,
                    severity=severity,
                )
                st.success("Feedback recorded successfully.")
            else:
                st.warning("Feedback module not available.")


def _render_pipeline_status(use_case_id: str, uc_dir: str):
    """Render the agent pipeline status."""
    st.markdown("### Agent Pipeline Status")

    agents = [
        ("Assessment & Discovery", "assessment_discovery"),
        ("Data Architect", "data_architect"),
        ("Data Modeling", "data_modeling"),
        ("Senior Data Engineering", "senior_data_engineering"),
        ("Quality Engineering", "quality_engineering"),
        ("BSA", "bsa"),
        ("Review & Summary", "review_summary"),
    ]

    # Check which artifacts exist
    files_present = set()
    for root, _, fnames in os.walk(uc_dir):
        for f in fnames:
            files_present.add(f)

    has_summary = "delivery_summary.md" in files_present
    has_ddl = "ddl_complete.sql" in files_present
    has_tests = "test_suite.py" in files_present
    has_sdlc = "sdlc_artifacts.md" in files_present

    for i, (display, name) in enumerate(agents, 1):
        # Simple heuristic: if final artifacts exist, all agents completed
        if has_summary:
            st.markdown(f"**{i}. {display}** - COMPLETED")
        else:
            st.markdown(f"**{i}. {display}** - PENDING")

    st.markdown("---")
    st.markdown("### Generated Artifacts")
    for root, _, fnames in os.walk(uc_dir):
        for f in sorted(fnames):
            fpath = os.path.join(root, f)
            size = os.path.getsize(fpath)
            rel = os.path.relpath(fpath, uc_dir)
            st.markdown(f"- `{rel}` ({size:,} bytes)")


def _render_pipeline_launcher(config: Optional[Dict], output_dir: str):
    """Render a pipeline launcher for running the delivery pipeline."""
    st.markdown("---")
    st.markdown("### Launch Multi-Agent Delivery Pipeline")

    if not DELIVERY_AVAILABLE:
        st.warning("Delivery module not available. Ensure multi_agent_delivery.py is in the app directory.")
        return

    with st.form("launch_pipeline"):
        use_case_id = st.text_input("Use Case ID", placeholder="UC-2026-001")
        use_case_name = st.text_input("Use Case Name", placeholder="Customer Analytics Pipeline")
        platform = st.selectbox("Platform", ["databricks", "postgresql", "generic"])
        submitted = st.form_submit_button("Launch Pipeline")

        if submitted and use_case_id:
            st.info(f"Launching delivery pipeline for {use_case_id}...")
            try:
                orchestrator = MultiAgentDeliveryOrchestrator(
                    config=config or {},
                    platform=platform,
                    output_dir=output_dir,
                )
                use_case_data = {
                    "use_case_id": use_case_id,
                    "use_case_name": use_case_name or use_case_id,
                    "description": "",
                    "source_systems": [],
                    "source_tables": [],
                    "source_columns": [],
                    "target_tables": [],
                    "functional_requirements": [],
                    "nonfunctional_requirements": [],
                    "data_quality_rules": [],
                    "transformation_rules": [],
                    "stakeholders": [],
                }
                results = orchestrator.execute(
                    use_case_id=use_case_id,
                    use_case_data=use_case_data,
                )
                if results["status"] == "COMPLETED":
                    st.success("Pipeline completed successfully! Refresh to view artifacts.")
                else:
                    st.error(f"Pipeline failed: {results.get('errors', [])}")
            except Exception as e:
                st.error(f"Pipeline execution failed: {e}")


# Standalone entry point
if __name__ == "__main__":
    st.set_page_config(
        page_title="NiData - Artifact Viewer",
        page_icon="📊",
        layout="wide",
    )
    st.title("NiData Multi-Agent Delivery Artifacts")
    render_artifact_viewer()
