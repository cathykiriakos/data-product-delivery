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
        "Test Suite",
        "SDLC Artifacts",
        "Lineage",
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

    # Tab 8: Graph Explorer
    with tabs[7]:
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


def _load_use_case_from_db(use_case_id: str, db_url: str) -> Optional[Dict]:
    """Load a complete use case record from PostgreSQL."""
    try:
        import psycopg2
        import psycopg2.extras
        conn = psycopg2.connect(db_url)
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

        def _fetch(sql, params):
            cur.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]

        uc_rows = _fetch("SELECT * FROM use_case_master WHERE use_case_id = %s", (use_case_id,))
        if not uc_rows:
            cur.close(); conn.close()
            return None
        uc = dict(uc_rows[0])

        tables = {
            "source_systems":             "SELECT * FROM source_systems WHERE use_case_id = %s",
            "source_tables":              "SELECT * FROM source_tables WHERE use_case_id = %s",
            "source_columns":             "SELECT * FROM source_columns WHERE use_case_id = %s",
            "target_tables":              "SELECT * FROM target_tables WHERE use_case_id = %s",
            "target_columns":             "SELECT * FROM target_columns WHERE use_case_id = %s",
            "functional_requirements":    "SELECT * FROM functional_requirements WHERE use_case_id = %s",
            "nonfunctional_requirements": "SELECT * FROM nonfunctional_requirements WHERE use_case_id = %s",
            "data_quality_rules":         "SELECT * FROM data_quality_rules WHERE use_case_id = %s",
            "transformation_rules":       "SELECT * FROM transformation_rules WHERE use_case_id = %s",
            "stakeholders":               "SELECT * FROM stakeholders WHERE use_case_id = %s",
        }
        for key, sql in tables.items():
            try:
                uc[key] = _fetch(sql, (use_case_id,))
            except Exception:
                uc[key] = []

        cur.close(); conn.close()
        return uc
    except Exception:
        return None


def _list_use_cases_from_db(db_url: str) -> List[str]:
    """Return list of use_case_id values from the database."""
    try:
        import psycopg2
        conn = psycopg2.connect(db_url)
        cur = conn.cursor()
        cur.execute("SELECT use_case_id FROM use_case_master ORDER BY created_at DESC LIMIT 50")
        ids = [row[0] for row in cur.fetchall()]
        cur.close(); conn.close()
        return ids
    except Exception:
        return []


def _render_pipeline_launcher(config: Optional[Dict], output_dir: str):
    """Render a pipeline launcher for running the delivery pipeline."""
    st.markdown("---")
    st.markdown("### Launch Multi-Agent Delivery Pipeline")

    if not DELIVERY_AVAILABLE:
        st.warning("Delivery module not available. Ensure multi_agent_delivery.py is in the app directory.")
        return

    db_url = os.environ.get("DATABASE_URL", "")
    db_use_cases = _list_use_cases_from_db(db_url) if db_url else []

    col1, col2 = st.columns([2, 1])
    with col1:
        if db_use_cases:
            use_case_id = st.selectbox("Select Use Case from Database", options=db_use_cases)
        else:
            use_case_id = st.text_input("Use Case ID", placeholder="UC-CR-2026-001")
    with col2:
        platform = st.selectbox("Platform", ["postgresql", "databricks", "generic"])

    launch_clicked = st.button("Launch Pipeline", type="primary")

    if launch_clicked and use_case_id:
        # Load real use case data from DB (or fall back to minimal stub)
        use_case_data: Dict = {}
        if db_url:
            with st.spinner(f"Loading use case {use_case_id} from database..."):
                loaded = _load_use_case_from_db(use_case_id, db_url)
            if loaded:
                use_case_data = loaded
                row_counts = {k: len(v) for k, v in use_case_data.items() if isinstance(v, list)}
                st.success(f"Loaded use case data: {row_counts}")
            else:
                st.warning(f"Use case {use_case_id} not found in DB — running with minimal stub")

        if not use_case_data:
            use_case_data = {
                "use_case_id": use_case_id,
                "use_case_name": use_case_id,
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

        st.markdown("---")
        agent_display_names = [
            ("assessment_discovery",   "Assessment & Discovery"),
            ("data_architect",         "Data Architect"),
            ("data_modeling",          "Data Modeling"),
            ("senior_data_engineering","Senior Data Engineering"),
            ("quality_engineering",    "Quality Engineering"),
            ("bsa",                    "BSA"),
            ("review_summary",         "Review & Summary"),
        ]

        try:
            orchestrator = MultiAgentDeliveryOrchestrator(
                config=config or {},
                platform=platform,
                output_dir=output_dir,
            )

            # Import internals for step-by-step display
            from multi_agent_delivery import DELIVERY_AGENTS

            results_placeholder = st.empty()
            agent_statuses: Dict[str, str] = {}

            # Run each agent and show live progress
            import multi_agent_delivery as _mad
            import uuid as _uuid
            from multi_agent_delivery import DeliveryContext, DeliveryState, MissCategory, MissSeverity

            workflow_id = str(_uuid.uuid4())
            orchestrator.workflow_id = workflow_id
            orchestrator.feedback.load_from_file(use_case_id)

            context = DeliveryContext(
                workflow_id=workflow_id,
                use_case_id=use_case_id,
                state=DeliveryState.INITIALIZED,
                use_case_data=use_case_data,
                bi_metadata={},
                started_at=datetime.now().isoformat(),
            )

            pipeline_ok = True
            for agent_def in DELIVERY_AGENTS:
                agent_name = agent_def["name"]
                display = agent_def["display"]
                target_state = agent_def["state_on_complete"]

                agent_statuses[agent_name] = "running"
                with st.status(f"{display}...", expanded=False) as status_widget:
                    try:
                        agent_obj = orchestrator.agents[agent_name]
                        improvement = orchestrator.feedback.get_improvement_context(agent_name, use_case_id)
                        output = agent_obj.execute(context, orchestrator.config)
                        output = orchestrator._call_claude(agent_name, output, context)
                        context.agent_outputs[agent_name] = output
                        context.state = target_state
                        agent_statuses[agent_name] = "complete"
                        claude_tag = " (Claude-enhanced)" if output.get("_claude_enhanced") else ""
                        status_widget.update(label=f"{display} — COMPLETE{claude_tag}", state="complete")
                    except Exception as e:
                        agent_statuses[agent_name] = "error"
                        context.errors.append(f"{display}: {str(e)}")
                        context.state = DeliveryState.FAILED
                        status_widget.update(label=f"{display} — FAILED: {e}", state="error")
                        pipeline_ok = False
                        break

            if pipeline_ok:
                with st.spinner("Generating artifacts..."):
                    artifacts_manifest = orchestrator._generate_artifacts(context)
                    context.state = DeliveryState.COMPLETED
                context.completed_at = datetime.now().isoformat()
                st.success(f"Pipeline COMPLETED for {use_case_id}. Refresh page to browse artifacts.")
                if artifacts_manifest:
                    st.json({k: v for k, v in artifacts_manifest.items() if k != "files"})
            else:
                st.error(f"Pipeline failed: {context.errors}")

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
