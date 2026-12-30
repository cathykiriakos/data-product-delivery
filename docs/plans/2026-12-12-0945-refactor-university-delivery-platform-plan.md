---
title: University Delivery Platform Refactor - Plan
type: refactor
date: 2026-12-12
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# University Delivery Platform Refactor - Plan

## Goal Capsule

- **Objective:** A faculty PI, institutional researcher, administrative unit or student fellow can describe a data product in NiData and receive artifacts that are checked before they are shown (specs, DDL, quality assertions, lineage, a run record), on either backend, with FERPA, IRB, provenance and reproducibility recorded and no banking-era approval queue in the way.
- **Means:** One shared `delivery` package with typed contracts, a single pipeline loop, a persistence port with two adapters, and a rules-as-data governance policy, delivered as fourteen vertical slices (KTD1, KTD3, KTD4, KTD9).
- **Authority:** This plan, then `CLAUDE.md`, then the existing code. Where the plan and the code disagree about what exists today, the code wins and the plan is corrected.
- **Execution profile:** One slice at a time. Each slice ends with the Review and Compound steps in the Definition of Done. Work stops for approval before Slice 1 and before any slice that deletes tracked files (U5, U8, U9, U12).
- **Stop conditions:** A slice cannot keep the Docker build runnable; a contract change would break a later slice already merged; a governance rule would require a legal determination the code cannot make.
- **Who finishes:** The implementing agent ships each slice on a branch. Cathy reviews and merges.

---

## Product Contract

### Summary

Rebuild NiData's delivery path around validated contracts and one pipeline, replace the banking governance model with a university "flag and record" model that blocks only promotion out of a sandbox, and make every generated artifact checkable. The work lands in fourteen slices, each independently verifiable and each leaving the Docker build runnable.

### Problem Frame

The audit found that NiData describes more than it does. The eight legacy agents never call a model: `docker/app/agent_orchestration.py` raises `NotImplementedError` in its generic LLM path and `call_llm` has no callers. The seven delivery agents are deterministic Python, with one optional Claude call whose output is merged without a schema check and which cannot run in the Streamlit image because the prompt directory is not present at the path the orchestrator reads. Pydantic is pinned and never imported.

Nothing reads a source file. The agents transform a typed intake dictionary, and the wizard has no upload, so a user with three messy extracts types every table, column and rule by hand.

The wizard saves nothing. `save_to_unity_catalog` in `docker/app/streamlit_app.py` is `pass`, and Postgres mode writes a JSON file, while the pipeline reads tables the wizard never writes. Postgres schema setup, CSV load and graph persistence are stubs. There are three copies of the orchestration loop, and the one the UI runs skips validation. Generated SQL is not parsed: the committed `output/UC-2026-001/sql/ddl_complete.sql` has `STRING` types under a Postgres header and a JOIN before FROM. The two deployment targets run different pipelines, and Databricks code imports modules that exist only under `docker/app`.

There is no regression net. No unit test imports any orchestration, formatter, graph or intake module, `pytest` from the repo root fails at collection, and there is no CI or linter.

The banking governance is mostly labels and demo data. None of the gates or approval stages is enforced by running code: about 6,300 lines of intake-gate modules are reachable from no entrypoint, and the approval tables have no Python references. FERPA, IRB, provenance, PI and grant concepts have zero occurrences. The program management repository supplies sound tiering, contract, quality and agent-handoff frameworks, but it has no use-case intake form and no higher-education content, so the university model has to be assembled rather than copied.

### Key Decisions

- **The seven-agent delivery pipeline is the product.** The legacy eight-agent pipeline is retired. Governs R1, R4, R22.
- **Deterministic first, model second.** The pipeline must produce complete, valid artifacts with no model call. Model enrichment is optional and never trusted without validation. Governs R3, R5.
- **Nothing blocks a prototype.** Governance checks are advisory in the sandbox tier and block only promotion to a shared tier. Governs R10, R11, R12.
- **Managed is a recorded attestation.** Promotion is self-service by the owner after the automated check. It records who attested and when, lifts the 90-day expiry, and marks the use case as shareable. With no authentication in the app, the actor is typed text, and the documentation says so. Governs R11, R12.
- **The platform records and routes, it does not rule.** NiData captures FERPA, IRB and agreement facts and points to the privacy office or IRB. It makes no legal determination. Governs R13, R14.
- **Postgres is the verified backend.** Unity Catalog is verified offline at the SQL-dialect level and live only when a workspace is supplied. Governs R7, R8.

### Requirements

**Orchestration and contracts**

- R1. One pipeline loop runs the seven delivery agents, and the UI, the CLI and the demo runner all call it.
- R2. Every agent handoff is a typed contract that is validated at the boundary, and a failed validation stops the run with a message naming the agent and field.
- R3. Two runs on the same intake with model enrichment off produce byte-identical artifacts, excluding the run record and the feedback log. An enriched run can be replayed from its stored model output to the same artifacts.
- R4. Each contract is published as a JSON Schema file in the repository, and a test fails when the file and the code disagree.
- R5. Model output that fails its contract is set aside with the reason, and the deterministic result stands.

**Persistence**

- R6. Submitting the wizard saves the use case, and the pipeline reads what the wizard saved.
- R7. UI and pipeline code reach storage only through a persistence port, with a PostgreSQL adapter and a Unity Catalog adapter.
- R8. The tables the code uses are declared once and rendered to both dialects, and a test fails when either rendered schema drifts.

**University governance**

- R9. Intake captures requestor role, unit, sponsoring faculty and access end date for fellows, data subjects, classification, de-identification level, education-record and human-subjects flags, IRB protocol with determination type and optional expiry, data use agreement and expiry, funder and award, and project end date.
- R10. A new use case lands in a Sandbox tier with a 90-day expiry and no blocking gate.
- R11. Promotion from Sandbox to Managed runs a policy check and returns a gap report listing each failed check with its severity.
- R12. Promotion is blocked when human-subjects data, including an "unsure" answer, has no recorded IRB determination or a recorded expiry has passed, when a data use agreement has expired, when no individual owner is named, or when restricted columns lack a masking rule. Exempt and no-continuing-review determinations carry no expiry and pass.
- R13. Columns holding education records or direct identifiers are flagged at intake and in generated artifacts, with a masking strategy for each.
- R14. No approver assignment, multi-stage sign-off, admin override or regulatory-standard derivation remains in code, schema, prompts or config.
- R15. A test fails if banking regulatory terms reappear in tracked source outside an allowlist.

**Artifacts**

