# Changelog

Nothing has been released. Everything below is on stacked branches waiting to be merged to `main`, listed in the order they were built. Each entry names its pull request and, where there is one, its decision record.

## Unreleased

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
