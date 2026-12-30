# Changelog

Nothing has been released. Everything below is on stacked branches waiting to be merged to `main`, listed in the order they were built. Each entry names its pull request and, where there is one, its decision record.

## Unreleased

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