- R16. Generated DDL parses in its target dialect, and the PostgreSQL DDL executes against a real database in an integration test.
- R17. Data quality rules are emitted as SQL assertions that run on either backend.
- R18. Each run writes a lineage graph as JSON and as a diagram in the Markdown spec, built from the same data.
- R19. Each run writes a run record with code commit, contract versions, input hash, prompt hash, model identifier and token usage.
- R20. Each use case shows its footprint: model tokens and cost, artifact size, declared storage estimate, and measured table size where the backend reports it.

**Engineering baseline**

- R21. `pytest` from the repo root passes, a linter runs, and both run in CI on every push.
- R22. Both deployment targets import the same package, and no module is duplicated between `docker/app` and `databricks/app`.
- R23. At the end of every slice the Docker Compose build starts and the viewer produces artifacts for the fixture use case. From U7 the full wizard-to-artifact path works.
- R24. Each slice updates `CLAUDE.md` with any new rule, command or anti-pattern, adds a decision record for any decision it makes, and adds a regression test for any failure it uncovered.

**Messy multi-source intake**

- R25. A user can upload CSV or Excel extracts, and the wizard pre-fills sources, tables and columns from a profile of each file, with inferred types, null rates, candidate keys and name-based sensitivity flags the user can correct.
- R26. Each uploaded file is recorded with its checksum, supplier, received date and governing agreement, and that record appears in the lineage graph.

### Scope Boundaries

**Non-goals**

- Encoding University of Chicago policy. Classification names and role lists are configuration, with generic university defaults.
- Rewriting git history to purge the 41 MB of committed demo media. Files are removed from the tree only.
- Authentication, single sign-on, and per-user access control in the Streamlit app.
- A migration path for existing deployments. The schema is recreated, on the assumption that no production data exists.
- Retry, queueing or parallel execution of agents. The chain stays sequential.
- An assessor agent that judges other agents' output. Deterministic checks cover the Managed tier.
- A second-reader or peer-review step at promotion. It would rebuild the approval queue this work removes.
- Treating sensitivity flags as a clearance. Flags come from column names and file profiles, and every generated spec says so.

**Considered and not built**

- Alembic. It has no workable Unity Catalog story, and a declared table manifest covers both dialects. Revisit if production data appears.
- An ORM. The port is small and the SQL differs by dialect in ways an ORM would hide.

#### Deferred to Follow-Up Work

- Governed and Institutional tiers above Managed. They are defined in the operating-model document and not implemented.
- Tableau and Power BI parsers and connectors (`docker/app/bi_parser_utility.py`, `docker/app/bi_database_connectors.py`) and `docker/docker/bi_metadata_schema.sql`. Left in place, apart from the banking PII seed rows replaced in U5.
- An Archived state and archiving rules for use cases.
- One charter and registry row per delivery agent, following the agentic standards.
- Reading sources directly from databases or APIs. U14 covers uploaded files only.
- A Databricks Foundation Model provider for the model client.
- Publication records (DOI, repository deposit, embargo) and research security review.
- Porting `tools/library_lint.py` reference and prose checks from the program management repository.

### Open Questions

None block Slice 1. Each has a default recorded under Assumptions and is put to Cathy at the approval gate.

- Is a live Databricks workspace available to verify U9, or does U9 ship with offline dialect checks only?
- Which university scenario replaces the credit-risk demo in U8?
- Is model enrichment (U10) wanted in this program of work, or should the platform stay deterministic for now?
- Should Managed unlock anything beyond a recorded status, such as deployment to a shared schema?

---

## Planning Contract

### Key Technical Decisions

- KTD1. **A top-level `delivery` package holds all shared logic.** `docker/app` and `databricks/app` become thin entrypoints. New code is written in the package first, old modules are repointed to it, and old copies are deleted in the slice that makes them unreachable. The alternative, refactoring in place, keeps bare-name imports and the cross-target coupling that already breaks Databricks.
- KTD2. **Contracts are Pydantic v2 models, with JSON Schema exported to `docs/contracts/`.** The existing dataclasses with `to_dict()` (`DeliveryContext`, `MissRecord`, `GraphNode`, `GraphEdge`) are the seams. A drift test compares the exported files to the models.
- KTD3. **One loop, driven by events.** `delivery.pipeline` exposes a single run function that yields progress events. The Streamlit viewer, the CLI and the demo runner consume it. Clock and identifier sources are injected so runs are repeatable.
- KTD4. **A persistence port with two adapters and one table manifest.** The manifest declares only the tables the code uses, and a renderer writes `schema.sql` for PostgreSQL and Unity Catalog. Both rendered files are checked in. The 70-table PostgreSQL schema and the 44-table Unity Catalog schema shrink to the manifest set.
- KTD5. **Artifacts are checked with a SQL parser and a real database.** `sqlglot` parses DDL and assertions per dialect. An integration test applies PostgreSQL DDL to a throwaway database. Markdown is rendered from contracts with templates, not string concatenation.
- KTD6. **The run record is the reproducibility unit.** It carries the fields in R19. With the feedback log, it is the only output allowed to differ between two identical runs (R3).
- KTD7. **One model client interface, Anthropic first, off by default.** Output is parsed into the agent's contract. One retry on failure, then quarantine (R5). The model identifier comes from config, replacing the hardcoded value in `multi_agent_delivery.py`.
- KTD8. **Python 3.11, `ruff`, `pytest`, GitHub Actions.** 3.11 matches the Docker image. `ruff` checks `delivery/` and `tests/` from U1. Legacy modules under `docker/app` and `databricks/app` are excluded until they move or are deleted, and are never auto-fixed. Type checking is not added in this program.
- KTD11. **The Docker build context is the repo root.** The images copy `delivery/` beside the app code, and a root `.dockerignore` keeps output and media out. Prompts ship inside the package as package data, so both targets load them the same way.
- KTD9. **Governance rules are data.** `delivery/governance/policy.yaml` lists checks with a severity of `advisory` or `blocks_promotion`. A pure function evaluates an intake and returns the pre-flight gap report shape from the certification framework: a ready flag and a list of gaps with severity, check and issue.
- KTD10. **A removal ledger tracks every banking assumption.** It follows the refresh-ledger pattern from the program management repository: one row per item with its location and whether it was removed, renamed or replaced.

### High-Level Technical Design

Component boundaries after the refactor:

