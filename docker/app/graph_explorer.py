"""
NiData Graph Explorer
=====================
Three-tab interactive visualisation of the agent knowledge graph.

  Tab 1 — Interactive Explorer : streamlit-agraph (fallbacks: pyvis → plotly)
  Tab 2 — Lineage View         : graphviz via st.graphviz_chart()
  Tab 3 — Impact Analysis      : plotly bar chart + impact ripple network

Entry point:
    from graph_explorer import render_graph_explorer
    render_graph_explorer(use_case_id, config)

Graph data is sourced (in priority order):
  1. Loaded from docker/output/{use_case_id}/graph.json  (preferred — full edges)
  2. Built from PostgreSQL via DATABASE_URL → build_graph_from_use_case_data()
  3. Empty-state UI shown with guidance to run the pipeline
"""

import math
import os
from typing import Dict, List, Optional, Tuple

import streamlit as st

# ── Optional rendering libraries ─────────────────────────────────────────────
try:
    from streamlit_agraph import agraph, Node as ANode, Edge as AEdge, Config as AConfig
    AGRAPH_AVAILABLE = True
except ImportError:
    AGRAPH_AVAILABLE = False

try:
    from pyvis.network import Network as PyvisNetwork
    import streamlit.components.v1 as _st_components
    PYVIS_AVAILABLE = True
except ImportError:
    PYVIS_AVAILABLE = False

try:
    import plotly.graph_objects as go
    PLOTLY_AVAILABLE = True
except ImportError:
    PLOTLY_AVAILABLE = False

# ── Graph layer imports ───────────────────────────────────────────────────────
try:
    from agent_knowledge_graph import (
        AgentKnowledgeGraph,
        GraphNode,
        GraphEdge,
        NodeType,
        EdgeType,
        build_graph_from_use_case_data,
    )
    from graph_query_layer import (
        GraphQueryLayer,
        TraversalDirection,
        ImpactSeverity,
    )
    GRAPH_AVAILABLE = True
except ImportError:
    GRAPH_AVAILABLE = False

# ── Visual constants ──────────────────────────────────────────────────────────

NODE_COLORS: Dict[str, str] = {
    "USE_CASE":       "#FF6B6B",
    "SOURCE_SYSTEM":  "#4ECDC4",
    "SOURCE_TABLE":   "#45B7D1",
    "SOURCE_COLUMN":  "#96CEB4",
    "TARGET_TABLE":   "#FECA57",
    "TARGET_COLUMN":  "#FF9FF3",
    "TRANSFORMATION": "#54A0FF",
    "DQ_RULE":        "#A29BFE",
    "STAKEHOLDER":    "#FF9F43",
    "REPORT":         "#74B9FF",
    "BUSINESS_UNIT":  "#B2BEC3",
    "REQUIREMENT":    "#00CEC9",
    "CONSTRAINT":     "#E17055",
}

SEVERITY_ORDER = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"]
SEVERITY_COLORS: Dict[str, str] = {
    "CRITICAL": "#FF4757",
    "HIGH":     "#FF6348",
    "MEDIUM":   "#FFA502",
    "LOW":      "#2ED573",
    "INFO":     "#70A1FF",
}

_NODE_SIZE_BASE  = 10
_NODE_SIZE_SCALE = 0.07   # completeness_score * scale — keeps nodes compact


# ── Node/edge helpers ─────────────────────────────────────────────────────────

def _ntype(node: "GraphNode") -> str:
    return node.node_type.value if hasattr(node.node_type, "value") else str(node.node_type)


def _etype(edge: "GraphEdge") -> str:
    return edge.edge_type.value if hasattr(edge.edge_type, "value") else str(edge.edge_type)


def _node_color(node: "GraphNode") -> str:
    return NODE_COLORS.get(_ntype(node), "#95A5A6")


def _node_size(node: "GraphNode") -> float:
    return _NODE_SIZE_BASE + node.completeness_score * _NODE_SIZE_SCALE


def _truncate(text: str, max_len: int = 20) -> str:
    return text if len(text) <= max_len else text[: max_len - 1] + "…"


def _sev_value(sev) -> str:
    if isinstance(sev, str):
        return sev
    return sev.value if hasattr(sev, "value") else str(sev)


# ── Graph loading ─────────────────────────────────────────────────────────────

