# ADR 0012: Domain facts live in a pack, and education is the first pack

Date: 2026-12-30
Status: Accepted

## Context

The platform is to serve legal and finance teams as well as a university (plan `docs/plans/2026-12-30-domain-packs-and-risk-profiles-plan.md`). Education was written into Python in several places: the sensitivity types were a tuple in `delivery/governance/classification.py`, the disclaimer naming FERPA was a constant beside them, and the promotion policy sat inside the governance package. Adding a second domain would have meant editing those modules, or copying them.

## Decision

1. **A pack is a folder of YAML under `delivery/domains/`.** The education pack holds `pack.yaml` (id, label, version, disclaimer), `sensitivity.yaml` (the column types, in match order) and `policy.yaml` (moved unchanged from `delivery/governance/`).
2. **The pack is chosen, not inferred.** `DELIVERY_DOMAIN_PACK` names it, and the default is `education`. It is read once per process. The platform never picks a pack from column names or intake answers, which keeps the rule against deriving regulatory standards from a business domain: the installer makes that call.
3. **`delivery.domains` finds and reads files and knows nothing else.** It validates `pack.yaml` only. The module that uses a file validates it: `classification.py` validates `sensitivity.yaml` against its own enums, and `evaluate.py` reads `policy.yaml` as before. `delivery.domains` imports nothing from `delivery.governance` or `delivery.contracts`, so there is no import cycle.
4. **Floors are code.** A pack fails to load if it drops `GOVERNMENT_ID`, gives it a sensitivity other than `RESTRICTED` or a strategy other than `REMOVE`, makes `KEEP` a default for any type, lists a code twice, uses the reserved `OWNER_MARKED` code, or has a disclaimer that no longer says flags are suggestions, not a determination, and that an unflagged column has not been cleared. Each floor has a test.
5. **No `core` pack yet.** The plan sketches a `core` pack that others extend. With one pack there is nothing to share, and a merge rule written now would guess at what legal and finance need. The education pack is complete on its own. `core` and `extends` are built with the second pack in D6.
6. **No behavior change.** The loaded types and disclaimer are byte-identical to the old Python values, the demo regenerates with no change to any golden file, and every existing test passes unchanged.

## Consequences

- Switching packs needs a new process, the same as the policy file today.
- `DELIVERY_POLICY_FILE` still replaces the pack's `policy.yaml` when set.
- The intake contract and the wizard copy are still education-specific. D4 and D5 move them.
- A pack's YAML ships as package data (`domains/*/*.yaml` in `pyproject.toml`). A test fails if a pack holds a file that pattern would leave out of the wheel.
