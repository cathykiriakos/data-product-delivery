# ADR 0001: Compound engineering loop and package layout

- Status: accepted
- Date: 2026-12-12
- Slice: U1

## Context

An audit on 2026-12-12 found that the repository's documentation described more than the code does. No unit test imported any orchestration, formatter, graph or intake module. `pytest` from the repo root failed at collection, two test files returned booleans that pytest counted as passes, and there was no CI or linter. Logic is duplicated between `docker/app` and `databricks/app`, and Databricks code imports modules that exist only under `docker/app`.

## Decisions

1. **Work proceeds in slices through a Plan, Work, Review, Compound loop.** The plan in `docs/plans/` defines fourteen slices. Each slice ends by recording what it learned in `CLAUDE.md`, a decision record, and a regression test. The loop is described in `CLAUDE.md`.
2. **Characterization tests come before behavior changes.** `tests/unit/` pins what the delivery pipeline and artifact formatter do today, on a full intake and a minimal one. Known defects are pinned as strict expected failures that name the slice that fixes them.
3. **Shared logic will live in a top-level `delivery` package.** `docker/app` and `databricks/app` become thin entrypoints. New code is written in the package, old modules are repointed to it, and old copies are deleted in the slice that makes them unreachable. The package itself starts in U2.
4. **Tooling is Python 3.11, `pytest`, `ruff` and GitHub Actions.** 3.11 matches the Docker image. `ruff` covers new code and the unit tests. Legacy modules are excluded until they move or are deleted, and are never auto-fixed.
5. **The offline suite needs only `requirements-test.txt`.** The pipeline imports only the standard library and PyYAML, so CI does not install Spark or Streamlit.

## Alternatives considered

- **Refactor in place under `docker/app`.** Rejected: it keeps bare-name imports and the cross-target coupling that already breaks Databricks.
- **Lint everything from day one.** Rejected: about 32,000 lines have never been linted, and auto-fixing unused imports in modules that use import-availability flags would change behavior before tests exist.

## Consequences

- The characterization snapshot must be regenerated on purpose (`UPDATE_SNAPSHOTS=1`) whenever a slice changes agent output.
- The seed fixture is still the credit-risk use case under `databricks/volumes/app_data/test_data`. U8 replaces it with a university scenario and the snapshot changes with it. Done on 2026-12-17: see ADR 0011.
- Local development on Python 3.14 runs the offline suite. The pinned wheels in `docker/requirements.txt` target 3.11.