def _load_graph(
    use_case_id: str,
    config: Optional[Dict] = None,
) -> Optional["AgentKnowledgeGraph"]:
    """
    Try to materialise an AgentKnowledgeGraph for a use case.

    Strategy:
      1. Load from output/{use_case_id}/graph.json  (richer artifact — preferred)
      2. Build from PostgreSQL (DATABASE_URL or config.database.url)
    """
    if not GRAPH_AVAILABLE:
        return None

    # ── 1. Load from serialised JSON (preferred — full edges + metadata) ──────
    for candidate in [
        os.path.join("output", use_case_id, "graph.json"),
        os.path.join("..", "output", use_case_id, "graph.json"),
    ]:
        if os.path.exists(candidate):
            try:
                return AgentKnowledgeGraph.from_json(open(candidate).read())
            except Exception:
                pass

    # ── 2. Fall back to DB build ───────────────────────────────────────────────
    db_url = (
        ((config or {}).get("database") or {}).get("url")
        or os.environ.get("DATABASE_URL", "")
    )
    if db_url:
        data = _fetch_use_case_from_db(use_case_id, db_url)
        if data:
            try:
                return build_graph_from_use_case_data(use_case_id, data)
            except Exception:
                pass

    return None


def _fetch_use_case_from_db(use_case_id: str, db_url: str) -> Optional[Dict]:
    try:
        import psycopg2
        import psycopg2.extras

        conn = psycopg2.connect(db_url)
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

        cur.execute("SELECT * FROM use_case_master WHERE use_case_id = %s", (use_case_id,))
        row = cur.fetchone()
        if not row:
            cur.close()
            conn.close()
            return None

        uc = dict(row)
        for key, sql in [
            ("source_systems",             "SELECT * FROM source_systems WHERE use_case_id = %s"),
            ("source_tables",              "SELECT * FROM source_tables WHERE use_case_id = %s"),
            ("source_columns",             "SELECT * FROM source_columns WHERE use_case_id = %s"),
            ("target_tables",              "SELECT * FROM target_tables WHERE use_case_id = %s"),
            ("target_columns",             "SELECT * FROM target_columns WHERE use_case_id = %s"),
            ("functional_requirements",    "SELECT * FROM functional_requirements WHERE use_case_id = %s"),
            ("nonfunctional_requirements", "SELECT * FROM nonfunctional_requirements WHERE use_case_id = %s"),
            ("data_quality_rules",         "SELECT * FROM data_quality_rules WHERE use_case_id = %s"),
            ("transformation_rules",       "SELECT * FROM transformation_rules WHERE use_case_id = %s"),
            ("stakeholders",               "SELECT * FROM stakeholders WHERE use_case_id = %s"),
        ]:
            try:
                cur.execute(sql, (use_case_id,))
                uc[key] = [dict(r) for r in cur.fetchall()]
            except Exception:
                uc[key] = []

        cur.close()
        conn.close()
        return uc
    except Exception:
        return None


# ── Public entry point ────────────────────────────────────────────────────────

