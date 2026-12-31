---
title: Domain Packs and Risk Profiles - Plan
type: feature
date: 2026-12-30
artifact_contract: ce-unified-plan/v1
execution: code
status: accepted with the default decisions, 2026-12-30
---

# Domain Packs and Risk Profiles - Plan

## Goal Capsule

- **Objective:** The platform serves more than one domain. An organization picks a domain pack (education, legal, finance, or a generic core) and answers a short decision tree about its risk tolerance and the project in front of it. The answers set which checks block promotion, how flagged columns are treated by default, and how fast a quarantined column escalates. The university model built in U1 to U14 becomes the first pack, with no change to its output.
- **Means:** Move every education-specific fact out of Python into a pack folder of YAML files, add a decision tree engine that turns answers into a recorded risk profile, and replace per-check Python functions with a small set of check primitives that packs configure.
- **Authority:** This plan, then `CLAUDE.md`, then the code. It extends `2026-12-12-0945-refactor-university-delivery-platform-plan.md` and does not replace it.
- **Execution profile:** One slice per branch, stacked, as before. D1 is a pure refactor and must leave the student retention demo byte-identical.
- **Stop conditions:** A pack would need the platform to make a legal or regulatory determination; a decision tree answer could loosen a floor protection; D1 changes any golden file.

## Where the earlier work stands (2026-12-30)

The refactor lives in `cathykiriakos/data-product-delivery`, a private repo on GitHub, cloned at `C:\Users\ckiriakos\source\repos\data-product-delivery`. Nothing has reached `main` yet: it holds only the initial import from NiData.

| Slice | Branch | PR | State |
|---|---|---|---|
| U1 safety net | `slice/u1-safety-net` | #1 | Open, into `main` |
| U2 contracts | `slice/u2-contracts` | #2 | Open |
| U3 single loop | `slice/u3-single-loop` | #3 | Open |
| U4 validated artifacts | `slice/u4-validated-artifacts` | #4 | Merged into U3's branch |
| U5 governance policy | `slice/u5-governance-policy` | #5 | Open |
| U6 persistence | `slice/u6-persistence` | #6 | Open |
| U7 wizard on services | `slice/u7-wizard-services` | #7 | Merged into U6's branch |
| U14 file profiling | `slice/u14-file-profiling` | #8 | Open |
| U8 university demo | `slice/u8-university-demo` | #9 | Open, all CI green, last commit 2026-12-17 |

Not started: U9 (Unity Catalog adapter), U10 (model enrichment), U11 (promotion, expiry, footprint), U12 (retire legacy pipeline), U13 (dbt scaffold).

The stack needs to be merged bottom up, #1 first, before new work is stacked much higher. Each open PR is stacked on the one below it.

## Problem Frame

Education is wired into the code in five places:

1. **Sensitivity types** are a Python tuple in `delivery/governance/classification.py` (`STUDENT_ID`, `EDUCATION_RECORD`, and so on).
2. **The intake contract** has education fields typed into it: `contains_education_records`, `education_records_basis`, `ethics.irb_protocol`, `RequestorRole` with student fellows.
3. **Checks** are one Python function per policy id in `delivery/governance/evaluate.py`, and several only make sense for a university (`irb_current`, `education_records_answered`, `fellow_access_end_date`).
4. **Wizard copy** names the registrar, the IRB and FERPA.
5. **The term scan** in `tests/governance/test_no_banking_terms.py` fails on `sox`, `glba`, `pci`, `aml`, `kyc`, `credit card` and `bank account`, which a finance pack has to name.

Separately, there is one fixed level of caution. A compliance team at a bank and a research lab running a pilot get the same blocking checks, the same masking defaults and the same 3 and 14 day quarantine clock. The only knob is editing `policy.yaml` by hand.

## Key Decisions (proposed)

- **KD1. A domain pack is data, chosen explicitly.** A pack is a folder of YAML. The organization picks it in config. The platform never infers a domain from column names or from what a project says about itself. This keeps the existing rule against deriving regulatory standards from a business domain: the person who installs the platform makes that call, not the code.
- **KD2. Risk profile = pack defaults, then organization appetite, then project answers.** Three layers, each applied on top of the last. When two layers disagree about one setting, the stricter value wins, except that the organization appetite layer may loosen pack defaults within the floors.
- **KD3. Floors cannot be loosened by any layer.** These hold in every pack and every profile:
  - An undecided restricted column fails closed in every artifact and is quarantined.
  - A government identifier is never hashed or shortened.
  - No generated text reads as a clearance, a legal opinion or a certification.
  - A decision to keep a restricted column in clear needs a name and a reason.
  - Nothing deletes data or stops a Sandbox run.
  A pack or tree that tries to loosen one fails validation at start-up.
