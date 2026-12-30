"""Agent prompts, shipped as package data so both targets load them the same way.

No agent calls a model today. The prompts are kept with the agents they
describe, for the optional enrichment step in slice U10.
"""

from __future__ import annotations

from importlib import resources


def load_prompt(filename: str) -> str:
    """The text of one prompt file. Raises FileNotFoundError if it is missing."""
    return resources.files(__name__).joinpath(filename).read_text(encoding="utf-8")


def prompt_files() -> list[str]:
    """Names of every prompt file in the package."""
    return sorted(
        entry.name for entry in resources.files(__name__).iterdir() if entry.name.endswith(".txt")
    )