def render_graph_explorer(
    use_case_id: str,
    config: Optional[Dict] = None,
) -> None:
    """
    Render the three-tab graph explorer for a use case.
    Called from streamlit_artifact_viewer._render_artifact_tabs().
    """
    if not GRAPH_AVAILABLE:
        st.error(
            "Graph modules unavailable. "
            "Ensure `agent_knowledge_graph.py` and `graph_query_layer.py` are importable."
        )
        return

    with st.spinner("Loading knowledge graph…"):
        graph = _load_graph(use_case_id, config)

    if graph is None or not graph.nodes:
        st.info(
            "No graph data found for **" + use_case_id + "**.\n\n"
            "Run the multi-agent delivery pipeline to populate the knowledge graph, "
            "or ensure `DATABASE_URL` is configured so graph data can be loaded from PostgreSQL."
        )
        return

    query_layer = GraphQueryLayer(graph)

    # ── Header metrics row ────────────────────────────────────────────────────
    type_counts: Dict[str, int] = {}
    for n in graph.nodes.values():
        k = _ntype(n)
        type_counts[k] = type_counts.get(k, 0) + 1

    avg_completeness = (
        sum(n.completeness_score for n in graph.nodes.values()) / len(graph.nodes)
        if graph.nodes else 0.0
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Nodes", len(graph.nodes))
    m2.metric("Edges", len(graph.edges))
    m3.metric("Node Types", len(type_counts))
    m4.metric("Avg Completeness", f"{avg_completeness:.0f}%")

    # ── Three tabs ────────────────────────────────────────────────────────────
    tab1, tab2, tab3 = st.tabs([
        "🕸️  Interactive Explorer",
        "🔀  Lineage View",
        "💥  Impact Analysis",
    ])

    with tab1:
        _render_interactive(graph, query_layer)
    with tab2:
        _render_lineage(graph, query_layer)
    with tab3:
        _render_impact(graph, query_layer)


# ─────────────────────────────────────────────────────────────────────────────
# TAB 1 — Interactive Explorer
# ─────────────────────────────────────────────────────────────────────────────

def _render_interactive(
    graph: "AgentKnowledgeGraph",
    query_layer: "GraphQueryLayer",
) -> None:
    st.markdown("### Interactive Graph Explorer")

    all_types = sorted({_ntype(n) for n in graph.nodes.values()})

    # Default "story view": hide column-level and ancillary nodes so the
    # data-flow narrative (sources → transforms → targets → reports) is clear.
    _STORY_VIEW_TYPES = {
        "USE_CASE", "SOURCE_SYSTEM", "SOURCE_TABLE",
        "TRANSFORMATION", "TARGET_TABLE", "REPORT", "BUSINESS_UNIT",
    }
    default_types = [t for t in all_types if t in _STORY_VIEW_TYPES]

    col_ctrl, col_graph = st.columns([1, 3])

    with col_ctrl:
        st.markdown("**Filters**")
        view_preset = st.radio(
            "View preset",
            ["Story view", "Full graph"],
            index=0,
            key="ge_preset",
            horizontal=True,
        )
        if view_preset == "Story view":
            effective_default = default_types
        else:
            effective_default = all_types

        selected_types = st.multiselect(
            "Node types",
            options=all_types,
            default=effective_default,
            key="ge_types",
        )
        focus_labels = ["(show all)"] + [
            f"{n.node_name} [{_ntype(n)}]"
            for n in sorted(graph.nodes.values(), key=lambda x: x.node_name)
        ]
        focus_choice = st.selectbox(
            "Focus node (expand neighbours)",
            focus_labels,
            key="ge_focus",
        )
        max_hops = st.slider("Max hops from focus", 1, 5, 2, key="ge_hops")

    # Build filtered visible sets
    if focus_choice != "(show all)":
        focus_name = focus_choice.split(" [")[0]
        focus_node = next(
            (n for n in graph.nodes.values() if n.node_name == focus_name), None
        )
        if focus_node:
            result = query_layer.traverse_multi_hop(
                focus_node.node_id,
                max_hops=max_hops,
                direction=TraversalDirection.BIDIRECTIONAL,
            )
            visible_ids = set(result.visited_nodes)
        else:
            visible_ids = set(graph.nodes)
    else:
        visible_ids = set(graph.nodes)

    visible_nodes = [
        n for n in graph.nodes.values()
        if n.node_id in visible_ids and _ntype(n) in selected_types
    ]
    visible_id_set = {n.node_id for n in visible_nodes}
    visible_edges = [
        e for e in graph.edges.values()
        if e.source_node_id in visible_id_set and e.target_node_id in visible_id_set
    ]

    with col_graph:
        focus_suffix = (
            f" · focused on _{focus_choice}_" if focus_choice != "(show all)" else ""
        )
        st.caption(
            f"Showing **{len(visible_nodes)}** nodes · **{len(visible_edges)}** edges"
            + focus_suffix
        )

        if AGRAPH_AVAILABLE:
            _render_agraph(visible_nodes, visible_edges)
        elif PYVIS_AVAILABLE:
            _render_pyvis(visible_nodes, visible_edges)
        elif PLOTLY_AVAILABLE:
            _render_plotly_network(visible_nodes, visible_edges)
        else:
            st.warning(
                "No graph rendering library found. Install one:\n"
                "```\npip install streamlit-agraph\n# or\npip install pyvis\n```"
            )
            _render_node_table(visible_nodes)

    # ── Legend ────────────────────────────────────────────────────────────────
    _render_node_legend()

    # ── Node detail card ──────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown("#### Node Details")
    detail_labels = [
        f"{n.node_name} [{_ntype(n)}]"
        for n in sorted(visible_nodes, key=lambda x: x.node_name)
    ]
    chosen = st.selectbox("Select node to inspect", ["—"] + detail_labels, key="ge_detail")
    if chosen != "—":
        chosen_name = chosen.split(" [")[0]
        node = next((n for n in visible_nodes if n.node_name == chosen_name), None)
        if node:
            _render_node_card(node, graph)


def _render_agraph(
    nodes: List["GraphNode"],
    edges: List["GraphEdge"],
) -> None:
    # Only render inline edge labels when the graph is small enough to read them
    show_edge_labels = len(edges) < 25
    a_nodes = [
        ANode(
            id=n.node_id,
            label=_truncate(n.node_name),
            color=_node_color(n),
            size=_node_size(n),
            title=(
                f"{_ntype(n)}: {n.node_name}\n"
                f"Completeness: {n.completeness_score:.0f}%\n"
                f"Constraints ✓ {len(n.constraints_satisfied)} "
                f"✗ {len(n.constraints_violated)}"
            ),
            labelPosition="bottom",
        )
        for n in nodes
    ]
    a_edges = [
        AEdge(
            source=e.source_node_id,
            target=e.target_node_id,
            label=_etype(e) if show_edge_labels else "",
            color="#adb5bd",
        )
        for e in edges
    ]
    cfg = AConfig(
        width="100%",
        height=720,
        directed=True,
        physics=True,
        hierarchical=False,
        nodeHighlightBehavior=True,
        highlightColor="#F7F7F7",
        collapsible=False,
        link={"renderLabel": show_edge_labels, "strokeWidth": 1.5},
        node={"fontSize": 10, "highlightFontSize": 12},
    )
    agraph(nodes=a_nodes, edges=a_edges, config=cfg)


def _render_pyvis(
    nodes: List["GraphNode"],
    edges: List["GraphEdge"],
) -> None:
    show_labels = len(edges) < 25
    net = PyvisNetwork(
        height="750px", width="100%", directed=True,
        bgcolor="#0F172A", font_color="#E2E8F0",
    )
    net.set_options("""{
      "physics": {
        "enabled": true,
        "solver": "forceAtlas2Based",
        "forceAtlas2Based": {
          "gravitationalConstant": -120,
          "centralGravity": 0.01,
          "springLength": 180,
          "springConstant": 0.08,
          "damping": 0.4,
          "avoidOverlap": 0.9
        },
        "minVelocity": 0.75,
        "stabilization": {"iterations": 150}
      },
      "edges": {
        "arrows": {"to": {"enabled": true, "scaleFactor": 0.5}},
        "color": {"color": "#475569", "highlight": "#94A3B8"},
        "smooth": {"type": "cubicBezier", "roundness": 0.4},
        "width": 1.2,
        "font": {"size": 9, "color": "#94A3B8", "strokeWidth": 0}
      },
      "nodes": {
        "font": {"size": 10, "face": "Inter, Arial", "color": "#E2E8F0"},
        "borderWidth": 1.5,
        "shadow": {"enabled": true, "size": 6, "x": 2, "y": 2}
      },
      "interaction": {
        "hover": true,
        "tooltipDelay": 100,
        "navigationButtons": true,
        "keyboard": {"enabled": true}
      }
    }""")
    for n in nodes:
        net.add_node(
            n.node_id,
            label=_truncate(n.node_name),
            color=_node_color(n),
            size=_node_size(n),
            title=(
                f"<b>{_ntype(n)}</b><br>{n.node_name}<br>"
                f"Completeness: {n.completeness_score:.0f}%"
            ),
        )
    for e in edges:
        net.add_edge(
            e.source_node_id,
            e.target_node_id,
            label=_etype(e) if show_labels else "",
            title=_etype(e),
        )
    html = net.generate_html(notebook=False)
    _st_components.html(html, height=760, scrolling=False)


def _render_plotly_network(
    nodes: List["GraphNode"],
    edges: List["GraphEdge"],
) -> None:
    """Plotly fallback: nodes laid out in concentric rings grouped by type."""
    type_groups: Dict[str, List["GraphNode"]] = {}
    for n in nodes:
        type_groups.setdefault(_ntype(n), []).append(n)

    positions: Dict[str, Tuple[float, float]] = {}
    for ring_idx, (_, group) in enumerate(sorted(type_groups.items())):
        r = (ring_idx + 1) * 2.8
        for i, n in enumerate(group):
            angle = (2 * math.pi * i) / max(len(group), 1)
            positions[n.node_id] = (r * math.cos(angle), r * math.sin(angle))

    ex, ey = [], []
    for e in edges:
        if e.source_node_id in positions and e.target_node_id in positions:
            x0, y0 = positions[e.source_node_id]
            x1, y1 = positions[e.target_node_id]
            ex += [x0, x1, None]
            ey += [y0, y1, None]

    traces = [go.Scatter(
        x=ex, y=ey, mode="lines",
        line=dict(width=0.8, color="#636e72"),
        hoverinfo="none", showlegend=False,
    )]

    for ntype, group in sorted(type_groups.items()):
        xs = [positions[n.node_id][0] for n in group if n.node_id in positions]
        ys = [positions[n.node_id][1] for n in group if n.node_id in positions]
        hovers = [
            f"{n.node_name}<br>Type: {ntype}<br>Completeness: {n.completeness_score:.0f}%"
            for n in group if n.node_id in positions
        ]
        traces.append(go.Scatter(
            x=xs, y=ys,
            mode="markers+text",
            name=ntype,
            marker=dict(
                size=[_node_size(n) for n in group if n.node_id in positions],
                color=NODE_COLORS.get(ntype, "#95A5A6"),
                line=dict(width=1, color="white"),
            ),
            text=[_truncate(n.node_name) for n in group if n.node_id in positions],
            textposition="top center",
            textfont=dict(size=9),
            hovertext=hovers,
            hoverinfo="text",
        ))

    fig = go.Figure(
        data=traces,
        layout=go.Layout(
            showlegend=True,
            hovermode="closest",
            paper_bgcolor="#0E1117",
            plot_bgcolor="#0E1117",
            font=dict(color="white"),
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            height=580,
            margin=dict(l=20, r=20, t=20, b=20),
            legend=dict(bgcolor="#1A1A2E", bordercolor="#636e72", borderwidth=1),
        ),
    )
    st.plotly_chart(fig, use_container_width=True)


def _render_node_table(nodes: List["GraphNode"]) -> None:
    rows = [
        {
            "ID": n.node_id,
            "Type": _ntype(n),
            "Name": n.node_name,
            "Completeness": f"{n.completeness_score:.0f}%",
        }
        for n in nodes
    ]
    st.dataframe(rows, use_container_width=True, hide_index=True)


def _render_node_legend() -> None:
    st.markdown("**Node type legend**")
    items = list(NODE_COLORS.items())
    cols = st.columns(min(len(items), 7))
    for i, (ntype, color) in enumerate(items):
        with cols[i % len(cols)]:
            st.markdown(
                f'<span style="display:inline-block;width:11px;height:11px;'
                f'background:{color};border-radius:50%;margin-right:4px;'
                f'vertical-align:middle"></span>'
                f'<small>{ntype}</small>',
                unsafe_allow_html=True,
            )


def _render_node_card(
    node: "GraphNode",
    graph: "AgentKnowledgeGraph",
) -> None:
    color = _node_color(node)
    st.markdown(
        f'<div style="border-left:4px solid {color};padding:10px 16px;'
        f'background:#1A1A2E;border-radius:4px;margin-bottom:12px">'
        f'<b style="color:{color}">{_ntype(node)}</b>'
        f'&nbsp;<span style="font-size:1.05em">{node.node_name}</span><br>'
        f'<small style="color:#B2BEC3">ID: {node.node_id}</small>'
        f'</div>',
        unsafe_allow_html=True,
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("Completeness", f"{node.completeness_score:.0f}%")
    c2.metric("Constraints ✓", len(node.constraints_satisfied))
    c3.metric("Constraints ✗", len(node.constraints_violated))

    if node.attributes:
        with st.expander("Attributes"):
            st.json(node.attributes)

    out_edges = graph.get_edges_from(node.node_id)
    in_edges  = graph.get_edges_to(node.node_id)
    if out_edges or in_edges:
        with st.expander(f"Connections  ({len(out_edges)} out · {len(in_edges)} in)"):
            for e in out_edges:
                tgt = graph.get_node(e.target_node_id)
                tgt_name = tgt.node_name if tgt else e.target_node_id
                st.markdown(f"→ **{_etype(e)}** → {tgt_name}")
            for e in in_edges:
                src = graph.get_node(e.source_node_id)
                src_name = src.node_name if src else e.source_node_id
                st.markdown(f"← **{_etype(e)}** ← {src_name}")


# ─────────────────────────────────────────────────────────────────────────────
# TAB 2 — Lineage View
# ─────────────────────────────────────────────────────────────────────────────

def _render_lineage(
    graph: "AgentKnowledgeGraph",
    query_layer: "GraphQueryLayer",
) -> None:
    st.markdown("### Lineage View")
    st.caption(
        "Select any node to trace its data lineage. "
        "The graph renders as a directed acyclic diagram (Graphviz)."
    )

    # Sort: source nodes first for sensible default
    sorted_nodes = sorted(
        graph.nodes.values(),
        key=lambda n: (
            0 if "SOURCE" in _ntype(n) else
            1 if _ntype(n) == "USE_CASE" else 2,
            n.node_name,
        ),
    )
    option_labels = [f"{n.node_name} [{_ntype(n)}]" for n in sorted_nodes]

    col_a, col_b, col_c = st.columns([3, 1, 1])
    with col_a:
        chosen_label = st.selectbox("Start node", option_labels, key="lv_node")
    with col_b:
        direction_choice = st.selectbox(
            "Direction",
            ["BIDIRECTIONAL", "DOWNSTREAM", "UPSTREAM"],
            key="lv_dir",
        )
    with col_c:
        max_hops = st.slider("Max hops", 1, 8, 4, key="lv_hops")

    if st.button("Trace Lineage", type="primary", key="lv_run"):
        chosen_name = chosen_label.split(" [")[0]
        start_node = next(
            (n for n in sorted_nodes if n.node_name == chosen_name), None
        )
        if not start_node:
            st.error("Node not found.")
            return

        direction = TraversalDirection(direction_choice)
        with st.spinner("Tracing lineage…"):
            result = query_layer.traverse_multi_hop(
                start_node.node_id,
                max_hops=max_hops,
                direction=direction,
            )

        st.success(
            f"Found **{len(result.visited_nodes)}** nodes across "
            f"**{result.total_hops}** hops · **{len(result.paths)}** paths"
        )

        # ── Graphviz DAG ──────────────────────────────────────────────────────
        dot_src = _build_lineage_dot(result, graph, start_node.node_id)
        st.graphviz_chart(dot_src, use_container_width=True)

        # ── Discovered paths ──────────────────────────────────────────────────
        if result.paths:
            st.markdown("#### Discovered Paths")
            max_show = 25
            for i, path in enumerate(result.paths[:max_show], 1):
                node_names = []
                for nid in path:
                    n = graph.get_node(nid)
                    node_names.append(n.node_name if n else nid)
                st.markdown(f"**Path {i}:** " + " → ".join(node_names))
            if len(result.paths) > max_show:
                st.caption(f"…and {len(result.paths) - max_show} more paths")

        # ── Node type breakdown ───────────────────────────────────────────────
        if result.node_types_found:
            st.markdown("#### Node Types in Traversal")
            type_rows = [
                {"Type": k, "Count": v}
                for k, v in sorted(result.node_types_found.items(), key=lambda x: -x[1])
            ]
            st.dataframe(type_rows, use_container_width=True, hide_index=True)

        # ── Edge types traversed ──────────────────────────────────────────────
        if result.edge_types_traversed:
            st.markdown(
                "**Edge types:** " +
                " · ".join(f"`{et}`" for et in sorted(result.edge_types_traversed))
            )


def _build_lineage_dot(
    result: "TraversalResult",
    graph: "AgentKnowledgeGraph",
    start_node_id: str,
) -> str:
    """Build a Graphviz DOT string from a TraversalResult."""
    lines = [
        "digraph lineage {",
        '  rankdir=LR;',
        '  graph [bgcolor="#0E1117" fontname=Arial splines=ortho];',
        '  node [shape=box style="filled,rounded" fontname=Arial fontsize=10 '
        '        fontcolor=white penwidth=0];',
        '  edge [fontname=Arial fontsize=8 fontcolor="#B2BEC3" color="#636e72"];',
    ]

    visited_set = set(result.visited_nodes)

    for node_id in result.visited_nodes:
        node = graph.get_node(node_id)
        if not node:
            continue
        color  = NODE_COLORS.get(_ntype(node), "#95A5A6")
        label  = _truncate(node.node_name, 28).replace('"', '\\"')
        border = 'penwidth=3 color="white"' if node_id == start_node_id else ""
        lines.append(
            f'  "{node_id}" [label="{label}\\n({_ntype(node)})" '
            f'fillcolor="{color}" {border}];'
        )

    added: set = set()
    for node_id in result.visited_nodes:
        for edge in graph.get_edges_from(node_id):
            if edge.target_node_id in visited_set:
                key = (edge.source_node_id, edge.target_node_id, _etype(edge))
                if key not in added:
                    added.add(key)
                    elabel = _etype(edge).replace('"', '\\"')
                    lines.append(
                        f'  "{edge.source_node_id}" -> "{edge.target_node_id}" '
                        f'[label="{elabel}"];'
                    )

    lines.append("}")
    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────────────────────
# TAB 3 — Impact Analysis
# ─────────────────────────────────────────────────────────────────────────────

def _render_impact(
    graph: "AgentKnowledgeGraph",
    query_layer: "GraphQueryLayer",
) -> None:
    st.markdown("### Impact Analysis")
    st.caption(
        "Select a node and change type to discover which downstream nodes, "
        "reports, and business units would be affected."
    )

    sorted_nodes = sorted(graph.nodes.values(), key=lambda n: n.node_name)
    option_labels = [f"{n.node_name} [{_ntype(n)}]" for n in sorted_nodes]

    col_a, col_b = st.columns([3, 1])
    with col_a:
        chosen_label = st.selectbox("Node to change", option_labels, key="ia_node")
    with col_b:
        change_type = st.selectbox(
            "Change type", ["MODIFY", "DELETE", "ADD"], key="ia_change"
        )

    change_desc = st.text_input(
        "Describe the change (optional)",
        placeholder="e.g. Rename column trade_id to transaction_id",
        key="ia_desc",
    )

    if not st.button("Run Impact Analysis", type="primary", key="ia_run"):
        return

    chosen_name = chosen_label.split(" [")[0]
    start_node = next((n for n in sorted_nodes if n.node_name == chosen_name), None)
    if not start_node:
        st.error("Node not found.")
        return

    description = change_desc or f"{change_type} on {chosen_name}"
    with st.spinner("Analysing impact…"):
        assessment = query_layer.analyze_impact(
            start_node.node_id,
            change_type=change_type,
            change_description=description,
        )

    overall_sev = _sev_value(assessment.severity)
    sev_color   = SEVERITY_COLORS.get(overall_sev, "#95A5A6")

    # ── Severity banner ───────────────────────────────────────────────────────
    st.markdown(
        f'<div style="border-left:4px solid {sev_color};padding:8px 14px;'
        f'background:#1A1A2E;border-radius:4px;margin-bottom:14px">'
        f'<b style="color:{sev_color}">Overall Severity: {overall_sev}</b>'
        f'&nbsp;·&nbsp;Risk Score: <b>{assessment.risk_score:.1f} / 10</b>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # ── Key metrics ───────────────────────────────────────────────────────────
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Impacted Nodes",   len(assessment.impacted_nodes))
    m2.metric("Impacted Reports", len(assessment.impacted_reports))
    m3.metric("Business Units",   len(assessment.impacted_business_units))
    m4.metric("Lineage Paths",    len(assessment.affected_lineage_paths))

    if not PLOTLY_AVAILABLE:
        st.warning("Install plotly for charts: `pip install plotly`")
    else:
        col_bar, col_net = st.columns([1, 2])

        with col_bar:
            _render_severity_bar(assessment)

        with col_net:
            if assessment.impacted_nodes:
                _render_impact_network(assessment, graph, start_node)

    # ── Impacted nodes table ──────────────────────────────────────────────────
    if assessment.impacted_nodes:
        st.markdown("#### Impacted Nodes")

        def _sort_key(item):
            sev = _sev_value(item.get("severity", "INFO"))
            try:
                return SEVERITY_ORDER.index(sev)
            except ValueError:
                return 99

        rows = []
        for item in sorted(assessment.impacted_nodes, key=_sort_key):
            sev      = _sev_value(item.get("severity", "INFO"))
            node_obj = graph.get_node(item.get("node_id", ""))
            rows.append({
                "Node":        item.get("node_name", item.get("node_id", "")),
                "Type":        item.get("node_type", ""),
                "Severity":    sev,
                "Hops":        item.get("hop_distance", "—"),
                "Remediation": "Yes" if item.get("remediation_required") else "No",
                "Completeness": (
                    f"{node_obj.completeness_score:.0f}%"
                    if node_obj else "—"
                ),
            })
        st.dataframe(rows, use_container_width=True, hide_index=True)

    # ── Recommendations ───────────────────────────────────────────────────────
    if assessment.mitigation_recommendations:
        st.markdown("#### Mitigation Recommendations")
        for rec in assessment.mitigation_recommendations:
            st.markdown(f"- {rec}")

    # ── Impacted business units ───────────────────────────────────────────────
    if assessment.impacted_business_units:
        st.markdown(
            "**Affected business units:** "
            + " · ".join(f"`{bu}`" for bu in assessment.impacted_business_units)
        )


def _render_severity_bar(assessment: "ImpactAssessment") -> None:
    """Horizontal bar chart of impacted node counts by severity."""
    sev_counts = {s: 0 for s in SEVERITY_ORDER}
    for item in assessment.impacted_nodes:
        sev = _sev_value(item.get("severity", "INFO"))
        if sev in sev_counts:
            sev_counts[sev] += 1

    # Only show severities with >0 count
    labels  = [s for s in SEVERITY_ORDER if sev_counts[s] > 0]
    values  = [sev_counts[s] for s in labels]
    colors  = [SEVERITY_COLORS[s] for s in labels]

    if not labels:
        st.info("No impacted nodes found.")
        return

    fig = go.Figure(go.Bar(
        y=labels,
        x=values,
        orientation="h",
        marker_color=colors,
        text=values,
        textposition="outside",
        textfont=dict(color="white"),
    ))
    fig.update_layout(
        title=dict(text="Nodes by Severity", font=dict(color="white", size=13)),
        xaxis_title="Count",
        paper_bgcolor="#0E1117",
        plot_bgcolor="#0E1117",
        font=dict(color="white"),
        height=260,
        margin=dict(l=20, r=50, t=40, b=20),
        yaxis=dict(categoryorder="array", categoryarray=SEVERITY_ORDER[::-1]),
        xaxis=dict(gridcolor="#2D2D2D"),
    )
    st.plotly_chart(fig, use_container_width=True)


def _render_impact_network(
    assessment: "ImpactAssessment",
    graph: "AgentKnowledgeGraph",
    start_node: "GraphNode",
) -> None:
    """Plotly scatter showing start node + impacted nodes coloured by severity."""

    # Build position map: start node at centre, impacted nodes in radial rings
    hop_map  = {start_node.node_id: 0}
    sev_map  = {start_node.node_id: "START"}
    hop_groups: Dict[int, List[str]] = {}

    for item in assessment.impacted_nodes:
        nid = item.get("node_id", "")
        hop = item.get("hop_distance", 1)
        sev = _sev_value(item.get("severity", "INFO"))
        hop_map[nid]  = hop
        sev_map[nid]  = sev
        hop_groups.setdefault(hop, []).append(nid)

    positions: Dict[str, Tuple[float, float]] = {start_node.node_id: (0.0, 0.0)}
    for hop, nids in hop_groups.items():
        r = hop * 2.4
        for i, nid in enumerate(nids):
            angle = (2 * math.pi * i) / max(len(nids), 1)
            positions[nid] = (r * math.cos(angle), r * math.sin(angle))

    # Edge traces from affected lineage paths
    ex, ey = [], []
    for path in assessment.affected_lineage_paths:
        for i in range(len(path) - 1):
            if path[i] in positions and path[i + 1] in positions:
                x0, y0 = positions[path[i]]
                x1, y1 = positions[path[i + 1]]
                ex += [x0, x1, None]
                ey += [y0, y1, None]

    traces = [go.Scatter(
        x=ex, y=ey, mode="lines",
        line=dict(width=0.8, color="#636e72"),
        hoverinfo="none", showlegend=False,
    )]

    # Node traces grouped by severity
    all_node_ids = [start_node.node_id] + [
        item.get("node_id", "")
        for item in assessment.impacted_nodes
        if item.get("node_id") and graph.get_node(item["node_id"])
    ]

    for group_sev in ["START"] + SEVERITY_ORDER:
        if group_sev == "START":
            subset_ids = [start_node.node_id]
            color      = "#FFFFFF"
            label      = "Changed node"
            symbol     = "star"
            size       = 18
        else:
            subset_ids = [
                nid for nid in all_node_ids
                if nid != start_node.node_id and sev_map.get(nid) == group_sev
            ]
            color  = SEVERITY_COLORS.get(group_sev, "#95A5A6")
            label  = group_sev
            symbol = "circle"
            size   = 12

        if not subset_ids:
            continue

        xs, ys, hovers, texts = [], [], [], []
        for nid in subset_ids:
            if nid not in positions:
                continue
            xs.append(positions[nid][0])
            ys.append(positions[nid][1])
            n = graph.get_node(nid)
            name = n.node_name if n else nid
            texts.append(_truncate(name, 16))
            hovers.append(
                f"{name}<br>"
                f"Type: {_ntype(n) if n else '—'}<br>"
                f"Severity: {sev_map.get(nid, '—')}<br>"
                f"Hop: {hop_map.get(nid, 0)}"
            )

        if not xs:
            continue

        traces.append(go.Scatter(
            x=xs, y=ys,
            mode="markers+text",
            name=label,
            marker=dict(
                size=size, color=color,
                symbol=symbol,
                line=dict(width=1, color="white"),
            ),
            text=texts,
            textposition="top center",
            textfont=dict(size=8, color="white"),
            hovertext=hovers,
            hoverinfo="text",
        ))

    fig = go.Figure(
        data=traces,
        layout=go.Layout(
            title=dict(text="Impact Ripple", font=dict(color="white", size=13)),
            showlegend=True,
            hovermode="closest",
            paper_bgcolor="#0E1117",
            plot_bgcolor="#0E1117",
            font=dict(color="white"),
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            height=260,
            margin=dict(l=10, r=10, t=40, b=10),
            legend=dict(
                bgcolor="#1A1A2E", bordercolor="#636e72",
                borderwidth=1, font=dict(size=10),
            ),
        ),
    )
    st.plotly_chart(fig, use_container_width=True)
