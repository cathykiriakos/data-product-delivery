# Changelog

Nothing has been released. Everything below is on stacked branches waiting to be merged to `main`, listed in the order they were built. Each entry names its pull request and, where there is one, its decision record.

## Unreleased

### Dependencies (#24)

- pandas 2.3.3 and plotly 5.24.1 in the Docker image and the Databricks app. Floors raised to ruff 0.17.8 and databricks-sql-connector 4.11.0.
- Held back, and ignored by Dependabot: pytest 9.2 (it needs `packaging>=24`, Streamlit 1.30 needs `<24`), networkx 3.7 (it needs Python 3.12) and mcp 2 (it removes the `FastMCP` import the MCP server uses).
- The `setuptools` build floor stays at 68, and Dependabot no longer proposes it.

### D8: the expiry column means the same thing in every domain (ADR 0022)

- The `use_case.irb_expiry` column, filled only by the education pack and read by nothing, is `expires_on`: the earliest expiry among the intake's data use agreements and the active pack's expiry facts. `Governance.earliest_expiry()` computes it and `UseCaseSummary` carries it. Manifest version 5; a database at version 4 needs `--recreate`.
- A date fact in `facts.yaml` may carry `expiry: true` to say it is a date on which an authority lapses. The education pack marks `irb_expiry`. The legal and finance packs record no date of their own yet, so their expiry is the agreement's.
- The intake contract and all three demos are unchanged.

### Review fixes from PR #17

- A column whose values look like Social Security numbers is suggested as a government identifier even when its name says student identifier, so it is left out and quarantined.
- A repaired header never takes a name another header has (`id,id,id_2` becomes `id,id_3,id_2`), and a new version of a workbook takes out the sheets it no longer has.
- A decision recorded on the Quarantine page is copied into the draft open in the wizard, so saving that draft does not undo it. Saving an edit of a submitted use case keeps its submission date and brings its quarantine records up to date.
- The CLI runs a stored use case through `run_stored`, so quarantine records are opened and decisions claimed. A run claims only the decisions its intake snapshot held. Generated SQL names the catalog the use case was read from.
- The MCP aging view filters by use case instead of failing. Engineering output 4.0.0: `file_origins` is required. The notebooks reach storage only through the repository (`create_volume`, `volume_path`), and the run notebook escapes the summary before showing it as HTML.

### D7: the finance pack (ADR 0021)

- A third domain pack, `finance`: customer, account and transaction data for a bank, lender, insurer or asset manager. Six YAML files, no Python: payment card numbers (removed by default in every profile), account and routing numbers, credit scores, income, balances, transaction detail and position data as types; customer information and the privacy notice, payment card data, material nonpublic information, financial reporting controls and model review as facts and checks; a four-question tree. Every file says no practitioner has reviewed it.
- The term scan allows the regulatory vocabulary of financial services inside `delivery/domains/finance/` and nowhere else, and a test holds that the exemption is used there and only there.
- A third demo, `tests/fixtures/account_attrition/`, built with `DELIVERY_DOMAIN_PACK=finance` from three seeded extracts. Its account extract carries a card number with no decision, so the demo always has one quarantined column. CI checks all three demos. The education and legal demos are byte-identical.

### D6: the legal pack and the shared person identifiers (ADR 0020)

- A second domain pack, `legal`: matter, time and client data for a law firm or legal department. Six YAML files, no Python: privileged content, matter narratives, client, matter and party identifiers as types; privilege, client confidentiality, protective orders, legal holds and the supervising attorney as facts and checks; a three-question tree. Every file says no attorney has reviewed it.
- `delivery/domains/core/sensitivity.yaml` holds the six person identifier types every pack shares. A pack takes them with `- include: core` and may add its own phrases to one. `core` is not a pack. Nothing else is shared: checks and the quarantine contract are copied per pack because they are wording.
- The sensitivity types, the disclaimer and the policy are read per pack when first needed (`sensitivity_types()`, `disclaimer()`, `load_policy(pack_id)`), not at import. The `SENSITIVITY_TYPES` and `DISCLAIMER` constants are gone. Tests switch packs with the `activate_pack` fixture.
- A second demo, `tests/fixtures/matter_outcomes/`, built with `DELIVERY_DOMAIN_PACK=legal` from three seeded extracts; `demo.yaml` names its pack and the build refuses another. CI checks both demos. The education demo is byte-identical.

### D5: the wizard renders the pack (ADR 0019)

- `facts.yaml` says how its facts are asked: an `intro` for the domain step and `sections`, each placed on the project, people or domain step. The wizard renders them in order, with a widget per fact kind, and keeps no domain wording of its own.
- The pack's decision tree is asked on the domain step one question at a time, from the tree's wording. Each answer is saved as it is given, and the outcome's label is shown when the walk reaches one.
- The review page explains the risk profile: the pack and appetite, the path of answers, the next unanswered question, and every setting changed from the pack defaults (`explain_profile`).
- A pack with a fact that no section and no tree asks, or a tree question that also sits in a section, fails at load.
- Switching the active pack changes every question with no code change; a test proves it with a second pack. The demo is unchanged.

