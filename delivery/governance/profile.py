"""Build the risk profile: pack defaults, then the organization's appetite, then the tree.

The three layers (ADR 0017):

1. **Pack defaults** come from the policy file (each check's severity, the
   quarantine clock, the Sandbox life) and from the sensitivity types (each
   type's default masking).
2. **Appetite** is one of three overlays in the pack's ``appetites.yaml``,
   chosen once per installation. It may loosen a default, within the floors.
3. **Tree outcome** is the overlay of the outcome the project's answers reach.
   Where it and the appetite both set a value, the stricter one wins.

Then the floors are applied. A layer that tries to loosen one fails with the
layer and the setting named. The floors are the protections that hold in every
domain: a government identifier is removed, nothing keeps a column in clear by
default, and the check a pack marks ``floor: true`` keeps blocking promotion.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cache
from typing import Any

from pydantic import ValidationError

from delivery.contracts.governance import Severity
from delivery.contracts.risk_profile import (
    Overlay,
    QuarantineClock,
    ResolvedQuarantineClock,
    RiskProfile,
)
from delivery.domains import PackError, active_pack_id, load_pack, read_pack_yaml
from delivery.domains.facts import load_facts
from delivery.governance.classification import (
    GOVERNMENT_ID,
    MaskStrategy,
    Sensitivity,
    SensitivityType,
    load_sensitivity_types,
)
from delivery.governance.policy import check_ids, load_policy
from delivery.governance.tree import Tree, load_tree, walk

APPETITE_VARIABLE = "DELIVERY_APPETITE"
APPETITES = ("conservative", "balanced", "exploratory")
DEFAULT_APPETITE = "balanced"
APPETITES_FILE = "appetites.yaml"

# Any sensitivity type at this level, as a key in ``mask_default``.
_SENSITIVITY_KEYS = {level.value: level for level in Sensitivity}

# Stricter masking has the higher rank. KEEP is never a default.
_MASK_RANK = {
    MaskStrategy.REMOVE: 5,
    MaskStrategy.REDACT: 4,
    MaskStrategy.LAST4: 3,
    MaskStrategy.YEAR_ONLY: 2,
    MaskStrategy.HASH: 1,
    MaskStrategy.KEEP: 0,
}


class ProfileError(PackError):
    """An appetite, an outcome or a configured value cannot be applied."""


# --- what is configured -------------------------------------------------------------


def configured_appetite(config: Mapping[str, Any] | None = None, env=None) -> str:
    """``DELIVERY_APPETITE``, else ``governance.appetite`` in the config, else balanced."""
    env = os.environ if env is None else env
    chosen = (
        env.get(APPETITE_VARIABLE, "").strip()
        or str(((config or {}).get("governance") or {}).get("appetite") or "").strip()
        or DEFAULT_APPETITE
    )
    if chosen not in APPETITES:
        raise ProfileError(f"appetite {chosen!r} is not one of: {', '.join(APPETITES)}.")
    return chosen


def load_appetites(pack_id: str | None = None) -> dict[str, Overlay]:
    """The three appetite overlays of a pack. ``balanced`` must be empty."""
    pack_id = pack_id or active_pack_id()
    where = f"{pack_id}/{APPETITES_FILE}"
    data = read_pack_yaml(APPETITES_FILE, pack_id)
    missing = [name for name in APPETITES if name not in data]
    unknown = [name for name in data if name not in APPETITES]
    if missing or unknown:
        raise ProfileError(
            f"{where} must define exactly {', '.join(APPETITES)}"
            + (f"; missing {', '.join(missing)}" if missing else "")
            + (f"; unknown {', '.join(unknown)}" if unknown else "")
            + "."
        )
    overlays = {}
    for name in APPETITES:
        try:
            overlays[name] = Overlay.model_validate(data[name] or {})
        except ValidationError as error:
            raise ProfileError(f"{where}: {name} is not valid:\n{error}") from error
    if not overlays[DEFAULT_APPETITE].is_empty():
        raise ProfileError(f"{where}: balanced must be empty; it is the policy file as written.")
    return overlays


# --- the settings and how layers change them ---------------------------------------------


class _Settings:
    """The mutable working copy a profile is built in."""

    def __init__(self, policy: Mapping[str, Any], types: tuple[SensitivityType, ...]):
        self.check_ids = check_ids(policy)
        self.types = {entry.code: entry for entry in types}
        self.check_severity = {
            rule["id"]: Severity(rule["severity"]) for rule in policy["checks"]
        }
        self.mask_default = {entry.code: entry.strategy for entry in types}
        quarantine = policy.get("quarantine") or {}
        self.acknowledge = int(quarantine.get("acknowledge_within_days", 3))
        self.resolve = int(quarantine.get("resolve_within_days", 14))
        self.sandbox_expiry_days = int(policy["sandbox_expiry_days"])
        self.keep_in_clear_allowed = dict.fromkeys(self.types, True)
        self.required_facts: list[str] = []
        self.floor_checks = {rule["id"] for rule in policy["checks"] if rule.get("floor")}

    def _codes(self, key: str, where: str) -> list[str]:
        if key in _SENSITIVITY_KEYS:
            level = _SENSITIVITY_KEYS[key]
            return [code for code, entry in self.types.items() if entry.sensitivity is level]
        if key not in self.types:
            raise ProfileError(
                f"{where}: {key!r} is not a sensitivity type of this pack "
                f"(known: {', '.join(sorted(self.types))})."
            )
        return [key]

    def _check_ids(self, key: str, where: str) -> list[str]:
        if key == "*":
            return list(self.check_ids)
        if key not in self.check_ids:
            raise ProfileError(f"{where}: {key!r} is not a check in the policy.")
        return [key]

    def refuse_loosened_floors(self, overlay: Overlay, where: str) -> None:
        """An overlay may not even ask to loosen a floor, whichever layer it is."""
        for key, name in overlay.mask_default.items():
            if name == MaskStrategy.KEEP.value:
                raise ProfileError(f"{where}: KEEP cannot be a default (mask_default {key}).")
            if name == MaskStrategy.REMOVE.value or name not in MaskStrategy.__members__:
                continue
            if GOVERNMENT_ID in self._codes(key, where):
                raise ProfileError(
                    f"{where}: mask_default for {GOVERNMENT_ID} must stay REMOVE."
                )
        for key, severity in overlay.check_severity.items():
            if severity is Severity.ADVISORY:
                floored = sorted(set(self._check_ids(key, where)) & self.floor_checks)
                if floored:
                    raise ProfileError(
                        f"{where}: {', '.join(floored)} must keep blocking promotion (floor: true)."
                    )

    def apply(self, overlay: Overlay, where: str, *, stricter_only: bool) -> None:
        """Lay ``overlay`` on top. With ``stricter_only`` a looser value is ignored."""
        self.refuse_loosened_floors(overlay, where)
        for key, severity in overlay.check_severity.items():
            for check in self._check_ids(key, where):
                if stricter_only and severity is Severity.ADVISORY:
                    continue
                self.check_severity[check] = severity
        for key, name in overlay.mask_default.items():
            if name not in MaskStrategy.__members__:
                raise ProfileError(f"{where}: {name!r} is not a masking strategy.")
            strategy = MaskStrategy(name)
            for code in self._codes(key, where):
                current = self.mask_default[code]
                if stricter_only and _MASK_RANK[strategy] < _MASK_RANK[current]:
                    continue
                self.mask_default[code] = strategy
        clock, strict = overlay.quarantine, stricter_only
        self.acknowledge = self._days(self.acknowledge, clock.acknowledge_within_days, strict)
        self.resolve = self._days(self.resolve, clock.resolve_within_days, strict)
        self.sandbox_expiry_days = self._days(
            self.sandbox_expiry_days, overlay.sandbox_expiry_days, stricter_only
        )
        for key, allowed in overlay.keep_in_clear_allowed.items():
            for code in self._codes(key, where):
                if stricter_only and allowed:
                    continue
                self.keep_in_clear_allowed[code] = allowed
        for fact in overlay.required_facts:
            if fact not in self.required_facts:
                self.required_facts.append(fact)

    @staticmethod
    def _days(current: int, proposed: int | None, stricter_only: bool) -> int:
        if proposed is None:
            return current
        return min(current, proposed) if stricter_only else proposed

    def check_floors(self, where: str) -> None:
        """Raise if a layer loosened a protection that holds in every domain."""
        government_id = self.mask_default.get(GOVERNMENT_ID, MaskStrategy.REMOVE)
        if government_id is not MaskStrategy.REMOVE:
            raise ProfileError(f"{where}: mask_default for {GOVERNMENT_ID} must stay REMOVE.")
        kept = sorted(code for code, s in self.mask_default.items() if s is MaskStrategy.KEEP)
        if kept:
            raise ProfileError(
                f"{where}: KEEP cannot be a default (mask_default {', '.join(kept)})."
            )
        loosened = sorted(
            check
            for check in self.floor_checks
            if self.check_severity[check] is not Severity.BLOCKS_PROMOTION
        )
        if loosened:
            raise ProfileError(
                f"{where}: {', '.join(loosened)} must keep blocking promotion (floor: true)."
            )


# --- resolving ---------------------------------------------------------------------------


def _tree_for(pack_id: str, tree_id: str | None) -> Tree | None:
    chosen = tree_id or load_pack(pack_id).project_tree
    return load_tree(chosen, pack_id) if chosen else None


def resolve_profile(
    policy: Mapping[str, Any] | None = None,
    *,
    appetite: str | None = None,
    answers: Mapping[str, str] | None = None,
    tree_id: str | None = None,
    pack_id: str | None = None,
) -> RiskProfile:
    """The profile for an appetite and, when ``answers`` is given, a walk of the tree.

    With ``answers`` ``None`` no tree is consulted and the profile is the pack
    defaults under the appetite. With answers that stop short of an outcome,
    the profile says so (``complete`` false) and applies no outcome.

    The first call for a pack resolves every appetite and every outcome of its
    tree, so a bad overlay fails at load and not on the project that selects it.
    """
    pack_id = pack_id or active_pack_id()
    if policy is None:
        _pack_validated(pack_id)
    return _resolve(policy, appetite=appetite, answers=answers, tree_id=tree_id, pack_id=pack_id)


def _resolve(
    policy: Mapping[str, Any] | None,
    *,
    appetite: str | None,
    answers: Mapping[str, str] | None,
    tree_id: str | None,
    pack_id: str,
) -> RiskProfile:
    policy = policy or load_policy(pack_id)
    appetite = appetite or configured_appetite()
    pack = load_pack(pack_id)
    settings = _Settings(policy, load_sensitivity_types(pack_id))

    settings.apply(load_appetites(pack_id)[appetite], f"appetite {appetite}", stricter_only=False)
    settings.check_floors(f"appetite {appetite}")

    tree = _tree_for(pack_id, tree_id) if answers is not None else None
    walked = walk(tree, answers) if tree is not None else None
    outcome = tree.outcomes[walked.outcome] if walked is not None and walked.outcome else None
    if outcome is not None:
        where = f"outcome {walked.outcome} of tree {tree.id}"
        settings.apply(outcome.overlay, where, stricter_only=True)
        settings.check_floors(where)

    return RiskProfile(
        pack=pack.id,
        pack_version=pack.version,
        policy_version=int(policy["version"]),
        appetite=appetite,
        tree_id=tree.id if tree else None,
        tree_version=tree.version if tree else None,
        answers=walked.path if walked else [],
        outcome=walked.outcome if walked else None,
        outcome_label=outcome.label if outcome else "",
        complete=walked.complete if walked else True,
        check_severity=settings.check_severity,
        mask_default={code: s.value for code, s in settings.mask_default.items()},
        quarantine=ResolvedQuarantineClock(
            acknowledge_within_days=settings.acknowledge, resolve_within_days=settings.resolve
        ),
        sandbox_expiry_days=settings.sandbox_expiry_days,
        keep_in_clear_allowed=settings.keep_in_clear_allowed,
        required_facts=settings.required_facts,
    )


def tree_answers(intake: Any, pack_id: str | None = None) -> dict[str, str] | None:
    """The tree questions the intake answers, from its domain facts.

    Each node of the pack's tree is a fact with the same id. ``None`` when the
    pack has no tree or no node is answered, so the tree is not consulted.
    """
    pack_id = pack_id or active_pack_id()
    tree = _tree_for(pack_id, None)
    if tree is None:
        return None
    facts = intake.governance.domain_facts
    answers = {node: str(facts[node]) for node in tree.nodes if facts.get(node) is not None}
    return answers or None


def profile_for(
    intake: Any, appetite: str | None = None, config: Mapping[str, Any] | None = None
) -> RiskProfile:
    """The profile of one intake under the shipped policy.

    The organization layer is ``appetite``, else the configured one. The
    project layer is the intake's own tree answers, when it has any.
    """
    appetite = appetite or configured_appetite(config)
    answers = tree_answers(intake)
    if answers is None:
        return shipped_profile(appetite)
    return resolve_profile(appetite=appetite, answers=answers)


@cache
def shipped_profile(appetite: str | None = None) -> RiskProfile:
    """The profile of the shipped policy under an appetite, no tree, built once."""
    return resolve_profile(appetite=appetite or configured_appetite())


def configured_profile(config: Mapping[str, Any] | None = None) -> RiskProfile:
    """The profile this installation runs under: the shipped policy and its appetite.

    Every service path that reads a column decision, a quarantine date or an
    expiry outside a run goes through this, so the wizard, the Quarantine page
    and the runner agree.
    """
    return shipped_profile(configured_appetite(config))


@cache
def _pack_validated(pack_id: str) -> bool:
    validate_pack_profiles(pack_id)
    return True


def validate_pack_profiles(pack_id: str | None = None) -> list[str]:
    """Resolve every appetite and every tree outcome of a pack. Returns the outcomes tried.

    ``resolve_profile`` runs this once per pack, and the pack tests call it directly.
    """
    pack_id = pack_id or active_pack_id()
    tried = []
    for appetite in APPETITES:
        _resolve(None, appetite=appetite, answers=None, tree_id=None, pack_id=pack_id)
    tree = _tree_for(pack_id, None)
    if tree is not None:
        for outcome_id in tree.outcomes:
            answers = _answers_reaching(tree, outcome_id)
            for appetite in APPETITES:
                _resolve(None, appetite=appetite, answers=answers, tree_id=None, pack_id=pack_id)
            tried.append(outcome_id)
        _check_tree_questions_are_facts(tree, pack_id)
    _check_every_fact_is_asked(tree, pack_id)
    return tried


def _check_tree_questions_are_facts(tree: Tree, pack_id: str) -> None:
    """Every node of the tree is a choice fact whose options are the node's answers.

    The intake records tree answers as domain facts (ADR 0018), so a node the
    pack's ``facts.yaml`` does not declare could never be answered.
    """
    facts = load_facts(pack_id).by_id
    for node_id, node in tree.nodes.items():
        where = f"tree {tree.id}, node {node_id!r}"
        fact = facts.get(node_id)
        if fact is None:
            raise ProfileError(f"{where}: {pack_id}/facts.yaml declares no fact with this id.")
        if fact.kind != "choice":
            raise ProfileError(f"{where}: the fact must be a choice, not {fact.kind}.")
        answers = {option.answer for option in node.options}
        if set(fact.values) != answers:
            raise ProfileError(
                f"{where}: the fact's options ({', '.join(fact.values)}) must be the node's "
                f"answers ({', '.join(sorted(answers))})."
            )


def _check_every_fact_is_asked(tree: Tree | None, pack_id: str) -> None:
    """A fact is asked by a section of the wizard or by the tree, never by neither or both.

    The wizard renders ``facts.yaml`` (D5): a fact in a section is asked on its
    step, and a fact with no section is asked as the tree is walked. A fact
    that is neither could never be answered, and a tree question in a section
    would be asked twice.
    """
    nodes = set(tree.nodes) if tree is not None else set()
    for fact in load_facts(pack_id).facts:
        where = f"{pack_id}/facts.yaml, fact {fact.id!r}"
        if fact.section is None and fact.id not in nodes:
            raise ProfileError(
                f"{where}: no section asks it and it is not a question of the tree."
            )
        if fact.section is not None and fact.id in nodes:
            raise ProfileError(
                f"{where}: it is a question of the tree, so it may not also be in a section."
            )


def _answers_reaching(tree: Tree, outcome_id: str) -> dict[str, str]:
    """One set of answers that reaches ``outcome_id``. The tree has no cycles."""

    def search(node_id: str, chosen: dict[str, str]) -> dict[str, str] | None:
        for option in tree.nodes[node_id].options:
            trial = {**chosen, node_id: option.answer}
            if option.outcome == outcome_id:
                return trial
            if option.next is not None and (found := search(option.next, trial)) is not None:
                return found
        return None

    found = search(tree.start, {})
    if found is None:  # parse_tree rejects an outcome nothing leads to
        raise ProfileError(f"no answers reach outcome {outcome_id!r} in tree {tree.id}")
    return found


# --- explaining a profile to a person ---------------------------------------------------------

# How a masking default reads on a screen.
_MASK_WORDS = {
    MaskStrategy.REMOVE: "left out of the design",
    MaskStrategy.REDACT: "replaced with a fixed marker",
    MaskStrategy.HASH: "one-way hashed",
    MaskStrategy.YEAR_ONLY: "reduced to the year",
    MaskStrategy.LAST4: "reduced to the last four characters",
    MaskStrategy.KEEP: "kept in clear",
}
_SEVERITY_WORDS = {
    Severity.ADVISORY: "worth doing",
    Severity.BLOCKS_PROMOTION: "needed before promotion",
}


@dataclass(frozen=True)
class Answered:
    """One step of the path through the tree, in the words the person saw.

    ``value`` is what the intake stores; ``answer`` is the label of that option
    in the pack's facts, which is what the screen showed.
    """

    node: str
    question: str
    answer: str
    value: str


@dataclass(frozen=True)
class Change:
    """One setting the appetite or the outcome moved away from the pack default."""

    setting: str
    default: str
    applied: str


@dataclass(frozen=True)
class ProfileExplanation:
    """A profile as the review page shows it: where it came from and what it changed."""

    pack_label: str
    pack_version: int
    appetite: str
    outcome_label: str
    complete: bool
    pending_question: str | None
    path: list[Answered] = field(default_factory=list)
    changes: list[Change] = field(default_factory=list)


def pack_defaults(pack_id: str | None = None) -> RiskProfile:
    """The profile of the pack's policy file as written: the balanced appetite, no tree."""
    return _resolve(None, appetite=DEFAULT_APPETITE, answers=None, tree_id=None, pack_id=pack_id)