```mermaid
flowchart TB
  UI[Streamlit wizard and viewer] --> SVC[delivery.services]
  CLI[CLI and demo runner] --> SVC
  NB[Databricks notebooks and MCP server] --> SVC
  SVC --> PROF[delivery.profiling file profiler]
  SVC --> GOV[delivery.governance policy check]
  SVC --> PIPE[delivery.pipeline single loop]
  PIPE --> AG[Seven agents]
  AG --> CON[delivery.contracts]
  PIPE --> ART[delivery.artifacts render and validate]
  PIPE -.optional.-> LLM[delivery.llm client]
  SVC --> PORT[delivery.persistence port]
  PORT --> PG[PostgreSQL adapter]
  PORT --> UC[Unity Catalog adapter]
  ART --> OUT[Artifact folder and run record]
```

Use-case lifecycle, replacing the DRAFT to PRODUCTION approval chain:

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Sandbox: submit
  Sandbox --> Sandbox: run pipeline
  Sandbox --> Managed: owner attests, policy check passes
  Sandbox --> Expired: 90 days, no renewal
  Managed --> Sandbox: agreement or IRB lapses
  Expired --> Sandbox: owner renews
```

Handoff validation inside the loop:

```mermaid
sequenceDiagram
  participant P as Pipeline
  participant A as Agent n
  participant C as Contract n
  participant L as Model client
  P->>A: validated context
  A->>P: deterministic output
  P->>C: validate
  C-->>P: ok or stop with agent and field
  opt enrichment enabled
    P->>L: prompt
    L->>P: structured output
    P->>C: validate enriched
    C-->>P: accept, or quarantine and keep deterministic
  end
  P->>P: append to context, emit event
```

### Output Structure

```text
delivery/
  contracts/      intake, agent outputs, context, run record, schema export
  pipeline/       single loop, events, agents, prompts, feedback
  profiling/      file profiler, file provenance
  governance/     policy.yaml, evaluator, tiers, classification
  persistence/    port, postgres adapter, unity catalog adapter, table manifest, renderer
  artifacts/      templates, ddl, assertions, lineage, validators
  llm/            client interface, anthropic provider, quarantine
  services/       intake, run, promote, footprint
docs/
  adr/            one decision record per slice that makes a decision
  contracts/      exported JSON Schema
  program-management/  operating model, removal ledger
tests/
  unit/ integration/ governance/ fixtures/