- **KD4. The decision tree is recorded, not just applied.** The run record and the gap report carry the tree id, its version, the path of answers, and the profile it produced. Two runs with the same answers produce the same profile, so the byte-identical guarantee holds.
- **KD5. Checks are primitives plus configuration.** About eight generic check kinds (a field is answered, a date has not passed, one person is named, column decisions are complete, and so on) cover almost every current check. A pack declares a check as a kind plus a field path plus wording. A pack can still ship a Python check for something truly specific, registered by id.
- **KD6. Domain facts live in a typed, pack-declared block.** The intake gains `domain_facts`, validated against the question schema the pack declares. Core governance (owner, backup, classification, agreements, tier, dates) stays in the contract for every domain. Education's current fields move into the education pack's facts.
- **KD7. The platform still records and routes.** Every pack names the office that decides (privacy office, general counsel, compliance, the IRB) and never decides for it. Pack guidance is reviewed for clearance language by the same check that scans generated documents today.

## How a risk profile is built

```mermaid
flowchart LR
  P[Pack defaults<br/>policy, sensitivity types,<br/>quarantine clock] --> M1[merge]
  A[Organization appetite<br/>conservative / balanced / exploratory<br/>set once in config] --> M1
  M1 --> M2[merge, stricter wins]
  T[Project decision tree<br/>answered in the wizard] --> M2
  M2 --> F[Apply floors]
  F --> R[Risk profile<br/>recorded on the gap report<br/>and the run record]
```

A risk profile is one object with these settings:

| Setting | Example values | What it changes |
|---|---|---|
| `check_severity.<check_id>` | `advisory`, `blocks_promotion` | Which gaps stop promotion |
| `mask_default.<type_code>` | `HASH`, `REDACT`, `REMOVE` | The default for an undecided flagged column (never weaker than the floor) |
| `quarantine.acknowledge_within_days`, `resolve_within_days` | 1 to 30 | The escalation clock |
| `quarantine.escalation` | list of steps | Who is told and when |
| `sandbox_expiry_days` | 30 to 180 | How long a prototype lives |
| `keep_in_clear_allowed.<type_code>` | true, false | Whether a person may keep a type in clear at all |
| `required_facts` | list of fact ids | Which domain questions must be answered before promotion |

## Decision tree format

Each pack ships one or more trees. A node asks one question. Each option either goes to another node or ends at an outcome. An outcome is a profile overlay plus a short label shown to the user. Trees are small on purpose: five to eight questions, no loops.

```yaml
# delivery/domains/finance/trees/project_risk.yaml  (illustrative)
id: finance_project_risk
version: 1
start: customer_data
nodes:
  customer_data:
    question: Does this project use nonpublic personal information about customers?
    help: Account numbers, balances, transaction history, or anything a customer gave you to open or service an account.
    options:
      - answer: "Yes"
        next: use_purpose
      - answer: "No"
        next: market_sensitive
      - answer: Unsure
        next: use_purpose        # unsure takes the cautious branch
  use_purpose:
    question: Is the data used only to service the accounts it came from?
    options:
      - answer: "Yes, servicing only"
        next: market_sensitive
      - answer: No, analytics, marketing or model training
        outcome: npi_secondary_use
  market_sensitive:
    question: Could the output include material nonpublic information about a listed company?
    options:
      - answer: "Yes"
        outcome: mnpi
      - answer: "No"
        outcome: standard
outcomes:
  npi_secondary_use:
    label: Customer data used beyond servicing
    overlay:
      check_severity: { privacy_notice_basis_recorded: blocks_promotion }
      mask_default: { ACCOUNT_NUMBER: REMOVE }
      quarantine: { resolve_within_days: 7 }
  mnpi:
    label: Market-sensitive output
    overlay:
      check_severity: { information_barrier_recorded: blocks_promotion }
      sandbox_expiry_days: 30
  standard:
    label: Standard handling
    overlay: {}
```