def explain_profile(profile: RiskProfile) -> ProfileExplanation:
    """Say, in words, which answers produced ``profile`` and what it changed from the defaults.

    The defaults are the pack's policy file under the balanced appetite. Every
    difference is listed with the setting named the way the screen names it,
    whichever layer moved it.
    """
    pack = load_pack(profile.pack)
    policy = load_policy(profile.pack)
    titles = {rule["id"]: rule["title"] for rule in policy["checks"]}
    labels = {entry.code: entry.label for entry in load_sensitivity_types(profile.pack)}
    baseline = pack_defaults(profile.pack)

    changes: list[Change] = []
    for check, severity in profile.check_severity.items():
        before = baseline.check_severity.get(check)
        if before is not None and before is not severity:
            changes.append(
                Change(titles.get(check, check), _SEVERITY_WORDS[before], _SEVERITY_WORDS[severity])
            )
    for code, strategy in profile.mask_default.items():
        before = baseline.mask_default.get(code)
        if before is not None and before != strategy:
            changes.append(
                Change(
                    f"Default for an undecided {labels.get(code, code).lower()} column",
                    _MASK_WORDS[MaskStrategy(before)],
                    _MASK_WORDS[MaskStrategy(strategy)],
                )
            )
    clock, was = profile.quarantine, baseline.quarantine
    if clock.acknowledge_within_days != was.acknowledge_within_days:
        changes.append(
            Change(
                "Days to acknowledge a quarantined column",
                str(was.acknowledge_within_days),
                str(clock.acknowledge_within_days),
            )
        )
    if clock.resolve_within_days != was.resolve_within_days:
        changes.append(
            Change(
                "Days to decide on a quarantined column",
                str(was.resolve_within_days),
                str(clock.resolve_within_days),
            )
        )
    if profile.sandbox_expiry_days != baseline.sandbox_expiry_days:
        changes.append(
            Change(
                "Days a Sandbox project lives",
                str(baseline.sandbox_expiry_days),
                str(profile.sandbox_expiry_days),
            )
        )
    for code, allowed in profile.keep_in_clear_allowed.items():
        before = baseline.keep_in_clear_allowed.get(code)
        if before is not None and before != allowed:
            changes.append(
                Change(
                    f"A {labels.get(code, code).lower()} column may be kept in clear",
                    "yes" if before else "no",
                    "yes" if allowed else "no",
                )
            )
    if profile.required_facts != baseline.required_facts:
        changes.append(
            Change(
                "Facts required before promotion",
                ", ".join(baseline.required_facts) or "none",
                ", ".join(profile.required_facts) or "none",
            )
        )

    path: list[Answered] = []
    pending_question = None
    if profile.tree_id is not None:
        tree = load_tree(profile.tree_id, profile.pack)
        facts = load_facts(profile.pack).by_id
        for step in profile.answers:
            fact = facts.get(step.node)
            labels = {o.value: o.label for o in fact.options} if fact else {}
            path.append(
                Answered(
                    step.node,
                    tree.nodes[step.node].question,
                    labels.get(step.answer, step.answer),
                    step.answer,
                )
            )
        walked = walk(tree, {step.node: step.answer for step in profile.answers})
        if walked.pending is not None:
            pending_question = tree.nodes[walked.pending].question

    return ProfileExplanation(
        pack_label=pack.label,
        pack_version=pack.version,
        appetite=profile.appetite,
        outcome_label=profile.outcome_label,
        complete=profile.complete,
        pending_question=pending_question,
        path=path,
        changes=changes,
    )


__all__ = [
    "APPETITES",
    "APPETITE_VARIABLE",
    "DEFAULT_APPETITE",
    "Answered",
    "Change",
    "Overlay",
    "ProfileError",
    "ProfileExplanation",
    "QuarantineClock",
    "RiskProfile",
    "configured_appetite",
    "configured_profile",
    "explain_profile",
    "load_appetites",
    "pack_defaults",
    "profile_for",
    "resolve_profile",
    "shipped_profile",
    "tree_answers",
    "validate_pack_profiles",
]
