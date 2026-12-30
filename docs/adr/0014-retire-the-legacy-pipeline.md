# ADR 0014: Retire the legacy pipeline and the modules nothing reaches

Date: 2026-12-30
Status: Accepted

## Context

The audit on 2026-12-12 found that the eight-agent pipeline under `docker/app` (`agent_orchestration.py`, `bi_enhanced_agents.py`, `bi_enhanced_orchestration.py`, `run_agentic_solution.py`) built prompts and discarded them, raised `NotImplementedError` on its generic model path, and was reached from no entrypoint. The Tableau and Power BI connectors beside it were reached only from that pipeline. `bi_metadata_schema.sql` declared 24 tables that nothing applied. Three override config files carried settings only those modules read. Twenty-three guides under `docs/` described that system. With U9 done, the Databricks notebooks that once imported these modules are gone too, so nothing anywhere needed them.

Cathy asked on 2026-12-30 for a sanitized version with the dead code removed.

## Decision

1. **Delete, do not archive in the tree.** The ten modules, the eight prompts, the seed table, the override configs, the Docker test scripts and the guides are removed. Git history keeps them.
2. **One config file.** `docker/config/config.yaml` holds the platform default, the catalog, the application name and the pick lists, and nothing else. Secrets and connection strings come from the environment. `.env.example` documents the variables for both platforms with no values.
3. **The image installs what runs.** `pyspark`, `databricks-sdk`, `anthropic`, `reportlab`, `markdown`, `Pillow`, `python-dotenv` and `networkx` leave `docker/requirements.txt`: no remaining module imports them. U10 adds the model client back when it is built.
4. **The graph layer keeps what the viewer uses.** `graph_query_layer.py` loses its stubbed `persist_to_database` and `load_from_database`. Lineage is stored per run through the repository port since U6.
5. **A test guards the folder.** `tests/unit/test_no_dead_entrypoints.py` fails if a module under `docker/app` has no importer and is not one of the four named entry scripts, if a prompt in the package is loaded by no agent, or if a legacy module name returns.
6. **The banking-term scan has nothing pending.** Its `PENDING` allowlist is empty. A new entry needs a slice that removes it.

## Consequences

- `docker/app` holds the wizard, the viewer, the graph explorer with its two graph modules, the error manager and four thin entry scripts. Everything else is in `delivery/`.
- The Compose file has no Tableau service and mounts no prompts folder. `DEPLOYMENT_MODE=postgres` replaces the two legacy variable names.
- The error manager no longer knows a Databricks notice. The adapter raises a plain error when a variable is missing.
- Documentation is the root `README.md`, `CLAUDE.md`, `databricks/README.md`, the decision records and the ledger.