Organization appetite is a top-level tree with one question per pack ("How should undecided items be treated?"), or simply a config value. Three named appetites ship with every pack:

| Appetite | Intended for | Effect |
|---|---|---|
| `conservative` | Regulated production teams | Every pack check blocks promotion, shorter quarantine clock, `REMOVE` as default for restricted types |
| `balanced` | Default | The pack's own severities, which for education are today's `policy.yaml` exactly |
| `exploratory` | Labs, pilots, teaching | Advisory checks stay advisory and some pack checks drop to advisory, longer Sandbox life. Floors still apply. |

## Pack layout

```text
delivery/domains/
  core/                 checks and types every pack inherits (owner, agreements, email, phone, government id)
    pack.yaml
    sensitivity.yaml
    policy.yaml
  education/            today's university model, moved, not rewritten
    pack.yaml           name, offices that decide, role list, vocabulary
    sensitivity.yaml    STUDENT_ID, EDUCATION_RECORD, HEALTH, DEMOGRAPHIC ...
    facts.yaml          human subjects, IRB, FERPA basis, covered component ...
    policy.yaml         the current checks, as primitive + field path
    trees/project_risk.yaml
  legal/
  finance/
```

`pack.yaml` declares `extends: core`. A pack may add types, facts, checks and trees, and may tighten core settings. It may not remove a core check or loosen a floor.

### What the legal and finance packs start with

These are first drafts for a practitioner in each field to correct. They name who decides and route to them. They do not describe the law.

**Legal**

- Sensitivity types: matter or case number, client name, privileged communication, attorney work product, opposing party, settlement amount, court-sealed record.
- Facts: is any of this data privileged or work product, who in the legal department confirmed it, is any matter under a litigation hold, does the data cross a jurisdiction with its own privacy law, which client engagement or protective order governs it.
- Checks that block promotion at `balanced`: a responsible attorney named, privilege status answered, litigation hold answered, governing order or engagement recorded and current.
- Tree: privilege, holds, cross-border transfer, whether output leaves the legal team.
- Offices routed to: general counsel, records management, the privacy office.

**Finance**

- Sensitivity types: account number, card number (always `REMOVE`, floor), routing number, balance, transaction detail, credit score, income, trade or position data.
- Facts: customer nonpublic personal information, purpose of use against the privacy notice, card data in scope, material nonpublic information, whether the output feeds financial reporting controls, model risk review status if a model is trained.
- Checks that block promotion at `balanced`: responsible owner named, card data answered, purpose of use recorded, information barrier recorded when market-sensitive.
- Tree: as in the example above, plus a branch for data that feeds financial statements.
- Offices routed to: compliance, the privacy office, internal audit, model risk management.

The finance pack needs the vocabulary the term scan bans. See Decisions Needed.

## Implementation Units

Build order: D1, D2, D3, D4, D5, D6, D7. D1 to D3 touch no domain content and can go before or after U9 to U13.

| ID | Title | Key paths | Depends on |
|---|---|---|---|
| D1 | Education pack extraction, no behavior change | `delivery/domains/`, `classification.py`, `evaluate.py` | U8 merged |
| D2 | Check primitives | `delivery/governance/checks/`, pack `policy.yaml` | D1 |
| D3 | Risk profile and decision tree engine | `delivery/governance/profile.py`, `delivery/governance/tree.py`, contracts | D2 |
| D4 | Domain facts in the intake contract | `delivery/contracts/intake.py`, `delivery/contracts/governance.py` | D3 |
| D5 | Wizard: domain and risk step | `docker/app/streamlit_app.py`, `delivery/services/` | D4 |
| D6 | Legal pack, with a synthetic demo | `delivery/domains/legal/`, `tests/fixtures/` | D5 |
| D7 | Finance pack, with a synthetic demo | `delivery/domains/finance/`, `tests/fixtures/` | D5, term scan decision |

### D1. Education pack extraction

