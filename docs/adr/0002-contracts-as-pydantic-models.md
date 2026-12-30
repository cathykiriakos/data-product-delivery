# ADR 0002: Contracts as Pydantic models with published JSON Schema

- Status: accepted
- Date: 2026-12-12
- Slice: U2

## Context

Agents passed plain dictionaries to each other. Nothing checked their shape, so a missing key surfaced several agents later as a `KeyError` or, more often, as a silent default from `.get()`. Pydantic was pinned in `docker/requirements.txt` and never imported.

## Decisions

1. **Every handoff has a Pydantic v2 model in `delivery/contracts/`.** There is one model per agent output, plus the use-case intake, the delivery context and the run record. `AGENT_CONTRACTS` maps each agent name, in chain order, to its model.
2. **Contracts are strict.** Unknown fields are rejected (`extra="forbid"`). A producer cannot add a field without changing the model, its version and its schema file. The one exception is the intake's master record, which passes extra columns through until U5 tightens it.
3. **No field is optional in an agent output.** The models were derived from the full fixture and from a minimal one with a single source table. Both produce the same keys. A sparse intake yields empty lists, not missing fields, so a prototype does not hit a validation stop.
4. **Each contract is published as JSON Schema in `docs/contracts/`.** `python -m delivery.contracts.export` writes the files and `--check` fails when any file is stale, missing or orphaned. CI runs the check. The schema carries the version as `x-contract-version`.
5. **Pydantic is pinned to one exact version** in `docker/requirements.txt` and `requirements-test.txt`. Schema output can differ between Pydantic releases, and the drift check compares text.
6. **Nothing is wired into the pipeline in this slice.** U3 validates at each handoff. This slice proves the models fit today's output.

## Alternatives considered

- **Hand-written JSON Schema as the source of truth.** Rejected: two definitions to keep in step, and no typed objects in Python.
- **Dataclasses with manual checks.** Rejected: that is what `_validate_agent_output` already does, with a few `isinstance` calls that only warn.
- **Permissive models (`extra="allow"`) everywhere.** Rejected: a model that accepts anything documents nothing, and model enrichment in U10 needs a hard boundary.

## Consequences

- Changing an agent's output means changing its model, bumping `contract_version`, and re-running the export, in one commit.
- `Relationship.from_` uses the alias `from`, because `from` is a Python keyword. Dump with `by_alias=True` to get the agent's original keys.
- `review_summary` still names its fields `audit_status` and `audit_findings`. They are an internal quality review. The rename is ledger item BL23, in U4.
- The data architect's `bronze_tables[].columns` and `silver_tables[].columns` are always empty today, so they are typed as open rows until something fills them.
