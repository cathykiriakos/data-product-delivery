"""Decision trees: a few questions whose answers pick a profile overlay.

A pack ships its trees under ``trees/``. A tree is small on purpose: one
question per node, each option leading to another node or to an outcome, no
loops. An outcome is a label shown to the person and an ``Overlay`` applied on
top of the appetite (see ``delivery.governance.profile``).

``parse_tree`` rejects a tree that could leave a person stranded: a start node
that does not exist, an option that points nowhere, a node nobody can reach, a
cycle, or an outcome no option leads to. ``walk`` follows recorded answers and
reports how far they got.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from importlib import resources

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from delivery.contracts.risk_profile import Overlay, TreeAnswer
from delivery.domains import PackError, active_pack_id, read_pack_yaml

TREE_FOLDER = "trees"

# Answers that mean the person does not know. They follow the option a node
# marks as cautious, so not knowing never takes the lighter branch.
UNSURE_ANSWERS = frozenset({"unsure", "not sure", "i don't know", "don't know", "unknown"})


class TreeError(PackError):
    """A tree file is not valid, or an answer does not fit its node."""


class Option(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: str = Field(min_length=1)
    next: str | None = None
    outcome: str | None = None
    cautious: bool = Field(
        default=False, description="The branch an unsure answer takes. At most one per node."
    )

    @model_validator(mode="after")
    def _leads_somewhere(self) -> Option:
        if (self.next is None) == (self.outcome is None):
            raise ValueError(f"option {self.answer!r} needs exactly one of `next` or `outcome`")
        return self


class Node(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1)
    help: str = ""
    options: list[Option] = Field(min_length=2)

    @model_validator(mode="after")
    def _options_are_distinct(self) -> Node:
        answers = [option.answer.strip().lower() for option in self.options]
        if len(answers) != len(set(answers)):
            raise ValueError("two options give the same answer")
        if sum(option.cautious for option in self.options) > 1:
            raise ValueError("only one option may be marked cautious")
        return self

    def cautious_option(self) -> Option | None:
        return next((option for option in self.options if option.cautious), None)


class Outcome(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=1)
    overlay: Overlay = Field(default_factory=Overlay)


class Tree(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    version: int = Field(ge=1)
    title: str = ""
    start: str
    nodes: dict[str, Node] = Field(min_length=1)
    outcomes: dict[str, Outcome] = Field(min_length=1)

    @model_validator(mode="after")
    def _well_formed(self) -> Tree:
        if self.start not in self.nodes:
            raise ValueError(f"start node {self.start!r} is not in `nodes`")
        for node_id, node in self.nodes.items():
            for option in node.options:
                if option.next is not None and option.next not in self.nodes:
                    raise ValueError(f"{node_id}: option {option.answer!r} points to no node")
                if option.outcome is not None and option.outcome not in self.outcomes:
                    raise ValueError(f"{node_id}: option {option.answer!r} points to no outcome")
        self._no_cycles_and_all_reachable()
        led_to = {o.outcome for node in self.nodes.values() for o in node.options if o.outcome}
        unused = sorted(set(self.outcomes) - led_to)
        if unused:
            raise ValueError(f"no option leads to outcome(s): {', '.join(unused)}")
        return self

    def _no_cycles_and_all_reachable(self) -> None:
        visiting: list[str] = []
        done: set[str] = set()

        def visit(node_id: str) -> None:
            if node_id in done:
                return
            if node_id in visiting:
                cycle = " -> ".join([*visiting[visiting.index(node_id) :], node_id])
                raise ValueError(f"the tree loops: {cycle}")
            visiting.append(node_id)
            for option in self.nodes[node_id].options:
                if option.next is not None:
                    visit(option.next)
            visiting.pop()
            done.add(node_id)

        visit(self.start)
        unreachable = sorted(set(self.nodes) - done)
        if unreachable:
            raise ValueError(f"no path reaches node(s): {', '.join(unreachable)}")


@dataclass(frozen=True)
class Walk:
    """How far a set of answers gets through a tree."""

    path: list[TreeAnswer] = field(default_factory=list)
    outcome: str | None = None
    pending: str | None = None  # the node waiting for an answer, when there is one

    @property
    def complete(self) -> bool:
        return self.outcome is not None


def _pick(node_id: str, node: Node, answer: str) -> Option:
    wanted = answer.strip().lower()
    for option in node.options:
        if option.answer.strip().lower() == wanted:
            return option
    if wanted in UNSURE_ANSWERS and (cautious := node.cautious_option()) is not None:
        return cautious
    choices = ", ".join(option.answer for option in node.options)
    raise TreeError(f"{answer!r} is not an answer to {node_id!r}. The options are: {choices}.")


def walk(tree: Tree, answers: Mapping[str, str]) -> Walk:
    """Follow ``answers`` (node id to answer text) from the start node.

    Stops at the first node with no answer. An unsure answer takes the node's
    cautious option. An answer that is not an option raises ``TreeError``.
    """
    path: list[TreeAnswer] = []
    node_id = tree.start
    while True:
        node = tree.nodes[node_id]
        if node_id not in answers:
            return Walk(path, None, node_id)
        option = _pick(node_id, node, answers[node_id])
        path.append(TreeAnswer(node=node_id, answer=option.answer))
        if option.outcome is not None:
            return Walk(path, option.outcome, None)
        node_id = option.next  # type: ignore[assignment]  # one of the two is set


def parse_tree(data: object, where: str) -> Tree:
    """Validate the contents of a tree file."""
    try:
        return Tree.model_validate(data)
    except ValidationError as error:
        raise TreeError(f"{where} is not valid:\n{error}") from error


def available_trees(pack_id: str | None = None) -> list[str]:
    """The tree ids a pack ships, sorted."""
    pack_id = pack_id or active_pack_id()
    folder = resources.files("delivery.domains").joinpath(pack_id, TREE_FOLDER)
    if not folder.is_dir():
        return []
    names = (entry.name for entry in folder.iterdir() if entry.name.endswith(".yaml"))
    return sorted(name.removesuffix(".yaml") for name in names)


def load_tree(tree_id: str, pack_id: str | None = None) -> Tree:
    """One tree of a pack, the active pack by default."""
    pack_id = pack_id or active_pack_id()
    where = f"{pack_id}/{TREE_FOLDER}/{tree_id}.yaml"
    tree = parse_tree(read_pack_yaml(f"{TREE_FOLDER}/{tree_id}.yaml", pack_id), where)
    if tree.id != tree_id:
        raise TreeError(f"{where} says its id is {tree.id!r}.")
    return tree


__all__ = [
    "UNSURE_ANSWERS",
    "Node",
    "Option",
    "Outcome",
    "Tree",
    "TreeError",
    "Walk",
    "available_trees",
    "load_tree",
    "parse_tree",
    "walk",
]
