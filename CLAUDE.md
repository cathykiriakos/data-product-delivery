# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this project is

An agentic delivery platform for data products. A user describes a data product in a Streamlit wizard, and a seven-agent pipeline produces a requirements summary, DDL, a test suite, SDLC artifacts and lineage metadata.

The repository is being refactored from a banking governance model to a university operating model. The plan is `docs/plans/2026-12-12-0945-refactor-university-delivery-platform-plan.md`. Read its Goal Capsule and the active unit before changing code.

A second plan, `docs/plans/2026-12-30-domain-packs-and-risk-profiles-plan.md`, extends it to other domains (legal, finance) through domain packs and risk profiles, in slices D1 to D7. Cathy accepted its default decisions on 2026-12-30. D1 is done. On the same day she asked for the Databricks target to stay as a second way to deliver, so U9 was done next (ADR 0013).

Two deployment targets share the business logic:

- `docker/`: PostgreSQL, Docker Compose. This is the primary development target.
- `databricks/`: Unity Catalog (Delta Lake), through the same package. Three notebooks, a Databricks Apps bundle of the wizard, and an MCP server. See `databricks/README.md`.

Confirm which target is in scope before making changes. SQL syntax and configuration differ between the two (see `SOLUTION_ARCHITECTURE.md`).

## How work is done here: Plan, Work, Review, Compound

Every change belongs to one slice (U1 to U14, or D1 to D7 in the domain packs plan). One slice at a time.

1. **Plan.** The slice's unit in the plan names its goal, files and test scenarios.
2. **Work.** Write tests alongside the code. Keep the Docker build runnable.
3. **Review.** Run every check under Commands. Confirm the diff holds no dead code, no broken reference on either target, and no banking term outside the allowlist.
4. **Compound.** Update this file with any new rule, command or anti-pattern. Add a decision record under `docs/adr/` for any decision made. Add a regression test for any failure found. Update `docs/program-management/banking-removal-ledger.md`.

Stop and ask before a slice that deletes tracked files (U5, U8, U9, U12).

## Commands

`pre-commit install` runs the lint, the whitespace and syntax checks and the two generated-file `--check` commands before each commit. It is optional; CI runs the same checks.

```bash
# Tests and lint, from the repo root. These run in CI on Python 3.11.
pip install -r requirements-test.txt
python -m pytest
python -m ruff check .

# Contract schemas: check they are current, or rewrite them after a model change
python -m delivery.contracts.export --check
python -m delivery.contracts.export

# Platform schema: check the rendered file is current, or rewrite it after a manifest change
python -m delivery.persistence.render --check
python -m delivery.persistence.render

# Governance: the banking-term scan and the policy tests
python -m pytest tests/governance tests/unit/governance tests/unit/domains

# Domain pack: education is the default and, after D1, the only pack. Read once per process.
DELIVERY_DOMAIN_PACK=education python -m pytest

# Unity Catalog, live. Names a scratch catalog: its delivery schema is dropped and recreated.
DATABRICKS_HOST=... DATABRICKS_HTTP_PATH=... DATABRICKS_TOKEN=... DELIVERY_TEST_CATALOG=scratch python -m pytest -m databricks

# The Databricks Apps bundle of the wizard, from the repo root
python databricks/app/build.py

# PostgreSQL integration tests. They drop and recreate the bronze, silver, gold and
# semantic schemas, so point them at a scratch database. Without the variable they skip.
DELIVERY_TEST_DATABASE_URL=postgresql://user:pass@localhost:5432/scratch python -m pytest -m postgres

# Wizard tests. They need Streamlit, so they skip in the plain environment and run
# in the `app` CI job. Locally, use a Python 3.11 environment with docker/requirements.txt.
python -m pytest tests/unit/app
DELIVERY_TEST_DATABASE_URL=postgresql://user:pass@localhost:5432/scratch python -m pytest -m app
python -m ruff check docker/app/streamlit_app.py   # linted by name: docker/ is excluded

# Regenerate the characterization snapshot after an intended behavior change
UPDATE_SNAPSHOTS=1 python -m pytest tests/unit

# Docker target, from docker/docker
docker compose up -d
docker compose up -d --build
docker compose --profile seed run --rm demo-seed                          # build and submit the demo
docker compose run --rm schema-setup python schema_setup.py --recreate    # drops stored data

# Seven-agent pipeline from the CLI, from the repo root
python -m delivery.pipeline.cli --use-case-id UC-2026-001 --use-case-file data.json --platform postgresql

# The student retention demo (education pack), from the repo root
python -m delivery.demo             # build the intake from the extracts and write artifacts to ./output
python -m delivery.demo --check     # fail if the committed intake or golden files are out of date
python -m delivery.demo --write     # rewrite them after a deliberate change

# The matter outcomes demo (legal pack): the same commands with its pack active
DELIVERY_DOMAIN_PACK=legal python -m delivery.demo --check --dir tests/fixtures/matter_outcomes
# The account attrition demo (finance pack)
DELIVERY_DOMAIN_PACK=finance python -m delivery.demo --check --dir tests/fixtures/account_attrition
```