### D4: domain facts in the intake contract (ADR 0018)

- `Governance` gains `domain` and `domain_facts`, validated against the active pack's `facts.yaml` (`delivery/domains/facts.py`). The education fields (education records, the ethics block, the requestor role and sponsor, the HIPAA question, funder and award) are facts of the education pack. Intake contract 3.0.0.
- An intake stored before this change converts on read: each fact names the field it replaced with `was`.
- A policy check reads a fact at `governance.domain_facts.<id>`, validated at load against the pack. The tree's questions are facts, so tree answers travel with the intake and set the profile of a review, a run and the Quarantine page.
- A student fellow without a sponsor is a blocking gap (`fellow_names_sponsor`), no longer a refused intake. Policy version 7.
- The demo intake is written in the new shape; the generated artifacts did not change.

### S5: dependencies

- pydantic 2.14.4, sqlglot 30.41.0, PyYAML 6.0.5, openpyxl 3.1.5 and psycopg2-binary 2.9.13, pinned alike in the test requirements, the Docker image, the Databricks app and the three notebooks. A test holds them in step, since Dependabot does not read a `%pip install` line.
- Dependabot ignores major updates of pandas, NumPy, pyarrow and plotly, and minor updates of Streamlit. Those move in a deliberate upgrade with the web app, not a weekly bump. The `pyproject.toml` floors are unchanged.

### D3: risk profiles and the decision tree engine (ADR 0017)

- A `RiskProfile` is resolved from three layers: pack defaults, the organization appetite (`DELIVERY_APPETITE` or `governance.appetite`, one of `conservative`, `balanced`, `exploratory`) and the outcome of the pack's decision tree. The appetite may loosen within the floors. An outcome may only tighten.
- `delivery/governance/tree.py` validates a tree at load (reachable, acyclic, every outcome led to) and walks it; an unsure answer takes the option marked `cautious`.
- An overlay that sets `GOVERNMENT_ID` to anything but REMOVE, makes KEEP a default, or makes a `floor: true` check advisory fails at load, naming the appetite or outcome.
- The profile sets check severity, default masks, the quarantine clock and the Sandbox expiry, and is recorded on the gap report (3.0.0) and the run record (1.1.0). New published contract `risk_profile` (1.0.0).
- The education pack gains `appetites.yaml` and `trees/project_risk.yaml`. Policy version 6: `restricted_columns_decided` is a floor. The demo is unchanged.

### D2: check primitives (ADR 0016)

- Eight check kinds in `delivery/governance/checks/primitives.py`. A policy rule declares a kind, a field path, an optional `when` condition and its wording; twelve of the seventeen education checks are now data. Five stay in Python, registered by id, each saying why.
- A policy file that names a kind, key, field path or Python check that does not exist fails when it is loaded, with the rule named.
- Policy version 5. No issue string, gap report field or demo golden file changed.

### S4: repository hygiene

- `.gitattributes` stores every text file with LF. `.editorconfig` matches.
- `.pre-commit-config.yaml` runs ruff, the standard whitespace and syntax checks, and the two `--check` commands for generated files.
- Dependabot watches the Python requirements and the GitHub Actions versions weekly.
- CI runs with read-only permissions, caches pip and cancels a superseded run.
- `SECURITY.md`, `CONTRIBUTING.md` and this file.
- The table manifest is included in the built package.

### S3: rename (#14, ADR 0015)

- The package is `delivery`, the product is Data Product Delivery, the environment variables start with `DELIVERY_`, the schema is `delivery` (manifest version 4).
- A scan test keeps the former name out of everything except the history documents.

### U12: retire the legacy pipeline (#13, ADR 0014)

- The eight-agent pipeline, the BI connectors, their prompts and schema, the override configs and the pre-refactor guides are removed.
- One config file. A test fails if a module under `docker/app` has no importer.

### U9: Databricks on the shared package (#12, ADR 0013)

- `UnityCatalogRepository` over the Databricks SQL connector or a notebook `spark` session.
- Three notebooks, a Databricks Apps bundle of the wizard, an MCP server and a rendered Unity Catalog schema, all calling the package.

### D1: domain packs (#11, ADR 0012)

- Sensitivity types, policy and disclaimer move into `delivery/domains/education/`. `DELIVERY_DOMAIN_PACK` selects a pack. Floors that no pack may lower are enforced in code.

### U1 to U8 and U14: the university refactor (#1 to #9)

- Typed contracts, one deterministic seven-agent loop, dialect-aware artifacts with validation, governance recorded and flagged rather than ruled on, a persistence port with a table manifest, the rebuilt wizard, file profiling with quarantine, and the generated student retention demo. See ADR 0001 to 0011.
