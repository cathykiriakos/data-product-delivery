"""
Data Product Delivery artifact viewer
=================================

Streamlit page for visualizing multi-agent delivery artifacts.
Can be integrated into the main wizard or run standalone.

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
from pathlib import Path
from typing import Dict, List, Optional

import _bootstrap  # noqa: F401  (makes delivery importable from a checkout)

from delivery.pipeline import DELIVERY_AGENTS
from delivery.pipeline.events import (
    AgentFailed,
    AgentFinished,
    AgentStarted,
    ArtifactsWritten,
    PipelineFinished,
)
from delivery.persistence import UseCaseNotFound, open_repository
from delivery.pipeline.feedback import FeedbackLoop, FileFeedbackStore
from delivery.services.runs import run_stored

try:
    from graph_explorer import render_graph_explorer
    GRAPH_EXPLORER_AVAILABLE = True
except ImportError:
    GRAPH_EXPLORER_AVAILABLE = False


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
    tab_labels = [
        "Summary",
        "DDL Script",
        "Quality Assertions",
        "SDLC Artifacts",
        "Lineage",
        "Validation",
        "Feedback Loop",
        "Pipeline Status",
        "🕸️ Graph Explorer",
    ]
    tabs = st.tabs(tab_labels)

    # Tab 1: Executive Summary
    with tabs[0]:
        _render_markdown_file(uc_dir, "delivery_summary.md", "Executive Summary")

    # Tab 2: DDL Script
    with tabs[1]:
        _render_sql_file(uc_dir, "sql/ddl_complete.sql", "DDL Script")

    # Tab 3: Data quality assertions
    with tabs[2]:
        _render_sql_file(uc_dir, "tests/dq_assertions.sql", "Data Quality Assertions")
        _render_json_file(uc_dir, "tests/dq_assertions.json", "Assertion Index")

    # Tab 4: SDLC
    with tabs[3]:
        _render_markdown_file(uc_dir, "sdlc_artifacts.md", "SDLC Artifacts")

    # Tab 5: Lineage
    with tabs[4]:
        _render_json_file(uc_dir, "graph.json", "Lineage Graph")

    # Tab 6: Validation report and run record
    with tabs[5]:
        _render_json_file(uc_dir, "validation_report.json", "Validation Report")
        _render_json_file(uc_dir, "run_record.json", "Run Record")

    # Tab 7: Feedback Loop
    with tabs[6]:
        _render_feedback_loop(use_case_id, config)

    # Tab 8: Pipeline Status
    with tabs[7]:
        _render_pipeline_status(use_case_id, uc_dir)

    # Tab 9: Graph Explorer
    with tabs[8]:
        if GRAPH_EXPLORER_AVAILABLE:
            render_graph_explorer(use_case_id, config)
        else:
            st.warning(
                "Graph Explorer unavailable. "
                "Ensure `graph_explorer.py`, `agent_knowledge_graph.py`, "
                "and `graph_query_layer.py` are present in the app directory."
            )


def _render_markdown_file(uc_dir: str, rel_path: str, title: str):
    """Render a Markdown artifact."""
    filepath = os.path.join(uc_dir, rel_path)
    if os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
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
        with open(filepath, "r", encoding="utf-8") as f:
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


def _render_json_file(uc_dir: str, rel_path: str, title: str):
    """Render a JSON artifact with expandable tree."""
    filepath = os.path.join(uc_dir, rel_path)
    if os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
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

    store = open_repository(config, os.environ) or FileFeedbackStore()
    records = store.load_feedback(use_case_id)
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
        st.info("No feedback yet. Misses are recorded as the pipeline runs.")

    # User feedback form
    st.markdown("---")
    st.markdown("### Submit Feedback")
    with st.form("feedback_form"):
        agent_name = st.selectbox("Agent", [spec.name for spec in DELIVERY_AGENTS])
        feedback_text = st.text_area("Feedback", placeholder="Describe what needs improvement...")
        severity = st.select_slider("Severity", options=["LOW", "MEDIUM", "HIGH", "CRITICAL"])
        submitted = st.form_submit_button("Submit Feedback")

        if submitted and feedback_text:
            fb = FeedbackLoop(config or {}, store=open_repository(config, os.environ))
            fb.record_user_feedback(
                workflow_id="manual",
                use_case_id=use_case_id,
                agent_name=agent_name,
                feedback_text=feedback_text,
                severity=severity,
            )
            st.success("Feedback recorded successfully.")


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
    """Pick a stored use case and run the delivery pipeline on it."""
    st.markdown("---")
    st.markdown("### Generate a design")

    repository = open_repository(config, os.environ)
    if repository is None:
        st.info(
            "No database is configured, so there is no stored project to run. "
            "From a terminal, run multi_agent_delivery.py with --use-case-file."
        )
        return
    stored = [summary.use_case_id for summary in repository.list_use_cases()]
    if not stored:
        st.info("No project is stored yet. Submit one from Project intake first.")
        return

    col1, col2 = st.columns([2, 1])
    with col1:
        use_case_id = st.selectbox("Project", options=stored)
    with col2:
        platform = st.selectbox("Platform", ["postgres", "databricks"])

    if st.button("Generate", type="primary"):
        st.markdown("---")
        run_pipeline_with_progress(repository, use_case_id, platform, output_dir, config)


def run_pipeline_with_progress(
    repository,
    use_case_id: str,
    platform: str,
    output_dir: str,
    config: Optional[Dict],
):
    """Run the pipeline on a stored use case and render each event as it arrives.

    The run and its feedback are recorded in the repository.
    """
    status_widgets: Dict[str, object] = {}
    try:
        for event in run_stored(repository, use_case_id, platform, output_dir, config):
            if isinstance(event, AgentStarted):
                status_widgets[event.name] = st.status(f"{event.display}...", expanded=False)
            elif isinstance(event, AgentFinished):
                widget = status_widgets[event.name]
                widget.update(label=f"{event.display}: COMPLETE", state="complete")
                for warning in event.warnings:
                    widget.write(warning)
            elif isinstance(event, AgentFailed):
                status_widgets[event.name].update(
                    label=f"{event.display}: FAILED: {event.error}", state="error"
                )
            elif isinstance(event, ArtifactsWritten):
                st.json({k: v for k, v in event.manifest.items() if k != "files"})
            elif isinstance(event, PipelineFinished):
                if event.result.completed:
                    st.success(
                        f"Pipeline COMPLETED for {use_case_id}. Refresh page to browse artifacts."
                    )
                else:
                    st.error(f"Pipeline failed: {event.result.state.errors}")
    except UseCaseNotFound as error:
        st.error(str(error))
    except Exception as e:
        st.error(f"Pipeline execution failed: {e}")


# Standalone entry point
if __name__ == "__main__":
    st.set_page_config(
        page_title="Data Product Delivery - Artifact Viewer",
        page_icon="📊",
        layout="wide",
    )
    st.title("Delivery Artifacts")
    render_artifact_viewer()