- **Goal:** Every education fact lives in `delivery/domains/education/`, and the platform loads it as the active pack. Output is unchanged.
- **As built:** Education is the only pack. The `core` pack and `extends` are left to D6, when a second pack shows which types are truly shared (ADR 0012). Floors are enforced in code at load.
- **Approach:** Move `SENSITIVITY_TYPES` to `sensitivity.yaml` and `policy.yaml` into the pack folder. Load both through a `Pack` model validated with Pydantic at start-up. `classify_column` and `evaluate` read the active pack. `DELIVERY_POLICY_FILE` keeps working. Add `DELIVERY_DOMAIN_PACK`, default `education`.
- **Test scenarios:**
  - `python -m delivery.demo --check` passes with no change to any golden file.
  - Every current classification and governance test passes unchanged.
  - A pack file with an unknown key fails at load with the file and key named.
  - A pack type that sets `GOVERNMENT_ID` to `HASH` fails at load (floor).

### D2. Check primitives

- **Goal:** A pack declares most checks without Python.
- **As built:** Seventeen checks, not eighteen. Twelve are primitives; five stay in Python, each with its reason in its docstring (ADR 0016). Every issue string is unchanged, and the policy tests did not change except the one that compared the policy to a Python table. Conditions are `when: {path, equals | in}` on one field. Templates may reach into the intake.
- **Approach:** Write the primitives: `fact_answered`, `fact_answered_with_basis`, `date_not_passed`, `person_named`, `named_individual_not_group`, `column_decisions_complete`, `columns_consistent_with_fact`, `list_nonempty`. Re-express the eighteen current checks with them. Keep a registry for Python checks a pack cannot express, and record which ones still need it.
- **Test scenarios:**
  - Each of the current eighteen checks produces the same gaps as before on every existing test intake.
  - A check naming an unknown primitive or field path fails at load.

### D3. Risk profile and decision tree engine

- **Goal:** Answers become a recorded profile that drives checks, masking defaults and the quarantine clock.
- **As built:** As planned, with two refinements (ADR 0017). An outcome overlay may only tighten, while an appetite may loosen within the floors, and an overlay that asks to loosen a floor is refused at load rather than silently corrected. The profile travels in a context variable set once per run or review, so no agent signature changed. Tree answers are not in the intake until D4, so the runner resolves the appetite layer only; the tree is exercised by tests and by callers passing answers. `Severity` moved to `contracts/severity.py` to break an import cycle.
- **Approach:** `tree.py` validates a tree (every node reachable, no cycles, every option leads somewhere) and walks it with a set of answers. `profile.py` merges pack defaults, appetite and overlays per KD2, then applies floors per KD3. `evaluate`, `flag_column` and the quarantine reconcile read settings from the profile, not from the raw policy. The gap report and run record gain `risk_profile` (tree id, version, answers, resolved settings). Bump contract versions and re-export.
- **Test scenarios:**
  - Education with `balanced` and no tree answers yields a profile equal to today's policy, and the demo is unchanged.
  - `conservative` turns every pack check to `blocks_promotion`.
  - An overlay that loosens a floor fails validation, naming the outcome and setting.
  - Two overlays setting one value resolve to the stricter one.
  - An `Unsure` answer follows the branch the tree marks as cautious.
  - A tree with an unreachable node or a cycle fails at load.
  - The same answers on two runs give byte-identical artifacts.

### D4. Domain facts in the intake contract

- **Goal:** The intake carries any pack's facts without a contract change per pack.
- **As built:** As planned (ADR 0018), with three additions. The tree's questions are facts with the node ids, so the tree answers travel with the intake and `profile_for(intake, appetite)` resolves the project layer everywhere; the services take an appetite, not a profile. The sponsor rule moved from a contract refusal to the blocking check `fellow_names_sponsor`, since nothing should block a prototype. The conversion of stored intakes is data: each fact names the field it replaced with `was`. The wizard's option lists come from `facts.yaml`; its copy is still written by hand until D5.
- **Approach:** Add `domain: str` and `domain_facts: dict[str, FactAnswer]` to the governance block, validated against the active pack's `facts.yaml` in a model validator. Move the education fields into facts with a one-time conversion for stored drafts. Raise `contract_version`.
- **Test scenarios:**
  - The demo intake converts and the demo regenerates with only the expected key changes.
  - A fact id the pack does not declare is rejected.
  - A stored draft written before D4 loads and converts.

### D5. Wizard: domain and risk step