There are two platforms, `postgres` and `databricks`. The older names `postgresql`, `standalone` and `generic` are accepted and mean `postgres`. Without `--use-case-file`, the CLI loads the intake from the database when `DATABASE_URL` is set, and records the run.

The pipeline needs only the standard library, PyYAML, Pydantic, sqlglot and Jinja2, so the unit tests run without the full `docker/requirements.txt`. Tests that need Streamlit, pandas, Playwright, a PostgreSQL database or a Databricks SQL warehouse skip and say why.

## What the code does today

This section is the audited state as of 2026-12-12. Earlier documentation claimed more than the code does. Correct this section whenever a slice changes it.

**The seven-agent delivery pipeline is the product.** It lives in `delivery/pipeline/`. `runner.py` runs Assessment and Discovery, Data Architect, Data Modeling, Senior Data Engineering, Quality Engineering, BSA, and Review and Summary in sequence. The agents are deterministic Python in `delivery/pipeline/agents/`. The pipeline makes no model call. The prompts in `delivery/pipeline/prompts/` are kept for U10 and nothing sends them anywhere.

**The legacy eight-agent pipeline is gone.** U12 deleted `agent_orchestration.py`, `bi_enhanced_agents.py`, `bi_enhanced_orchestration.py`, `run_agentic_solution.py`, the Tableau and Power BI connectors, their eight prompts and `bi_metadata_schema.sql`. None of them was reached from an entrypoint, and none made a model call. `tests/unit/test_no_dead_entrypoints.py` fails if a module under `docker/app` has no importer again. What remains under `docker/app` is the wizard, the viewer, the graph explorer and its two graph modules, the error manager, and four thin entry scripts.

**There is one orchestration loop.** `iter_pipeline` yields progress events and `run_pipeline` drains it. The Streamlit viewer, the CLI (`delivery/pipeline/cli.py`, also reachable as `docker/app/multi_agent_delivery.py`), `delivery/demo.py`, the Databricks notebooks and the MCP server all render that event stream.

