# ADR 0017: A risk profile is resolved from three layers and recorded on every run

Date: 2026-12-30
Status: Accepted

## Context

The policy file held one setting per fact: a check was always blocking or always advisory, a sensitivity type always had one default mask, the quarantine clock ran at one speed. The plan of 2026-12-30 asks for two things the single setting cannot give. An organization should be able to say how cautious it is as a whole (key decision KD2, the appetite), and a project should be able to answer a few questions and be treated according to its answers (the decision tree). Both must stop at the floors (KD3): a government identifier is always removed, keep-in-clear is never a default, and a check marked as a floor always blocks promotion.

## Decision

1. **Three layers, in order.** `delivery/governance/profile.py` builds a `RiskProfile` by starting from the pack defaults (the policy file and the sensitivity types), laying the organization appetite on top, then laying the project outcome on top of that. The appetite comes from `DELIVERY_APPETITE`, else `governance.appetite` in the config, else `balanced`. The pack ships the three appetites in `appetites.yaml`, and `balanced` must be empty so that the policy file as written is always one of the three.
2. **The appetite may loosen, the outcome may only tighten.** An appetite is a deliberate choice by whoever installs the platform, so `exploratory` may make a check advisory or slow the clock. A tree outcome is derived from a requester's answers, so it may only make things stricter: a looser severity, mask, clock or expiry in an outcome is ignored. Mask strictness is ranked REMOVE, REDACT, LAST4, YEAR_ONLY, HASH, KEEP.
3. **Floors are refused, not corrected.** An overlay in either layer that sets `GOVERNMENT_ID` to anything but REMOVE, makes KEEP a default, or makes a `floor: true` check advisory raises `ProfileError` naming the appetite or outcome, when the pack is loaded. Silently ignoring it would let a pack author believe a setting took effect. `restricted_columns_decided` is the first floored check.
4. **The tree is pack data.** `delivery/governance/tree.py` validates `trees/<id>.yaml` at load: the start node exists, every option leads to a node or an outcome, no node is unreachable, no path loops, and every outcome is led to. Each node has at most one option marked `cautious`; an answer of unsure, in any of its common spellings, takes it. Answers that stop short of an outcome give a profile with `complete` false and no outcome applied. The pack names its tree in `pack.yaml` as `project_tree`.
5. **The profile is recorded and carried, not re-derived.** The gap report (contract 3.0.0) and the run record (1.1.0) carry the resolved profile, published as the `risk_profile` contract (1.0.0): pack and policy versions, appetite, tree id and version, the answers taken, the outcome, and every resolved setting. During a run or a review the profile is held in a context variable (`use_profile` in `classification.py`) so that `flag_column`, the quarantine clock and the Sandbox expiry read the same profile without a parameter threaded through every agent.
6. **Tree answers are not in the intake yet.** D4 adds `domain_facts` to the intake contract. Until then `evaluate` and the runner resolve the appetite layer only, and the tree is exercised by tests and by callers that pass answers directly.

## Consequences

- Education with `balanced` and no answers resolves to exactly the policy file, so the demo golden files did not change.
- A pack can ship a cautious default for an unsure requester without an approval step. The cautious option is a stricter profile, not a person's assent.
- `governance/profile.py` imports the policy and checks modules, which import the pipeline's intake rows. The runner therefore imports the profile module inside the function that uses it. Moving `intake_rows` out of the pipeline package would remove the cycle and is the better fix when something next touches it.
- A second tree per pack (for instance one per intake step) needs a `project_tree` list and a merge rule. That is deferred until a pack needs it.