- **Goal:** The user sees which pack and appetite apply, answers the project tree, and sees the resulting profile before submitting.
- **As built:** As planned (ADR 0019). `facts.yaml` gained `intro` and `sections`, each section with a `placement` (`project`, `people` or `domain`) so a pack can add a question to the project and people steps as well as its own step. A fact with no section is a tree question, asked one at a time outside the form with the tree's own wording; a pack with a fact nobody asks fails at load. `explain_profile` in `profile.py` produces what the review page shows. The step is called "Sensitivity and risk". Both test scenarios below are AppTests, the second with a two-question pack written to a folder.
- **Approach:** The Sensitivity and Ethics step becomes generic: it renders the pack's facts and tree from YAML. The review page shows the profile label, the path of answers, and which settings it changed from the pack defaults.
- **Test scenarios (AppTest):**
  - Answering the tree updates the profile label on the review page.
  - Switching the active pack in config changes the questions with no code change.

### D6 and D7. Legal and finance packs

- **Goal:** Each pack runs end to end on a synthetic demo generated by the code, as the education demo is.
- **As built (D6, ADR 0020):** The legal pack ships with six YAML files and no Python, and a demo under `tests/fixtures/matter_outcomes/` built from three seeded extracts. The shared definitions turned out to be the six person identifier types and nothing else: they live in `delivery/domains/core/sensitivity.yaml`, not a pack, and a pack takes them with `- include: core`. Checks and the quarantine contract are copied per pack because they are wording. `extends` is not built. The types, the disclaimer and the policy are now read per pack when first needed, so a test can switch packs; `demo.yaml` names its pack. The `card_number` scenario belongs to D7; the legal equivalent, a work product column and a tax identifier removed in every profile, is tested. D7 still waits on the term scan decision.
- **As built (D7, ADR 0021):** The finance pack ships with six YAML files and no Python, and a demo under `tests/fixtures/account_attrition/` built from three seeded extracts. The term scan took the default from decision 1: its vocabulary is allowed in `delivery/domains/finance/` and nowhere else, and a test holds that the exemption is used there and only there. The tree asks the illustrative questions above plus one for output that feeds financial reporting, ordered from the most restrictive risk to the least with each outcome a superset of those below it, since a tree reaches one outcome; `card_number` is removed in every profile and the demo's card number appears in no artifact. Each outcome is reached by a test. Nothing in Python changed.
- **Approach:** Write the pack YAML, two or three synthetic extracts, and a `demo.yaml`. Generate golden files. Have a practitioner read the guidance wording before anyone outside the team sees it.
- **Test scenarios:** The demo regenerates. Each tree outcome is reached by at least one test. A column named `card_number` is removed in every profile.

## Decisions Needed

These change the plan. The default each one gets if nobody answers is shown in brackets.

1. **The term scan and the finance pack.** The scan bans `sox`, `glba`, `pci`, `aml`, `kyc`, `credit card` and `bank account` everywhere. A finance pack has to use those words. Options: limit the scan so a pack may use the terms only inside its own folder, or keep finance out of this repo. [Scope the scan: banned everywhere except `delivery/domains/finance/`, and still banned in core code and in other packs.]
2. **Where this goes in the order.** Merge the U1 to U8 stack first and then do D1 to D3 before U9, or finish U9 to U13 first. [Merge the stack, then D1 to D3, then U11, since promotion is where the risk profile matters most, then the rest.]
3. **Appetite levels.** Three named levels, or a numeric score. [Three named levels. A score invites false precision.]
4. **Who answers the project tree.** The requester in the wizard, or the responsible person only. [The requester answers, and the responsible person's name is recorded against the answers, the same way column decisions work today.]
5. **Repo name.** `data-product-delivery` already reads as domain-neutral. Keep it. [Keep.]
6. **Reviewers for legal and finance wording.** The education wording was reviewed by model personas only. [Same for the first drafts, flagged as such in each pack, with a practitioner review required before real use.]

## Risks

| Risk | Mitigation |
|---|---|
| A pack reads as legal or regulatory advice | KD7, the clearance-wording check on pack guidance, and practitioner review before real use |
| A permissive appetite is used to switch off protections | KD3 floors, checked at load, with a test per floor |
| D1 quietly changes education behavior | The demo `--check` and the characterization snapshot must pass unchanged |
| Facts as a dictionary weaken contract strictness | Validate against the pack's declared schema, reject unknown ids, keep core fields typed |
| Decision trees grow into rule engines | Cap each tree at about eight questions, no loops, outcomes only set profile values |