**The wizard saves through services.** `docker/app/streamlit_app.py` is seven steps of screens over `delivery/services/`. It collects the project, the people, source tables and columns, the sensitivity and risk step (the core governance fields, then the active pack's facts and its decision tree, rendered from `facts.yaml` and `trees/`), and optional rules and a target table. Submit stores a Sandbox use case through the `Repository` port and shows the gap report. Drafts save and reload. The viewer, the graph explorer, the demo runner and the CLI load a stored intake through the same port, and every run is recorded there. The wizard has not been clicked through in a browser: its tests drive the script with Streamlit's `AppTest`.

**Intake can start from files.** The Sources step takes CSV and Excel uploads. `delivery/profiling/` reads each file once in memory and returns its tables, cleaned column names, inferred types, null rates, distinct counts, candidate keys and sensitivity suggestions, and the wizard pre-fills the draft from that. The file is not kept. Its record (`source_files` on the intake: name, SHA-256, supplier, date received, agreement) is, and the file appears in the lineage graph upstream of its source table. Join hints across files are advisory.

**An omitted restricted column is quarantined.** A restricted column with no recorded decision is left out of the design and the run continues. `delivery/governance/quarantine.py` keeps a record for it with an acknowledge-by and a decide-by date, notices from an escalation tree, an acknowledgement, and a resolution. The `quarantine` section of `policy.yaml` is the contract for the periods, the roles and the tree (`QuarantinePolicy`, ADR 0010). The Quarantine page is the aging view (`OutstandingIssue` rows, CSV download) and takes the acknowledgement, the nudge and the decision. A decision is written to the stored intake, and the first completed run after it is noted on the record. No email is sent: notices are records.

**The demos are generated, not written.** `tests/fixtures/student_retention/` holds four synthetic extracts and `demo.yaml`. `python -m delivery.demo` profiles the extracts, adds the facts in `demo.yaml`, and runs the pipeline. The committed `intake.json` and the three files under `golden/` are what that produces, and `tests/integration/test_demo_regenerates.py` fails when they drift. The `full_use_case` test fixture is this intake. The enrollment extract has a Social Security number column with no decision, so the demo always has one quarantined column. The legal pack's demo, `tests/fixtures/matter_outcomes/`, is built the same way with `DELIVERY_DOMAIN_PACK=legal` (`tests/integration/test_legal_demo.py`); its extracts come from the seeded `make_extracts.py` beside them, and its client register carries a tax identifier with no decision. The finance pack's demo, `tests/fixtures/account_attrition/`, is the same with `DELIVERY_DOMAIN_PACK=finance` (`tests/integration/test_finance_demo.py`); its account extract carries a card number with no decision. A `demo.yaml` names its pack under `domain_pack`, and the build refuses to run under another.

**PostgreSQL plumbing works.** `schema_setup.py` applies the platform schema and seeds pick lists. `csv_bulk_loader.py` stores use cases from a folder of CSV files. Both are thin entry scripts over `delivery.persistence`. The unit list is edited on the wizard's Units screen through `delivery/services/reference.py`. Graph persistence in `docker/app/graph_query_layer.py` is still `pass`, and is dealt with in U12.

**Contracts are enforced at every handoff.** `delivery/contracts/` holds a Pydantic model for the intake, each agent output, the delivery context and the run record, published as JSON Schema in `docs/contracts/`. The runner validates each agent output before the next agent runs. A failure stops the run and names the agent and field.

**Artifacts are checked before they are written.** `delivery/artifacts/` renders DDL for PostgreSQL or Databricks, data quality assertions, a lineage graph, two Markdown documents, a run record and a validation report. Seven checks run on the rendered text. If one fails, only the validation report is written and the run fails. The PostgreSQL output is applied to a real database in CI. The Databricks output is checked by a parser only.

**Domain facts live in a pack.** `delivery/domains/` finds the active pack (`DELIVERY_DOMAIN_PACK`, default `education`) and validates its `pack.yaml`. The education pack holds `pack.yaml` (identity, the disclaimer and the name of its tree), `sensitivity.yaml` (the column types), `policy.yaml` (checks, Sandbox expiry, quarantine contract), `appetites.yaml` (the three organization appetites), `facts.yaml` (the domain's questions) and `trees/project_risk.yaml` (the project decision tree). Three packs ship: `education`, `legal` (ADR 0020) and `finance` (ADR 0021). `delivery/domains/core/` is not a pack: it holds the six person identifier types every pack takes with `- include: core` in its `sensitivity.yaml`, and nothing else is shared. Checks and the quarantine contract are copied per pack, because they are mostly wording and the wording is the domain's. The wizard asks what the pack declares: `facts.yaml` names the sections, their order and the step each sits on, and the tree is walked one question at a time (ADR 0019). No domain wording is in the screens.

**The intake records the domain's questions as facts.** `Governance` holds what every domain records (who is asking, who is responsible, classification, agreements, tier, dates) plus `domain` and `domain_facts`, validated against the active pack's `facts.yaml` by `delivery/domains/facts.py` (ADR 0018). A policy check reads a fact at `governance.domain_facts.<id>`. Each question of the pack's tree is a fact with the node's id, so the tree answers travel with the intake. An intake stored before D4 converts on read through the `was` paths in `facts.yaml`. Intake contract 3.0.0, policy version 7.

**Sensitive columns are suggested from names, and an undecided one fails closed.** The types and the default treatment for each are in the active pack's `sensitivity.yaml` (student identifier, likely education record, health and demographic for education; privileged content, matter narrative, client, matter and party identifiers for legal; card number, account number, credit score, income, balance, transaction detail and position data for finance), on top of the shared person identifiers in `delivery/domains/core/sensitivity.yaml`. `delivery/governance/classification.py` reads them once per pack when first needed (`sensitivity_types()`, `disclaimer()`), enforces the floors and holds the matching and decision rules. A flag is a suggestion, and every spec says so. Until a person records a decision, a flagged column is masked in the generated design, and a government identifier or an owner-marked restricted column is left out of it.

**Governance is a policy check, shown on the wizard's review page.** `delivery.governance.evaluate.evaluate(intake, today)` returns a gap report from `delivery/domains/education/policy.yaml` (version 7, or the file named by `DELIVERY_POLICY_FILE`). The intake contract carries a typed `governance` block (requestor, responsible person, ethics review, agreements, classification). The review page explains the risk profile first (`explain_profile`: the pack, the appetite, the path of tree answers, and every setting changed from the pack defaults), then shows ethics and privacy gaps apart from data design gaps, and blocking apart from advisory.

**Every check runs under a risk profile.** `delivery/governance/profile.py` resolves a `RiskProfile` from three layers: the pack defaults, the organization appetite (`DELIVERY_APPETITE`, else `governance.appetite` in the config, else `balanced`, which is the policy file as written) and the outcome of the pack's decision tree (`delivery/governance/tree.py`). The appetite may loosen within the floors; a tree outcome may only tighten. The profile sets each check's severity, each type's default mask, the quarantine clock and the Sandbox expiry, and is recorded on the gap report and the run record (ADR 0017). `profile_for(intake, appetite)` resolves it for one intake from the configured appetite and the tree answers in the intake's facts; the runner, the review page, the Quarantine page and the services all go through it. Promotion and expiry are U11. The policy wording was reviewed by model personas, not by an IRB or a privacy office.

**The platform schema comes from one manifest.** `delivery/persistence/manifest.yaml` declares ten tables in the `delivery` schema, and `docker/docker/schema.sql` is rendered from it. The `use_case` columns beside the stored intake are projections for listing; `expires_on` is the earliest expiry among the agreements and the pack's `expiry: true` date facts, from `Governance.earliest_expiry()` (ADR 0022). `databricks/sql/schema.sql` is rendered from the same manifest, without a catalog, and the adapter applies the same statements with every name catalog-qualified. `bi_metadata_schema.sql` (24 tables, never applied) is still there for U12.

**Both targets run the same pipeline through the same package.** `delivery/persistence/unity_catalog.py` is the Unity Catalog adapter: `SqlRepository` with the Databricks dialect, a catalog, and either the Databricks SQL connector (a SQL warehouse, for the web app, the CLI and the MCP server) or a notebook's `spark` session wrapped as a DB-API connection. `open_repository` picks it when `DEPLOYMENT_MODE=databricks` and `DATABRICKS_HOST`, `DATABRICKS_HTTP_PATH`, `DATABRICKS_TOKEN` and `DELIVERY_CATALOG` are set. The three notebooks under `databricks/notebooks/` and the MCP server call services and hold no logic. The Databricks App is `docker/app` beside `delivery`, assembled by `databricks/app/build.py`. The target is verified offline (statements parse in the Databricks dialect, the rendered schema matches, the bundle matches Docker). No live run has been recorded.

## Architecture rules

- **Deterministic first.** The pipeline must produce complete artifacts with no model call. Model output is never merged without validation.
- **Agents describe, the artifact layer renders.** An agent never writes SQL and never names a dialect type. It emits logical types (`delivery/logical_types.py`) and structured descriptions. `delivery/artifacts/dialect.py` is the only place that knows how PostgreSQL and Databricks differ.
- **Render, check, then write.** Every artifact goes through `write_artifacts`. Do not write a file into a use case folder any other way. A new artifact needs a check in `delivery/artifacts/validate.py` and an entry in `ARTIFACTS`.
- **Only the run record may differ between runs.** No other artifact carries a timestamp, an identifier or a path.
- **One definition of sensitivity.** Column types, labels and masking strategies come from the active pack's `sensitivity.yaml`, loaded once by `delivery/governance/classification.py`. Match on whole name tokens, never substrings.
- **Domain facts are pack data, and the pack is chosen, not inferred.** A fact that would differ between education, legal and finance (a type, a phrase, a check's wording, a disclaimer) goes in a pack file, not in Python. Whoever installs the platform sets `DELIVERY_DOMAIN_PACK`. Never pick a pack from column names or intake answers.
- **Floors are code, and no pack may loosen them.** `_check_floors` in `classification.py` and `parse_pack` in `delivery/domains/__init__.py` reject a pack that drops `GOVERNMENT_ID`, gives it any strategy but `REMOVE`, makes `KEEP` a default, or has a disclaimer that stops denying a clearance. `refuse_loosened_floors` in `governance/profile.py` rejects an appetite or tree outcome that tries the same, or that makes a `floor: true` check advisory. A new floor is a check in those places and a test in `tests/unit/domains/` or `tests/unit/governance/`.
- **`delivery.domains` imports nothing from `delivery.governance` or `delivery.contracts`.** It only finds and reads pack files. The module that uses a file validates it, so the enums stay in one place and the import graph has no cycle.
- **Test a bad pack by parsing a dictionary.** Use `parse_pack` and `parse_sensitivity_types` on an edited copy of a shipped file. Never write a test pack into `delivery/domains/`.
- **One loop.** Anything that runs the pipeline calls `iter_pipeline` or `run_pipeline`. Do not copy the loop to get progress updates: render the events. Do not call an agent's `execute` outside the runner except in a test.
- **Inject the clock and the identifier source.** New code that needs the time or an identifier takes `clock` and `new_id` arguments. Calling `datetime.now()` or `uuid.uuid4()` inside pipeline or artifact code breaks the byte-identical guarantee, and `tests/unit/pipeline/test_determinism.py` will fail.
- **Contract failures stop the run. Soft checks warn.** Shape belongs in the contract. "Well formed but too thin" belongs in `delivery/pipeline/checks.py`.
- **The Docker build context is the repo root.** Dockerfile `COPY` paths are relative to the root. Anything the image needs must not be listed in `.dockerignore`. Entry scripts in `docker/app` that import `delivery` import `_bootstrap` first.
- **Shared code lives in `delivery/`.** `docker/app`, `databricks/notebooks` and `databricks/mcp_server` are entrypoints. Do not add logic to them. A notebook holds widgets, calls and output; if it needs a loop or a rule, that belongs in the package with a test.
- **Contracts are strict and versioned.** Every handoff has a model in `delivery/contracts/` that rejects unknown fields. To change an agent's output: change its model, bump `contract_version`, run the export, and commit all three together. No field in an agent output is optional. A sparse intake produces empty lists, not missing keys.
- **Pydantic is pinned to one exact version** in `docker/requirements.txt` and `requirements-test.txt`. Bump both together and re-run the export, because schema text can change between releases.
- **One definition per fact.** If the same table, prompt or rule exists in two places, one of them will drift. Prefer deleting the copy to syncing it.
- **Platform names in one place.** `delivery/platform.py` resolves the platform from `DEPLOYMENT_MODE`, then `PLATFORM_TYPE`, then config. Call `resolve_platform` or `parse_platform`. Never compare platform strings yourself.
- **Storage only through the port.** UI code, entrypoints and the pipeline call `Repository` methods and write no SQL. `open_repository` is the only place that picks an adapter, and each driver is imported in exactly one module: `psycopg2` in `postgres.py`, `databricks.sql` in `unity_catalog.py`. A new stored thing needs a table in the manifest, a method on the port, an implementation in `sql.py` and `memory.py`, and a contract test that runs against all of them.
- **The manifest is the schema.** Edit `delivery/persistence/manifest.yaml`, raise `version`, and run the renderer. Never edit `docker/docker/schema.sql` by hand.
- **Schema setup never drops or alters.** It creates what is missing. Recreating is the explicit `--recreate` flag. Do not make a start-up path destructive.
- **The intake is stored as one document.** Do not add a table per intake collection. Add a projected column to `use_case` only when something needs to list or filter by it.
- **Screens call services.** `docker/app/streamlit_app.py` calls `delivery/services/` (`intake`, `quarantine`, `reference`, `runs`) and nothing below it. No SQL, no repository method and no pipeline call belongs in a screen. A new action is a service function with a unit test, then a button.
- **The wizard's draft is the intake.** `st.session_state.draft` is a dictionary in the shape of the intake contract. A new field is added to the contract first, then to a step. Do not keep form state anywhere else.
- **Streamlit buttons act through `on_click` callbacks.** A callback reads widgets by key, changes the draft or the view, and returns. Do not call `st.rerun()`. Every wizard widget key starts with `w_`, so loading a draft can reset them.
- **An uploaded file is never stored.** `delivery/profiling/` reads it in memory and returns counts. Do not write an upload to disk, to the database or to `st.session_state`. A profile holds no value from the file, and a test checks that. The value digests used for join hints are salted per process and stay in the session.
- **The profiler uses the standard library and `openpyxl`.** Do not add `pandas` to it. Its tests must run in the plain test environment.
- **Quarantine rules are pure.** `reconcile(intake, items, today)` in `delivery/governance/quarantine.py` decides what the records should be. Services load, apply and save. Anything that stores an edited intake of a submitted use case, or runs one, calls `delivery.services.quarantine.sync`: `save_draft`, `submit` and `resolve_quarantined` do, and every entrypoint that runs a stored use case, the CLI included, goes through `run_stored`. A run claims a decision (`applied_in_run`) only when its own intake snapshot held it.
- **Error manager.** `get_error_manager()` in `utils/error_manager.py` returns a module-level singleton. Every method that touches `st.session_state` calls `_ensure_initialized()`, because the singleton outlives a Streamlit session and `session_state` does not.
- **Artifacts** are written to `<output_dir>/<use_case_id>/`: `sql/ddl_complete.sql`, `tests/dq_assertions.sql`, `tests/dq_assertions.json`, `delivery_summary.md`, `sdlc_artifacts.md`, `graph.json`, `run_record.json` and `validation_report.json`.

## University governance constraints

- Nothing stops a run. Governance checks advise in the Sandbox tier and block only promotion to Managed.
- A flagged column with no recorded decision fails closed in every artifact. A column flagged from its name is masked with its type's default. A column the owner marked restricted, and any government identifier, is left out. This is `flag_column` in `delivery/governance/classification.py`, and it is the one protection that does not wait for promotion.
- A column that is left out for want of a decision is quarantined, never dropped silently and never a reason to stop. The run continues without it. Its record carries two dates from `policy.yaml` (`quarantine`), and passing one records a notice and changes nothing else. Do not make a missed date stop a run, delete data or change a tier.
- Who is told, and when, comes from the escalation steps in `policy.yaml`. Do not name a role, a person or a number of days in `delivery/governance/quarantine.py`. A new kind of recipient is a role in the policy, and a new reminder is a step.
- An escalation step and a nudge record a notice and do nothing else. Neither moves a date.
- A quarantine record closes only when the intake holds a decision with a name and a reason, or the column is gone. Acknowledging it is not deciding it.
- A sensitivity suggestion can come from a column's values as well as its name (`profiled_type` on the row). The only value pattern is the Social Security number shape, and it wins over the name: a column named `student_id` that holds Social Security numbers is a government identifier. Add another pattern only with a decision record, because each one adds false positives.
- A default is not a decision. `ColumnFlag.decided` is true only when a person chose. `KEEP`, and `NOT_SENSITIVE` on a restricted type, count only with a name and a reason. A government identifier cannot be hashed or shortened.
- Governance rules are data. Severity and wording live in `delivery/domains/education/policy.yaml`. A check is a rule there with a `check` block (a kind from `delivery/governance/checks/primitives.py`, a field path, an optional `when`, and its wording), or, for the five shapes none of the nine primitives covers, a Python function registered by id in `delivery/governance/checks/python.py`. A kind, key, path or id that does not exist fails at load (ADR 0016). To change what blocks promotion, edit the YAML and add a decision record. A check that must block under every appetite carries `floor: true`.
- Read settings from the profile, not the policy. Code that needs a check's severity, a default mask, the quarantine periods or the Sandbox expiry takes a `RiskProfile` or reads `active_profile()`; it does not read `policy.yaml` directly. A run or a review sets the profile once with `use_profile`, and a service path outside a run (the wizard, the Quarantine page, a stored run's sync) gets it from `profile_for(intake, appetite)` so that all of them agree (ADR 0017, 0018).
- **A domain question is a fact, not a field.** Anything a requester answers that would differ between education, legal and finance goes in the pack's `facts.yaml` and is read as `governance.fact(id)` or at the path `governance.domain_facts.<id>`. Do not add a domain field to `Governance`. A fact that replaces a field names it with `was` so stored intakes convert. A date fact on which an authority lapses carries `expiry: true`, and nothing else is needed for the use case's `expires_on` to follow it.
- **The finance vocabulary stays in the finance pack.** The term scan (`tests/governance/test_no_banking_terms.py`) allows the regulatory vocabulary of financial services inside `delivery/domains/finance/` and nowhere else: not in the shared package, not in another pack, not in the finance demo or its tests (ADR 0021). Do not add a folder to `PACK_FOLDERS` for new code.
- **A pack owns its wording; `core` owns the person identifiers.** A new pack is six YAML files and no Python. It takes the shared types with `- include: core` and may only add phrases to them. Do not put a domain type, a check or a disclaimer in `delivery/domains/core/`, and do not read the pack at import time: call `sensitivity_types()`, `disclaimer()` and `load_policy()` where the value is used, so a test can switch packs with the `activate_pack` fixture (ADR 0020).
- **The wizard asks what the pack declares.** Do not write a domain label, heading, help text or option list in `docker/app/streamlit_app.py`. A new question is a fact in `facts.yaml` with a `section`, or a node of the tree with no section; the screens render it. A fact nobody asks fails at pack load (ADR 0019). A fact's widget key is `w_fact_<id>`.
- `delivery/governance/profile.py` is imported lazily by the pipeline runner because it reaches the pipeline's intake rows through the checks. Do not add a module-level import of the profile module to `delivery/pipeline/`.
- Eight checks block promotion: no named responsible person, the human subjects question unanswered or answered no with nobody named, a missing, pending or contradictory IRB decision, a passed IRB expiration date, a passed agreement end date, the education records question unanswered or answered yes with no basis, a restricted column with no recorded decision, and a de-identification level nobody confirmed. Everything else is advisory.
- "Unsure" is a valid answer to the human subjects, education records and health source questions. Accept it, raise the gap, and name who to ask.
- Only an approval with continuing review has an expiration date. Never require one for any other IRB decision. Every recorded IRB decision needs its protocol or determination number.
- The responsible person is one named person. A team or a shared mailbox is not. That person is not the owner of the source data: for student records that is the registrar. Do not write "data owner" for the PI.
- Where a rule needs to know who made a call (a "no" on human subjects, a basis for using education records, a de-identification level, a column kept in clear), record the name. The platform stores it and checks nothing.
- Never word a result as a clearance. `ready_for_promotion` is shown as "No blocking gaps recorded". Do not write cleared, shareable, compliant or certified.
- Masking is not de-identification. Do not let wording imply it.
- A sensitivity flag is a suggestion from a column name. Never word it as a finding, and never present the absence of a flag as a clearance. Generated documents carry the active pack's disclaimer (`delivery.governance.disclaimer()`), and a check fails the run if it is missing.
- The platform records FERPA, IRB and data use agreement facts and routes people to the privacy office or the IRB. It makes no legal determination, and no generated text may read as a clearance.
- Do not add approver assignment, multi-stage sign-off, admin override, or derivation of regulatory standards from a business domain.
- Do not introduce banking regulatory vocabulary. Every banking-era item is tracked in `docs/program-management/banking-removal-ledger.md`.

The operating model and its source frameworks are in `docs/program-management/university-operating-model.md`.

## Testing rules and anti-patterns

- A test must fail when the thing it checks is broken. Do not `return True` or `return False` from a test, and do not catch an exception and return. Use `assert`.
- Do not edit `sys.path` in a test. The root `conftest.py` puts `docker/app` on the path.
- Do not open files relative to the working directory, and always pass `encoding="utf-8"`. The suite must pass on Windows and Linux.
- Do not commit generated output. `output/` is ignored. Committed files named `test_*.py` under an output folder break collection.
- `docker/app` is excluded from `ruff` except the wizard, which CI lints by name, and so is `databricks/notebooks`, where `spark` and `dbutils` are provided at run time. The graph explorer and its two graph modules predate the refactor and use `try/except ImportError` flags for optional renderers. Never auto-fix them: removing an "unused" import changes behavior.
- Do not wrap an import in `try/except ImportError` to set an availability flag in new code. It hides real import errors.
- Anchor `.gitignore` patterns with a leading slash. An unanchored `use_case_*.json` once hid a contract schema file, which passed every local check and was missing from the commit. After adding files, confirm `git status` shows them.
- Docker is verified in CI, not on every developer machine. The `docker` job builds both images and runs the pipeline inside one. A change to a Dockerfile, the Compose file or `.dockerignore` is not verified until that job passes.
- `tests/governance/test_no_banking_terms.py` scans tracked files for banking vocabulary. Its allowlist names the slice that removes each remaining path, and an allowlist entry with no hits left fails the test, so finished cleanup cannot linger. Do not add an entry for new code.
- Never hard-code a parameter marker in `SqlRepository`. `Target.placeholder` is `%s` for PostgreSQL and `?` for Databricks. The SQLite shim in `tests/unit/persistence/conftest.py` rewrites `%s`, and a test checks the Databricks statements carry as many `?` as parameters.
- A Databricks notebook cannot be imported or run in CI. Keep each one to widgets, a few calls into the package, and output, so the code it calls is the code the tests cover.
- Do not import `delivery.governance.evaluate` from `delivery/governance/__init__.py`. The contracts import the sensitivity types from that package, and the cycle breaks imports.
- Never put a backtick or an apostrophe inside a shell heredoc, and never use an unquoted heredoc. An unquoted one runs anything in backticks as a command: a note mentioning a file path in backticks once tried to execute that file. Write files with the editor tools and put one-off scripts in a scratch folder.
- A raw statement on a shared test connection must be committed before the code under test runs, or that code's rollback undoes it and the test passes or fails for the wrong reason.
- SQLite appears in `tests/unit/persistence` only as a shim to exercise the repository's SQL without a database. It is not a backend. PostgreSQL behavior is proven in the `postgres` and `compose` CI jobs.
- A parser passing is not proof the SQL runs. sqlglot accepts `STRING` as a PostgreSQL type, and returns a generic `Command` node for some invalid statements. Check those by name, and prove PostgreSQL output on PostgreSQL.
- An integration test that skips proves nothing. The `postgres` CI job fails if any of its tests skip. When piping pytest through `tee` in a workflow, set `shell: bash` so `pipefail` keeps the exit code.
- Never match rows with `a.get(key) == b.get(key)` when the key can be missing on both sides. `None == None` once attached every column in the intake to every table without an identifier. Use `columns_of` in `delivery/pipeline/intake_rows.py`.
- A module that both `delivery.contracts` and `delivery.pipeline` need must not live inside either package. Importing a submodule runs the package `__init__`, which imports the other package, and the import cycles. `delivery/logical_types.py` is at the top level for this reason.
- Pin transitive dependencies that have a binary coupling. The image once failed at `import streamlit` because an unpinned `pyarrow` moved to NumPy 2 while `pandas==2.1.4` held NumPy at 1.26. `numpy` and `pyarrow` are now pinned in `docker/requirements.txt`. Bump them together with pandas.
- `subprocess.run` inside a test needs `stdin=subprocess.DEVNULL` on Windows, because pytest's captured stdin cannot be inherited.
- Test the wizard with `streamlit.testing.v1.AppTest` (see `tests/unit/app/test_wizard.py`). Three limits in Streamlit 1.30: after a `st.rerun()` in mid-script `AppTest` returns an incomplete screen, a pick list with `format_func` cannot be read back once it holds a value, and expanders are not exposed. Use callbacks, let a pick list hold the label it shows, and put text a test must read outside an expander.
- A test that needs an optional package and a database gets its own marker and CI job. `pytest.importorskip` at module level counts as a skip, and the `postgres` job fails on any skip, so the wizard's PostgreSQL test is marked `app`, not `postgres`.
- When a parser splits on a delimiter, test a value that contains it. The column list split `decimal(3,2)` at its comma until a test used one.
- To test Streamlit code without Streamlit installed, put a stand-in module in `sys.modules` (see `tests/unit/pipeline/test_entrypoints.py`).
- A Pydantic model whose name starts with `Test` needs `__test__ = False`, or pytest tries to collect it.
- Multi-line shell heredocs that contain apostrophes fail in Git Bash on Windows. Write files with the editor tools.
- `AppTest` cannot put a file in `st.file_uploader`. The wizard reads the upload box through one small function, `_uploaded`, and the tests replace it (see `_upload_app` in `tests/unit/app/test_wizard.py`).
- Never edit `tests/fixtures/student_retention/intake.json` or `golden/` by hand. Change the extracts, `demo.yaml` or the code, run `python -m delivery.demo --write`, and read the diff.
- The demo folder is marked `-text` in `.gitattributes`, because a file's checksum is in the intake and a changed line ending would change it. Keep that rule if the folder moves.
- A reader that swallows its own errors needs a test that calls the parser directly. The graph explorer could not read `graph.json` after file nodes were added, and fell back without a word, until the demo test loaded the file with `AgentKnowledgeGraph.from_json`.
- Do not commit generated output. `output/`, `docker/output/` and `docker/artifacts/` are ignored.
- Do not commit Excel fixtures. Build a workbook in the test with `openpyxl`. CSV fixtures for the profiler are in `tests/fixtures/messy/`.
- When a contract gains a field, the key snapshot changes. Regenerate it with `UPDATE_SNAPSHOTS=1` and read the diff: it should show only the new key.
- A strict expected failure that starts passing fails the suite. Convert it to a normal test in the slice that fixes the defect.

## Docker services (`docker/docker/docker-compose.yml`)

| Service | Port | Purpose |
|---------|------|---------|
| `postgres` | 5432 | PostgreSQL. It applies no schema itself. |
| (all built services) | | Build context is the repo root, so run Compose from `docker/docker` and let it resolve `../..` |
| `streamlit-app` | 8501 | Main web UI |
| `agent-orchestrator` | none | Long-running container for running the CLI by hand (`docker compose exec agent-orchestrator python multi_agent_delivery.py ...`) |
| `schema-setup` | none | One-shot. Creates the platform schema if missing and seeds empty pick lists. Safe on every start. The web app waits for it. |
| `demo-seed` | none | One-shot. Builds the student retention demo from its extracts and submits it (profile: `seed`) |
| `adminer` | 8080 | Database management UI |
| `nginx` | 80/443 | Reverse proxy (profile: `production`) |

## Agent skills and decision rights

Four skills under `.claude/skills/` cover the domains of data work. Each has a `SKILL.md`.

| Skill directory | Agent | Final say on |
|----------------|-------|--------------|
| `.claude/skills/data-governance/` | Data Governance | Sensitivity types, the promotion policy, DQ rule definitions |
| `.claude/skills/data-engineering/` | Data Engineering | Pipeline, contracts, DDL, dialect rendering |
| `.claude/skills/business-intelligence/` | Business Intelligence | Report tiers and metric definitions |
| `.claude/skills/machine-learning/` | Machine Learning | Feature definitions and model inputs and outputs |

When two skills overlap, Governance decides what must be recorded and what blocks promotion, and Engineering decides how it is built. Neither one approves the other's work: the checks in `delivery/domains/education/policy.yaml` and `delivery/artifacts/validate.py` do that.

### Who decides what

These are people at the university, not agents. The platform records their answers and does not make them.

| Decision | Who decides | What the platform does |
|----------|-------------|------------------------|
| Whether work is human-subjects research, and the determination | The IRB | Records the protocol, determination and expiry. Blocks promotion when none is recorded or an expiry has passed. |
| Whether records are education records, and the basis for using them | The registrar or the privacy office | Suggests from column names, records the answer, raises an advisory gap while it is unanswered. |
| Whether an agreement permits a use | The data provider and the owner | Records the agreement and its expiry. Blocks promotion when it has expired. |
| Data classification | The data owner, with the privacy office | Records it. Advisory gap when missing. |
| Which columns are masked and how | The data owner | Suggests a strategy per column. The owner can mark, clear or change it. |
| Promotion from Sandbox to Managed | The owner | Runs the policy check. Built in U11. |
| Schema, DDL and pipeline design | Whoever is building the data product | Renders and validates it. |
