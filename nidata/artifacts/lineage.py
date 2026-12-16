"""The lineage graph, written twice from one source.

``graph.json`` is the machine-readable form, in the format the graph explorer
loads. The Mermaid diagram is the human-readable form, embedded in the spec.
Both are rendered from the same ``LineageGraph``, and ``parse_mermaid`` reads
the diagram back so validation can prove they agree.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

LAYER_ORDER = ("source", "bronze", "silver", "gold")
# Every layer not named here is a target table.
_NODE_TYPE = {"file": "SOURCE_FILE", "source": "SOURCE_TABLE"}


@dataclass(frozen=True)
class LineageGraph:
    use_case_id: str
    nodes: tuple[str, ...]  # "layer.table", in first-seen order
    edges: tuple[tuple[str, str], ...]  # (from, to), in first-seen order

    def edge_set(self) -> set[tuple[str, str]]:
        return set(self.edges)


def build_graph(use_case_id: str, engineering: dict[str, Any]) -> LineageGraph:
    """Nodes and edges from the engineering agent's lineage chains, deduplicated.

    An uploaded file comes first, upstream of the source table read from it.
    """
    nodes: dict[str, None] = {}
    edges: dict[tuple[str, str], None] = {}
    for origin in engineering.get("file_origins", []):
        nodes.setdefault(origin["file"])
        nodes.setdefault(origin["source"])
        edges.setdefault((origin["file"], origin["source"]))
    for chain in engineering["lineage_chains"]:
        hops = [chain[layer] for layer in LAYER_ORDER]
        for node in hops:
            nodes.setdefault(node)
        for pair in zip(hops, hops[1:], strict=False):
            edges.setdefault(pair)
    return LineageGraph(use_case_id, tuple(nodes), tuple(edges))


def to_graph_json(graph: LineageGraph) -> str:
    """The graph in the explorer's format: typed nodes and FEEDS_INTO edges."""
    nodes = []
    for node in graph.nodes:
        layer, _, table = node.partition(".")
        nodes.append(
            {
                "node_id": node,
                "node_type": _NODE_TYPE.get(layer, "TARGET_TABLE"),
                "node_name": table,
                "attributes": {"layer": layer},
                "agent_source": "senior_data_engineering",
            }
        )
    edges = [
        {
            "edge_id": f"E-{position:04d}",
            "source_node_id": source,
            "target_node_id": target,
            "edge_type": "FEEDS_INTO",
            "weight": 1.0,
            "attributes": {},
            "discovered_by": "senior_data_engineering",
        }
        for position, (source, target) in enumerate(graph.edges, 1)
    ]
    document = {"use_case_id": graph.use_case_id, "nodes": nodes, "edges": edges}
    return json.dumps(document, indent=2) + "\n"


def to_mermaid(graph: LineageGraph) -> str:
    """A left-to-right flowchart. Node ids are positional, labels are the node names."""
    ids = {node: f"n{position}" for position, node in enumerate(graph.nodes)}
    lines = ["flowchart LR"]
    lines += [f'    {ids[node]}["{node}"]' for node in graph.nodes]
    lines += [f"    {ids[source]} --> {ids[target]}" for source, target in graph.edges]
    return "\n".join(lines)


_NODE_LINE = re.compile(r'^\s*(n\d+)\["(.+)"\]\s*$')
_EDGE_LINE = re.compile(r"^\s*(n\d+)\s*-->\s*(n\d+)\s*$")


def parse_mermaid(diagram: str) -> tuple[set[str], set[tuple[str, str]]]:
    """Read node names and edges back out of a diagram written by ``to_mermaid``."""
    labels: dict[str, str] = {}
    edge_ids: list[tuple[str, str]] = []
    for line in diagram.splitlines():
        if node := _NODE_LINE.match(line):
            labels[node.group(1)] = node.group(2)
        elif edge := _EDGE_LINE.match(line):
            edge_ids.append((edge.group(1), edge.group(2)))
    return set(labels.values()), {(labels[a], labels[b]) for a, b in edge_ids}


def parse_graph_json(text: str) -> tuple[set[str], set[tuple[str, str]]]:
    """Node names and edges from a ``graph.json`` document."""
    document = json.loads(text)
    nodes = {node["node_id"] for node in document["nodes"]}
    edges = {(edge["source_node_id"], edge["target_node_id"]) for edge in document["edges"]}
    return nodes, edges
