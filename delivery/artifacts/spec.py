"""Render the Markdown documents from validated agent output, with templates.

The templates use strict undefined variables: a field a template names that the
contract does not provide is an error, not an empty string.
"""

from __future__ import annotations

from typing import Any

from jinja2 import Environment, PackageLoader, StrictUndefined

from delivery.artifacts.assertions import Assertion
from delivery.artifacts.dialect import Target
from delivery.artifacts.lineage import LineageGraph, to_mermaid
from delivery.governance import disclaimer

_ENVIRONMENT = Environment(
    loader=PackageLoader("delivery.artifacts", "templates"),
    autoescape=False,  # the output is Markdown, not HTML
    trim_blocks=True,
    lstrip_blocks=True,
    keep_trailing_newline=True,
    undefined=StrictUndefined,
)


def render_delivery_summary(
    use_case_id: str,
    target: Target,
    outputs: dict[str, dict[str, Any]],
    graph: LineageGraph,
    assertions: list[Assertion],
) -> str:
    return _ENVIRONMENT.get_template("delivery_summary.md.j2").render(
        use_case_id=use_case_id,
        dialect=target.dialect.value,
        discovery=outputs["assessment_discovery"],
        architect=outputs["data_architect"],
        modeling=outputs["data_modeling"],
        engineering=outputs["senior_data_engineering"],
        quality=outputs["quality_engineering"],
        bsa=outputs["bsa"],
        review=outputs["review_summary"],
        disclaimer=disclaimer(),
        lineage_diagram=to_mermaid(graph),
        lineage_nodes=len(graph.nodes),
        lineage_edges=len(graph.edges),
        assertions=[assertion.to_dict() for assertion in assertions],
    )


def render_sdlc_artifacts(use_case_id: str, bsa: dict[str, Any]) -> str:
    return _ENVIRONMENT.get_template("sdlc_artifacts.md.j2").render(
        use_case_id=use_case_id, bsa=bsa
    )


def mermaid_block(markdown: str) -> str:
    """The first Mermaid block in a Markdown document, without its fences."""
    start = markdown.index("```mermaid\n") + len("```mermaid\n")
    return markdown[start : markdown.index("\n```", start)]