```

### Program Management Mapping

Calls on the frameworks in `Data_Program_Management_Resources`. The full table lands in `docs/program-management/university-operating-model.md` in U1.

| Framework element | Call | Change for a university |
|---|---|---|
| Four certification tiers | Adopt lightened | Sandbox is the default. Only Sandbox and Managed are implemented. No CDO sign-off or change board. |
| Five pillars | Adopt lightened | Keep Ownership, Data Quality, Lineage, Access Control. Replace SLA with Freshness and Reproducibility. |
| Owner, steward, custodian | Adopt lightened | Owner is a PI or unit head, an individual. One person may hold two roles in Sandbox and Managed. |
| Five-stage certification flow | Adopt lightened | Three steps: request, automated pre-flight, owner attestation. |
| Decertification and 90-day zero-use rule | Adopt as is | Drives Sandbox expiry and the stale flag. |
| Data contract schema | Adopt lightened | Keep identity, ownership, columns with `pii` and `classification`, quality, lineage, usage agreement. Cut platform and SLA fields. |
| Four classification levels | Adopt lightened | Examples become education records and human-subjects data. Level names are configurable. |
| DQ severity ladder, only CRITICAL blocks | Adopt as is | Business-day targets, no paging. |
| Agent handoff rules and human gates | Adopt as is | Structured fields, logged handoffs, upstream text treated as data. |
| Agent charter and registry | Adopt later | Deferred to follow-up work. |
| Cost tagging | Adopt lightened | Fund or grant account, PI and project end date replace cost center. |
| Vendor intake form | Adopt lightened | Becomes the data-provider block of the intake form. |
| ML run metadata standards | Adopt lightened | Source for the run record fields. |
| Three Lines of Defense, auditing guides | Drop | The automated pre-flight replaces them. |
| 35 RACI tables | Drop | One short table over university roles. |
| Regulatory clock table | Drop | A pointer to the privacy office and IRB. |
| AI-first stage gates | Drop | Built on SOX, SR 11-7 and BCBS 239. |
| Vendor risk scoring | Drop | Central procurement owns it. |

Needs the repository does not supply, built here: a use-case intake form, IRB protocol tracking, agreement records with expiry, PI ownership, a fellow access end date, de-identification level, file-level provenance for extracts, a reproducibility record, and footprint reporting.

### Assumptions

These are unconfirmed bets. Each is cheap to change before the slice named.

- No deployment holds production data, so schemas can be recreated (U6, U9).
- The Docker target is the primary development and demo target, and PostgreSQL is the backend exercised in CI.
- Anthropic is the first model provider, and U10 is built unless Cathy declines it at the gate. If declined, U10 and R5 move to follow-up work.
- U9 ships with offline dialect checks only unless a workspace is supplied.
- Managed is a status only and unlocks no deployment.
- Uploaded extracts in U14 are profiled in memory and not stored by NiData. Only the profile and the file record are kept.
- The replacement demo is a student retention analysis that combines registrar records with an IRB-covered survey, which exercises both FERPA and IRB paths (U8).
- Deleting the unwired intake-gate cluster and the banking demo corpus is acceptable once replacements exist (U5, U8).
- The four `.claude/skills` files and the RACI in `CLAUDE.md` are rewritten to the university model in U5, and stay in the repository.
- `tests/stress` and `tests/e2e` credit-risk suites are replaced, not ported, because they assert on mocks and import no application code.
- External research on FERPA and IRB practice did not run. Governance content rests on the program management repository and on the rule that the platform records and routes.

### Risks and Dependencies

| Risk | Mitigation |
|---|---|
| No regression net exists, so any change is blind | U1 lands characterization tests on the pipeline and formatter before any behavior change |
| Committed golden artifacts cannot be regenerated by the code | U1 pins current real output, including known bugs marked as expected failures. U8 replaces the hand-authored corpus |
| Databricks cannot be tested offline | Dialect parsing and adapter contract tests in CI. Live E2E stays opt-in behind `DATABRICKS_HOST` |
| Moving code out of `docker/app` breaks bare-name imports used by Databricks notebooks | Databricks files are untouched until U9, which repoints them in one slice |
| Strict contracts reject output that parses today | Deterministic agents are made to conform in U2. Model output gets the quarantine path in U10 |
| Streamlit 1.30 upgrade changes widget behavior in a 1,668-line file | No Streamlit upgrade in this program. U7 moves logic out of the file first |
| Governance fields drift into legal claims | R13 and the "records and routes" decision. Wizard copy reviewed in U7 |
| Local interpreter is 3.14 and pinned wheels target 3.11 | U1 documents a 3.11 virtual environment and CI pins 3.11 |

---

## Implementation Units

| U-ID | Title | Key paths | Depends on |
|---|---|---|---|
| U1 | Safety net, tooling and truthful docs | `pyproject.toml`, `tests/unit/`, `.github/workflows/`, `CLAUDE.md`, `docs/` | none |
| U2 | Contracts package | `delivery/contracts/`, `docs/contracts/` | U1 |
| U3 | Single pipeline loop | `delivery/pipeline/`, `docker/app/streamlit_artifact_viewer.py` | U2 |
| U4 | Validated artifact generation | `delivery/artifacts/` | U3 |
| U5 | University governance policy | `delivery/governance/`, `.claude/skills/` | U2, U4 |
| U6 | Persistence port and PostgreSQL adapter | `delivery/persistence/`, `docker/docker/` | U2, U5 |
| U7 | Wizard on services, university vocabulary | `docker/app/streamlit_app.py`, `delivery/services/` | U5, U6 |
| U8 | University demo corpus | `tests/fixtures/`, `docker/output/`, `README.md` | U4, U7, U14 |
| U9 | Unity Catalog adapter and shared package on Databricks | `delivery/persistence/`, `databricks/` | U6 |
| U10 | Model enrichment behind contracts | `delivery/llm/` | U3 |
| U11 | Promotion, expiry and footprint | `delivery/services/`, viewer | U5, U6, U4 |
| U12 | Retire the legacy pipeline and dead modules | `docker/app/`, `docker/prompts/` | U9 |
| U13 | dbt scaffold artifact | `delivery/artifacts/` | U4 |
| U14 | Source file profiling and provenance | `delivery/profiling/`, wizard | U7 |

Build order: U1, U2, U3, U4, U5, U6, U7, U14, U8, U9, U10, U11, U12, U13.

### U1. Safety net, tooling and truthful docs

- **Goal:** Make the repository testable and make its documentation match the code, before any behavior changes.
- **Requirements:** R21, R23, R24
- **Dependencies:** none
- **Files:** `pyproject.toml`, `pytest.ini`, `.github/workflows/ci.yml`, `.gitignore`, `tests/unit/test_delivery_pipeline_characterization.py`, `tests/unit/test_artifact_formatter_characterization.py`, `tests/conftest.py`, `tests/test_imports.py`, `CLAUDE.md`, `docs/adr/0001-compound-loop-and-package-layout.md`, `docs/program-management/university-operating-model.md`, `docs/program-management/banking-removal-ledger.md`
- **Approach:**
  1. Add `pyproject.toml` with `ruff` settings scoped per KTD8. Move the `databricks` marker into `[tool.pytest.ini_options]`, set `testpaths`, exclude `docker/output`, `docker/artifacts`, `output` and `tests/e2e_demo_output` from collection, and delete `pytest.ini`, which would otherwise override these settings.
  2. Add a root `conftest.py` that puts `docker/app` on the import path, replacing per-file `sys.path` edits.
  3. Write characterization tests against `MultiAgentDeliveryOrchestrator.execute` with no API key, and against `ArtifactFormatter` for both platform values. Use two fixtures: a full intake, and a minimal one with a single source table and no target tables, quality rules, transformations, dimensional model or performance fields.
  4. Rewrite `tests/test_imports.py` so a failed import fails the test.
  5. Add CI running `ruff` and `pytest` on Python 3.11.
  6. Correct `CLAUDE.md`: table counts, which pipeline the UI runs, the absent LangGraph and LLM calls, the unwired intake gate, working test commands. Add the Plan, Work, Review, Compound protocol.
  7. Write the operating-model mapping and seed the removal ledger from the audit.
- **Execution note:** Characterization first. Pin what the code does today, including the invalid SQL, as expected failures with a pointer to U4.
- **Patterns to follow:** The valid and broken fixture pair in the program management repository's `tools/tests/fixtures/`.
- **Test scenarios:**
  - A fixed use-case dictionary run through the delivery pipeline returns seven agent results with the same top-level keys on every run.
  - The minimal intake runs through all seven agents, and its output shape is pinned.
  - `ArtifactFormatter` with platform `postgresql` produces DDL containing `STRING`, recorded as an expected failure.
  - `pytest` from the repo root collects with zero errors.
  - An import of a module that does not exist fails `tests/test_imports.py`.
- **Verification:** CI is green on a push. `CLAUDE.md` makes no claim the audit contradicted.

### U2. Contracts package

- **Goal:** Typed, published contracts for intake, each agent output, the delivery context and the run record.
- **Requirements:** R2, R4
- **Dependencies:** U1
- **Files:** `delivery/__init__.py`, `delivery/contracts/intake.py`, `delivery/contracts/agents.py`, `delivery/contracts/context.py`, `delivery/contracts/run_record.py`, `delivery/contracts/export.py`, `docs/contracts/*.schema.json`, `tests/unit/contracts/test_contracts.py`, `tests/unit/contracts/test_schema_drift.py`, `docker/requirements.txt`, `docs/adr/0002-contracts-as-pydantic-models.md`
- **Approach:** Derive each model from what the deterministic agents return today for both U1 fixtures, tightening types where the characterization tests show stable shape. A field absent from the minimal run is optional. Give every contract a version string. The export module writes one schema file per contract and has a check mode for CI. Do not wire the models into the pipeline yet.
- **Patterns to follow:** `DeliveryContext` in `docker/app/multi_agent_delivery.py`.
- **Test scenarios:**
  - Current output of each of the seven agents, for the full and the minimal U1 fixtures, validates against its contract.
  - An agent output missing a required field raises an error naming the field.
  - Changing a model field without re-exporting fails the drift test.
- **Verification:** Seven agent contracts, intake, context and run record exist as models and as schema files, and the drift check runs in CI.

### U3. Single pipeline loop

- **Goal:** One loop that every entrypoint calls, with contract validation at each handoff and repeatable output.
- **Requirements:** R1, R2, R3, R23
- **Dependencies:** U2
- **Files:** `delivery/pipeline/runner.py`, `delivery/pipeline/events.py`, `delivery/pipeline/agents/`, `delivery/pipeline/prompts/`, `delivery/pipeline/feedback.py`, `docker/app/multi_agent_delivery.py`, `docker/app/streamlit_artifact_viewer.py`, `docker/app/demo_runner.py`, `docker/app/feedback_loop.py`, `docker/docker/docker-compose.yml`, `docker/docker/Dockerfile`, `docker/docker/Dockerfile.streamlit`, `.dockerignore`, `tests/unit/pipeline/test_runner.py`, `tests/unit/pipeline/test_determinism.py`, `docs/adr/0008-single-loop-and-docker-build-context.md`
- **Approach:**
  1. Move the seven agents and their seven prompts into the package unchanged in behavior. Prompts load as package data (KTD11).
  2. Move `FeedbackLoop` into the package with the injected clock and identifier source. The runner records contract failures through it.
  3. Build the runner per KTD3, validating each output against its contract.
  4. Remove the unvalidated Claude call and its merge. U10 brings enrichment back behind contracts.
  5. Replace the inline loop in the viewer and the one in the demo runner with calls to the runner.
  6. Leave `docker/app/multi_agent_delivery.py` as a thin CLI over the runner.
  7. Move the Compose build context to the repo root and copy `delivery/` into the images per KTD11.
  8. Leave `databricks/app` untouched until U9.
- **Test scenarios:**
  - Two runs with the same intake, clock and identifier source produce equal results, excluding the feedback summary.
  - The minimal intake runs end to end with no validation stop.
  - `import delivery` succeeds inside the built Streamlit image.
  - The built image holds no demo media or output folders.
  - An agent that returns an invalid output stops the run, and the error names that agent and field.
  - The runner emits one start and one finish event per agent, in chain order.
  - The viewer module no longer references private orchestrator methods.
- **Verification:** The viewer in the Docker build produces artifacts for the fixture use case through the runner, and the U1 characterization tests still pass.

### U4. Validated artifact generation

- **Goal:** Artifacts rendered from contracts and checked before they are written.
- **Requirements:** R3, R13, R16, R17, R18, R19
- **Dependencies:** U3
- **Files:** `delivery/governance/classification.py`, `delivery/artifacts/ddl.py`, `delivery/artifacts/assertions.py`, `delivery/artifacts/lineage.py`, `delivery/artifacts/spec.py`, `delivery/artifacts/run_record.py`, `delivery/artifacts/validate.py`, `delivery/artifacts/templates/`, `docker/app/artifact_formatter.py`, `tests/unit/artifacts/`, `tests/integration/test_ddl_executes_postgres.py`, `docs/adr/0003-artifact-validation.md`
- **Approach:**
  1. Render DDL per dialect from the data-model contract and parse it per KTD5. A parse failure fails the run.
  2. Emit each quality rule as a SQL assertion that returns failing rows, replacing the Spark-only generated test suite.
  3. Build the lineage graph once and write it as `graph.json` and as a diagram block in the Markdown spec.
  4. Write the run record per KTD6.
  5. Write a validation report beside the artifacts listing each check and its result.
  6. Define column sensitivity types once in `delivery/governance/classification.py`: education-record and direct-identifier types replace the banking ones, each with a masking strategy. Artifacts and, from U5, intake both read this file.
  7. State in every generated spec that sensitivity flags are suggestions from column names and profiles, not a clearance.
- **Execution note:** Turn the U1 expected failures into passing tests one at a time.
- **Test scenarios:**
  - PostgreSQL DDL for the fixture use case contains no `STRING` type and parses.
  - Unity Catalog DDL for the same use case parses in the Databricks dialect and contains `USING DELTA`.
  - A view with a JOIN is emitted with FROM before JOIN.
  - PostgreSQL DDL applies cleanly to an empty database.
  - A not-null rule becomes an assertion that returns zero rows on clean data and the offending rows on bad data.
  - A column named `student_id` is flagged as an education-record identifier with a masking strategy.
  - The node and edge sets in `graph.json` equal those in the Markdown diagram.
  - Two runs differ only in the run record.
  - A data model that yields unparseable DDL fails the run and writes no SQL file.
- **Verification:** Every artifact type has a validator, and the validation report shows all checks passing for the fixture.

### U5. University governance policy

- **Goal:** Replace the banking governance model with a policy that advises in Sandbox and blocks only promotion.
- **Requirements:** R9, R10, R11, R12, R13, R14, R15, R24
- **Dependencies:** U2, U4
- **Files:** `delivery/governance/policy.yaml`, `delivery/governance/evaluate.py`, `delivery/governance/tiers.py`, `delivery/governance/classification.py`, `delivery/contracts/intake.py`, `docker/config/config.yaml`, `docker/docker/bi_metadata_schema.sql`, `docker/prompts/*.txt`, `.claude/skills/*/SKILL.md`, `CLAUDE.md`, `tests/unit/governance/test_policy.py`, `tests/governance/test_no_banking_terms.py`, `docs/adr/0004-flag-and-record-governance.md`, `docs/program-management/banking-removal-ledger.md`
- **Approach:**
  1. Extend the intake contract with the R9 fields.
  2. Write the policy file and evaluator per KTD9, with the R12 checks as `blocks_promotion` and primary key, foreign key and quality-rule presence as `advisory`.
  3. Delete the unwired cluster: `intake_validator.py`, `completion_scorer.py`, `gatekeeper_summary.py`, `intake_gate_integration.py`, `admin_override.py`, `intake_gate_config.py`, `ui_guides.py`, `source_discovery_agent.py`, `docker/config/intake_gate_config.yaml`, and the two intake-gate documents. The last two modules lose their only importer here.
  4. Remove the approver constraint from `agent_knowledge_graph.py` and from `requirements_analyzer.txt`.
  5. Replace banking domains, business units and role lists in config with university defaults.
  6. Rewrite the four skills and the RACI in `CLAUDE.md` to the university roles.
  7. Apply the U4 column sensitivity types to intake columns, so intake and artifacts share one definition. Replace the banking seed rows in `bi_metadata_schema.sql` with the same types.
  8. Add the term scan test. Its allowlist holds the ledger, the decision records, and temporary entries for paths removed later, each naming its slice: the credit-risk corpus (U8), `databricks/` (U9), the legacy pipeline modules and prompts (U12).
- **Test scenarios:**
  - An intake with an unknown requestor role is rejected.
  - An exempt determination with no expiry passes the IRB check.
  - A human-subjects answer of "unsure" is an advisory gap in Sandbox and a blocking gap at promotion.
  - An intake column named `student_id` carries the same sensitivity type the artifacts assign it.
  - A Sandbox use case with no primary keys and no quality rules evaluates as ready, with two advisory gaps.
  - Human-subjects data with no IRB protocol blocks promotion with one gap naming the IRB check.
  - Human-subjects data with an IRB expiry in the past blocks promotion.
  - An IRB determination of "not human subjects research" passes the IRB check.
  - An expired data use agreement blocks promotion.
  - A use case with a group mailbox as owner blocks promotion.
  - A restricted column with no masking rule blocks promotion.
  - A student fellow requestor with no sponsoring faculty is rejected at intake.
  - Adding the string "SOX" to a tracked Python file fails the term scan.
- **Verification:** No approver, override or regulatory-standard code remains under `docker/app`. The ledger marks each removed item.

### U6. Persistence port and PostgreSQL adapter

- **Goal:** The wizard saves, the pipeline loads, and PostgreSQL is reached only through the port.
- **Requirements:** R6, R7, R8, R23
- **Dependencies:** U2, U5
- **Files:** `delivery/persistence/port.py`, `delivery/persistence/postgres.py`, `delivery/persistence/manifest.yaml`, `delivery/persistence/render.py`, `docker/docker/schema.sql`, `docker/docker/docker-compose.yml`, `docker/app/schema_setup.py`, `docker/app/streamlit_artifact_viewer.py`, `docker/app/graph_explorer.py`, `docker/app/demo_runner.py`, `docker/app/csv_bulk_loader.py`, `delivery/pipeline/feedback.py`, `tests/unit/persistence/test_manifest_render.py`, `tests/integration/test_postgres_repository.py`, `docs/adr/0005-persistence-port-and-table-manifest.md`
- **Approach:**
  1. Declare the manifest: use case, sources and columns, requirements, quality rules, stakeholders, governance record, run, artifact, lineage node and edge, PII finding, footprint, feedback, and the reference lists the wizard reads.
  2. Render `schema.sql` for PostgreSQL from the manifest and replace the current file. Approval, audit and override tables drop out because they are not in the manifest.
  3. Implement the adapter with save and load for use cases, runs, feedback and reference lists.
  4. Make `schema_setup.py` the only path that applies the schema: fix it for PostgreSQL and the `--environment standalone` argument, have it drop and recreate the manifest tables, remove the `schema.sql` init mount from the database service, and make the Streamlit service wait for schema setup to finish.
  5. Replace the direct `psycopg2` use-case loaders in the viewer, the graph explorer and the demo runner with the port's load call. Move the feedback loop's file writes behind the port.
  6. Retarget `csv_bulk_loader.py` and its Compose service to the manifest tables, or remove both if nothing loads through them.
  7. Collapse the platform vocabulary to two values, `postgres` and `databricks`, read in one place.
- **Test scenarios:**
  - Saving an intake and loading it by identifier returns an equal contract.
  - Saving the same use case twice updates it and creates no duplicate.
  - Loading an unknown identifier raises a not-found error, not an empty object.
  - The rendered PostgreSQL schema applies to an empty database.
  - Editing the manifest without re-rendering fails the drift test.
  - `docker compose config` validates, and the schema-setup service exits zero.
  - Schema setup run against a database holding the old schema leaves only the manifest tables.
  - No module under `docker/app` other than `schema_setup.py` and the wizard imports `psycopg2`. The wizard's turn comes in U7.
  - The viewer lists and loads a saved use case through the port.
- **Verification:** A use case submitted through a service call is read back by the pipeline runner from PostgreSQL in an integration test.

### U7. Wizard on services, university vocabulary

- **Goal:** The Streamlit app collects the university intake, calls services, and holds no SQL or pipeline logic.
- **Requirements:** R6, R9, R10, R11, R14, R23
- **Dependencies:** U5, U6
- **Files:** `delivery/services/intake.py`, `delivery/services/runs.py`, `docker/app/streamlit_app.py`, `docker/app/streamlit_artifact_viewer.py`, `delivery/services/reference.py`, `tests/unit/services/test_intake_service.py`, `tests/integration/test_wizard_submit.py`
- **Approach:**
  1. Add services for save draft, submit, run, and reading and editing reference lists. The app calls only these, including the unit admin panel that edits domains with raw SQL today.
  2. Rename fields and steps: owner and technical contact, unit, research or operational question. Replace the Stakeholders and Approvals step with People, without the approver checkbox.
  3. Add a Sensitivity and Ethics step for the R9 fields, with "unsure" as an allowed answer, handled per R12.
  4. Make the dimensional model and performance steps optional.
  5. Show the gap report on the review page, advisory and blocking gaps separated.
  6. Replace completion copy that promises approver notification.
- **Execution note:** Use Streamlit's `AppTest` for the submit path so the test needs no browser.
- **Test scenarios:**
  - Submitting a complete intake creates a Sandbox use case in PostgreSQL with an expiry 90 days out.
  - Submitting with human subjects marked "unsure" succeeds and shows an advisory gap pointing to the IRB office.
  - A fellow without a sponsor cannot submit and sees the field named.
  - The app module contains no `psycopg2` import and no SQL string.
  - Saving a draft and reloading it restores every step.
- **Verification:** A user can go from an empty wizard to rendered artifacts in the Docker build with no JSON fallback file written.

### U8. University demo corpus

- **Goal:** Replace the banking demo with a university scenario that the code itself generates.
- **Requirements:** R14, R15, R23
- **Dependencies:** U4, U7, U14
- **Files:** `tests/fixtures/student_retention/`, `docker/output/`, `docker/artifacts/`, `output/`, `tests/e2e_demo_output/`, `tests/stress/`, `tests/e2e/`, `databricks/volumes/app_data/test_data/`, `README.md`, `pitchbook/index.html`, `tests/integration/test_demo_regenerates.py`
- **Approach:**
  1. Build the fixture: registrar enrollment and grades, an advising system extract, and an IRB-covered survey under a data use agreement.
  2. Generate the demo artifacts with the pipeline and commit only the fixture and a small golden set.
  3. Remove the credit-risk corpus, the demo media and the one-off demo scripts from the tree.
  4. Replace the credit-risk stress and UI suites with tests that import application code.
  5. Reword `README.md` and the pitch page for the university model.
- **Test scenarios:**
  - Regenerating the demo from the fixture reproduces the committed golden artifacts.
  - The fixture evaluates with an education-record flag on registrar columns and a current IRB protocol on the survey source.
  - The graph explorer loads the generated `graph.json`.
  - The term scan passes with the credit-risk corpus entries removed from the allowlist.
  - The demo intake is built by uploading the fixture extracts through the U14 profiler, with no hand-typed columns.
- **Verification:** No file outside `databricks/` and the legacy modules describes a credit-risk use case, and the demo is reproducible from one command.

### U9. Unity Catalog adapter and shared package on Databricks

- **As built (2026-12-30, ADR 0013):** the adapter takes either the Databricks SQL connector or a notebook's Spark session; ten notebooks became three; the wizard is deployed as a Databricks App assembled from `docker/app`; no wheel is built, the notebooks import from the Git folder. Live verification is opt-in through `DELIVERY_TEST_CATALOG` and has not been run.

- **Goal:** Databricks runs the same package and the same pipeline as Docker.
- **Requirements:** R7, R8, R22
- **Dependencies:** U6
- **Files:** `delivery/persistence/unity_catalog.py`, `databricks/sql/`, `databricks/app/`, `databricks/notebooks/05_Run_Agentic_Solution.py`, `databricks/mcp_server/delivery_databricks_mcp.py`, `databricks/prompts/`, `tests/unit/persistence/test_unity_catalog_sql.py`, `tests/e2e_databricks/test_databricks_e2e.py`, `docs/adr/0006-databricks-consumes-shared-package.md`
- **Approach:**
  1. Render the Unity Catalog schema from the manifest and replace the hand-written files.
  2. Implement the adapter against the same port, with SQL generation separated from execution so it can be tested offline.
  3. Repoint notebook 05 and the MCP tool to the pipeline runner, giving `run_delivery_pipeline` one code path.
  4. Delete the duplicated modules and prompts under `databricks/`.
  5. Build `delivery` as a wheel. Notebooks install it, and the Databricks App, which uploads only `databricks/app`, lists it with `pydantic` and `sqlglot` in its dependencies. Move the feedback loop's Spark writes behind the adapter.
- **Test scenarios:**
  - The wheel builds and contains the prompts and the policy file.
  - The term scan passes with `databricks/` removed from the allowlist.
  - Every statement the adapter generates parses in the Databricks dialect.
  - The Unity Catalog and PostgreSQL schemas have the same table and column names.
  - The port's contract test suite passes against a fake executor for the Unity Catalog adapter.
  - With `DATABRICKS_HOST` set, the live suite saves and loads a use case. Without it, the suite skips.
  - No file under `databricks/` imports a module that lives only under `docker/app`.
- **Verification:** Offline checks pass in CI. Live verification is recorded as done or as not run, never implied.

### U10. Model enrichment behind contracts

- **Goal:** Optional model enrichment that cannot corrupt a run.
- **Requirements:** R5, R19, R20
- **Dependencies:** U3
- **Files:** `delivery/llm/client.py`, `delivery/llm/anthropic_provider.py`, `delivery/llm/quarantine.py`, `delivery/pipeline/runner.py`, `docker/requirements.txt`, `docker/config/config.yaml`, `tests/unit/llm/test_enrichment.py`, `docs/adr/0007-model-enrichment-and-quarantine.md`
- **Approach:** Implement KTD7. Record token usage and cost on the run record. Write accepted model output to the run folder and reference it by hash in the run record, and add a replay mode that renders artifacts from that stored output with no model call. Enrichment is off unless config enables it and a key is present. Read the current Anthropic SDK documentation before writing the provider.
- **Test scenarios:**
  - A replayed enriched run is byte-identical to the original.
  - With enrichment off, no client is constructed and output equals the deterministic baseline.
  - A fake provider returning valid structured output is merged, and the run record shows its token counts.
  - A fake provider returning output that fails the contract twice produces a quarantine file with the reason, and the run completes with deterministic output.
  - A provider error is recorded and does not stop the run.
  - The model identifier in the run record equals the configured one.
- **Verification:** A run with a real key completes in the Docker image, and a run without one behaves exactly as before.

### U11. Promotion, expiry and footprint

- **Goal:** Owners can promote a use case, see what expires, and see what it costs.
- **Requirements:** R10, R11, R12, R20
- **Dependencies:** U4, U5, U6
- **Files:** `delivery/services/promote.py`, `delivery/services/footprint.py`, `delivery/governance/tiers.py`, `docker/app/streamlit_artifact_viewer.py`, `tests/unit/services/test_promote.py`, `tests/unit/services/test_footprint.py`, `tests/integration/test_lifecycle_postgres.py`
- **Approach:** The promote service runs the policy check and moves the tier only when no blocking gap exists, recording who attested and when. The effective tier is computed from current dates whenever a use case is loaded, so a lapse takes effect with no scheduler. A CLI sweep persists those changes in bulk. The footprint service assembles the R20 figures and labels each as measured or declared.
- **Test scenarios:**
  - Promoting a use case with no blocking gaps moves it to Managed and records the actor.
  - Promoting with an expired agreement leaves the tier unchanged and returns the gap report.
  - A Sandbox use case 91 days old is marked Expired by the sweep, and one 89 days old is not.
  - Renewing an Expired use case returns it to Sandbox with a new expiry.
  - A Managed use case with a past IRB expiry reads as Sandbox with no sweep having run.
  - A Managed use case with an exempt determination and no expiry stays Managed.
  - Footprint for a run with no model calls shows zero tokens and a nonzero artifact size.
  - A declared storage estimate is labelled declared, and a PostgreSQL table size is labelled measured.
- **Verification:** The lifecycle diagram's transitions are each covered by a test.

### U12. Retire the legacy pipeline and dead modules

- **Goal:** Remove code that no entrypoint reaches.
- **Requirements:** R1, R14, R22
- **Dependencies:** U9
- **Files:** `docker/app/agent_orchestration.py`, `docker/app/bi_enhanced_agents.py`, `docker/app/bi_enhanced_orchestration.py`, `docker/app/run_agentic_solution.py`, `docker/app/agent_metadata_writer.py`, `docker/app/ddl_generator.py`, `docker/app/report_metadata_discovery.py`, `docker/prompts/`, `databricks/notebooks/01_Deploy_Schema_Old.py`, `docs/`, `tests/unit/test_no_dead_entrypoints.py`
- **Approach:** Confirm each file has no importer after U9, delete it, and delete the eight legacy prompts. Keep the graph stack (`agent_knowledge_graph.py`, `graph_query_layer.py`, `graph_explorer.py`), which the viewer uses for lineage, and implement or remove its two stubbed write methods. Archive documents that describe removed behavior.
- **Test scenarios:**
  - Every module under `docker/app` is imported by an entrypoint or a test, except the deferred BI modules, which the test lists as an explicit exemption.
  - No prompt file remains under `docker/prompts`, and every prompt in the package is loaded by an agent.
  - The term scan allowlist holds only the ledger and decision records.
  - The graph layer's persist call writes nodes and edges through the port, or the method no longer exists.
- **Verification:** The list of unreferenced modules from the audit is empty apart from the deferred BI modules.

### U13. dbt scaffold artifact

- **Goal:** An optional dbt project scaffold generated from the same contracts.
- **Requirements:** R16, R17
- **Dependencies:** U4
- **Files:** `delivery/artifacts/dbt.py`, `delivery/artifacts/templates/dbt/`, `tests/unit/artifacts/test_dbt_scaffold.py`, `tests/integration/test_dbt_scaffold_runs.py`, `requirements-dev.txt`
- **Approach:** Emit staging and mart models, a `schema.yml` with tests mapped from the quality rules, and a sources file. Validate model SQL with the parser and the YAML against a small structural check as the fast path. An integration test runs `dbt parse` and `dbt build` on the fixture scaffold against the Compose database, with `dbt-core` and `dbt-postgres` as test dependencies only.
- **Test scenarios:**
  - `dbt parse` and `dbt build` succeed on the fixture scaffold against PostgreSQL.
  - A not-null rule becomes a `not_null` test on the right column in `schema.yml`.
  - Every model's SQL parses in the target dialect.
  - Every `ref` in a model resolves to a generated model.
  - A use case with no quality rules yields a valid scaffold with no tests.
- **Verification:** The scaffold appears in the artifact folder and in the validation report.

### U14. Source file profiling and provenance

- **Goal:** A user starts from the files they have, not from an empty form.
- **Requirements:** R13, R25, R26
- **Dependencies:** U7
- **Files:** `delivery/profiling/profile.py`, `delivery/profiling/provenance.py`, `delivery/services/intake.py`, `delivery/contracts/intake.py`, `delivery/persistence/manifest.yaml`, `delivery/artifacts/lineage.py`, `docker/app/streamlit_app.py`, `tests/unit/profiling/test_profile.py`, `tests/unit/profiling/test_provenance.py`, `tests/fixtures/messy/`, `docs/adr/0009-file-profiling-at-intake.md`
- **Approach:**
  1. Profile an uploaded CSV or Excel file with `pandas`: column names, inferred types, null rates, distinct counts, candidate keys, and sensitivity suggestions from the U4 types.
  2. Record each file per R26 and add it to the lineage graph as the origin of its source table.
  3. Add an upload control to the Sources step that pre-fills tables and columns from the profile. Every pre-filled value stays editable.
  4. Suggest join keys across files where column names and value overlap agree, as advisory hints only.
  5. Keep no copy of the file. Only the profile and the file record are saved.
- **Test scenarios:**
  - A CSV with a header row yields one source table with a column per header and inferred types.
  - A column with unique non-null values is offered as a candidate key, and one with duplicates is not.
  - A file with a blank header, duplicate column names and a trailing empty column profiles without error and reports each problem.
  - An Excel workbook with two sheets yields two source tables.
  - A column named `netid` is suggested as a direct identifier, and the user can clear the suggestion.
  - Two files sharing a `student_id` column with overlapping values produce a join hint.
  - Uploading the same file twice records one file entry with the same checksum.
  - The lineage graph shows the file record upstream of its source table.
  - An empty file is rejected with a message naming the file.
- **Verification:** The three fixture extracts become a submitted Sandbox use case with no hand-typed table or column.

---

## Verification Contract

| Check | Command | Applies from |
|---|---|---|
| Unit and governance tests | `python -m pytest` from the repo root | U1 |
| Lint | `ruff check .` | U1 |
| Contract schema drift | `python -m delivery.contracts.export --check` | U2 |
| PostgreSQL integration | `python -m pytest -m postgres` with the Compose database up | U4 |
| Table manifest drift | `python -m delivery.persistence.render --check` | U6 |
| Compose validity | `docker compose -f docker/docker/docker-compose.yml config` | U1 |
| Docker smoke | Compose up, launch the fixture use case from the viewer, artifacts present | U3 |
| Docker smoke, report | Validation report present beside the artifacts | U4 |
| Docker smoke, wizard | Submit the fixture intake through the wizard, then run it | U7 |
| dbt scaffold | `python -m pytest -m postgres tests/integration/test_dbt_scaffold_runs.py` | U13 |
| Banking term scan | `python -m pytest tests/governance` | U5 |
| Databricks live | `python -m pytest tests/e2e_databricks` with `DATABRICKS_HOST` set | U9, opt-in |

Module paths for the two check commands are the intended entrypoints and are fixed when U2 and U6 land.

---

## Definition of Done

**Per slice**

- The slice's test scenarios exist as tests and pass, with every earlier slice's tests still passing.
- All Verification Contract checks that apply so far pass, and failures are reported with output, not summarized.
- Review: the diff holds no dead code, no broken reference on either target, and no banking term outside the allowlist. FERPA, IRB, lineage and run-record behavior from earlier slices is intact.
- Compound: `CLAUDE.md` states any new rule, command or anti-pattern. A decision record exists for any decision made. A regression test exists for any failure found during the slice. The removal ledger is current.
- The Docker Compose build starts and the smoke checks that apply so far pass (R23).
- Abandoned attempts are removed from the diff.

**Program**

- R1 through R26 are each covered by at least one passing test or a recorded manual check.
- No module is duplicated between `docker/app` and `databricks/app`.
- Databricks verification status is stated plainly as verified live or verified offline only.

---

## Appendix

### Sources

- Engineering audit findings: `docker/app/agent_orchestration.py` (generic LLM path), `docker/app/multi_agent_delivery.py` (optional Claude call, hardcoded model, cost never incremented), `docker/app/streamlit_artifact_viewer.py` (inline loop), `docker/app/streamlit_app.py` (`save_to_unity_catalog`), `docker/app/schema_setup.py`, `docker/app/graph_query_layer.py` (stubbed writes), `docker/docker/docker-compose.yml` (`--environment standalone`), `output/UC-2026-001/sql/ddl_complete.sql`.
- Governance footprint: `docker/app/intake_validator.py` (five gates), `docker/app/completion_scorer.py` (SOX branch), `docker/app/agent_knowledge_graph.py` (approver constraint), `docker/docker/schema.sql` (approval and override tables), `docker/docker/bi_metadata_schema.sql` (`ref_pii_types`).
- Program management frameworks, from `Data_Program_Management_Resources`: `Data_Product_Certification_Framework` (tiers, pillars, pre-flight report, contract schema in section 8.2), `Data_Governance_Standards` (classification, catalog fields), `Data_Quality_Standards` (severity ladder), `Agentic_AI_Standards` (charter, registry, AGT-MUL-01, AGT-MUL-02, AGT-HUM-01), `Machine_Learning_Standards` (STD-EXP-002), `Vendor_Risk` (intake YAML), `REFRESH_LEDGER.md` (ledger pattern), `tools/agent_lint.py`.
