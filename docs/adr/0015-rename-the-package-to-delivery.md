# ADR 0015: Rename the package to `delivery` and the product to Data Product Delivery

Date: 2026-12-30
Status: Accepted

## Context

The platform began life as NiData, a banking data intake tool. The university refactor (U1 to U14), the domain packs (D1) and the retirement of the legacy pipeline (U12) removed the banking logic, but the name stayed on the Python package, the environment variables, the database schema, the Compose network and containers, the Unity Catalog default, the wizard title and the agent prompts.

Cathy asked on 2026-12-30 for a sanitized stand-alone version with the old name removed. Asked what to call it, she chose to match the repository: the product is Data Product Delivery and the package is `delivery`.

## Decision

1. **The package is `delivery`.** `nidata/` moved to `delivery/` with `git mv`, so history follows each file. Every import, the `pyproject.toml` name and package data, the Dockerfile copy lines, the notebooks, the app bundle and the MCP server use the new name.
2. **Environment variables use the `DELIVERY_` prefix.** `DELIVERY_DOMAIN_PACK`, `DELIVERY_POLICY_FILE`, `DELIVERY_CONFIG`, `DELIVERY_CODE_COMMIT`, `DELIVERY_CATALOG`, `DELIVERY_TEST_DATABASE_URL` and `DELIVERY_TEST_CATALOG`. The Databricks variables keep their vendor names.
3. **The database schema is `delivery`.** The manifest version rose from 3 to 4 because the schema name is part of every rendered DDL statement. A database set up under the old schema needs `--recreate`; no shared database exists yet, so nothing is migrated.
4. **Infrastructure names follow.** The PostgreSQL user and database, the Compose containers, network and volume, the CI images and the Unity Catalog default `delivery_dev`.
5. **The display name is Data Product Delivery.** The wizard title, the page titles, the viewer title, the application section of `config.yaml` and the first line of each agent prompt. Docstrings that named the product now describe the module.
6. **History keeps the old name.** The decision records, the plans and the ledger are not rewritten. `tests/governance/test_no_former_name.py` fails if the old name appears anywhere else, in file contents or in a tracked path.

## Consequences

- Anyone with a local `.env` from before this change must rename the `NIDATA_*` variables. `docker/config/.env.example` lists the new names.
- The artifacts the demo produces did not change. `python -m delivery.demo --check` passes against the committed golden files.
- The two rendered schema files changed only in the schema name and the version row.
- The repository name, `data-product-delivery`, is unchanged.
