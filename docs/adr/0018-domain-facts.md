# ADR 0018: Domain facts are a pack-declared block on the intake

Date: 2026-12-30
Status: Accepted

## Context

The intake contract typed the university into itself. The governance block carried `contains_education_records`, an `Ethics` block with IRB fields, a `RequestorRole` with student fellows, a sponsor rule, and a HIPAA question. A legal or finance pack (plan of 2026-12-30, D6 and D7) would have needed a contract change per pack, and the decision tree built in D3 had nowhere on the intake to record its answers. Key decision KD6 in that plan says the domain's questions live in a typed, pack-declared block, and core governance stays in the contract for every domain.

## Decision

1. **Core governance stays typed.** Who is asking (name, unit, when their access should end), who is responsible, the classification and de-identification level, the data subjects, the agreements, the tier and the dates are fields of `Governance` as before.
2. **Everything domain-specific is a fact.** `Governance` gains `domain` (the pack id) and `domain_facts` (fact id to value). The active pack declares its facts in `facts.yaml`: an id, a label, a kind (`choice`, `text` or `date`), the options of a choice, an optional default and help text. The contract validates `domain_facts` against the active pack in a model validator: an unknown id, a choice value that is not an option, or a date that does not parse is rejected with the fact's label in the message. A choice with a default reads as the default when unanswered, which is what the old enum defaults did. Facts recorded for another pack are refused.
3. **Stored intakes convert on read.** A fact may name the field it replaced before this change (`was: ethics.irb_expiry`). A governance block with no `domain_facts` is migrated before validation: each `was` path is popped into the facts and an emptied block is dropped. The caller's data is deep-copied first. The demo's `demo.yaml` is written in the new shape.
4. **Checks address facts by path.** A policy path `governance.domain_facts.<id>` is validated against the pack's facts at load, and a `when` on a choice fact is checked against its options, the same as an enum. Twelve of the education checks moved their paths. The two Python checks that read the ethics block read facts.
5. **The tree's questions are facts.** Each node of the pack's tree is a choice fact with the same id, and its options are the node's answers. `validate_pack_profiles` refuses a pack whose tree asks a question its facts do not declare. `profile_for(intake, appetite)` reads the tree answers from the intake's facts, so the gap report, the runner, the Quarantine page and the wizard all resolve the project layer from the intake itself and the service functions take an appetite, not a profile.
6. **The sponsor rule became a check.** The contract used to refuse a student fellow without a sponsoring faculty member. The role is now a fact, so the rule is `fellow_names_sponsor` in the policy: blocking, and a gap rather than a refusal, which is what rule 1 of the governance skill asks for. Policy version 7, intake contract 3.0.0.

## Consequences

- A second pack needs no contract change: a `facts.yaml`, a `policy.yaml` that names its facts, a tree whose nodes are facts.
- The wizard still writes education copy by hand on the people and the ethics steps. Its option lists come from `facts.yaml` now, and D5 renders the facts and the tree from the pack.
- The `use_case` table has an `irb_expiry` column, filled from the fact of that name when the active pack has one. It is an education projection in a shared schema and should become a generic column when the persistence manifest next changes.
- `Governance` imports the pack loader. The contract's validity now depends on `DELIVERY_DOMAIN_PACK`, which is the intent of KD1: the installer chose the pack, and an intake is valid against that pack.
- The `required_facts` setting of a risk profile overlay is still carried but not yet enforced. A check kind that reads it is the natural next step when a pack needs it.
