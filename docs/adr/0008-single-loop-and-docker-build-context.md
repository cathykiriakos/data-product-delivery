# ADR 0008: One pipeline loop, and a Docker build context at the repo root

- Status: accepted
- Date: 2026-12-12
- Slice: U3

## Context

There were three copies of the delivery loop: `MultiAgentDeliveryOrchestrator.execute`, an inline copy in the Streamlit viewer, and one in the demo runner. The viewer's copy, the one users ran, skipped output validation and feedback recording. Each copy reached into the orchestrator's private methods. One optional Claude call per agent merged model output into the result as `{**deterministic, **enriched}` with no schema check.

The contracts from U2 existed but nothing enforced them. The shared `delivery` package sat at the repo root, outside the Docker build context (`docker/`), so the images could not import it.

## Decisions

1. **One loop, in `delivery/pipeline/runner.py`.** `iter_pipeline` yields progress events and `run_pipeline` drains it. The viewer, the CLI and the demo runner render the same event stream. None of them holds loop logic.
2. **Every agent output is validated against its contract before the next agent sees it.** A contract failure stops the run. The error names the agent and each failing field, for example `data_modeling output failed its contract at facts: Field required`. It is also written to the feedback log.
3. **Soft checks stay separate from contracts.** `delivery/pipeline/checks.py` covers output that is well formed but too thin, such as no epics. A failed soft check is a warning and a feedback record. It does not stop the run.
4. **The unvalidated Claude call is removed.** The pipeline makes no model call. U10 brings enrichment back behind contracts, with a quarantine path.
5. **The clock and the identifier source are injected** into the runner, the feedback loop and the artifact formatter. Two runs with the same inputs produce equal results and byte-identical artifacts. Requirement R3 is met for the current artifacts ahead of U4.
6. **The agents moved into `delivery/pipeline/agents/` unchanged in behavior**, one module each. The characterization snapshot from U1 did not change. The seven prompts moved to `delivery/pipeline/prompts/` and load as package data.
7. **The Docker build context is the repo root.** Both Dockerfiles copy `delivery/` to `/app/delivery`, which `PYTHONPATH=/app` already covers. A root `.dockerignore` keeps tests, docs, output and media out of the context.
8. **CI builds both images** and runs the pipeline inside the Streamlit image. Developer machines do not all have Docker, so CI is where the build is proven on every push.
9. **`docker/app/_bootstrap.py`** makes `delivery` importable when an entrypoint script is run from a checkout that has not installed the package. It does nothing inside the image.

## Behavior changes

These are deliberate, and the only ones in this slice.

- A run whose artifact generation fails now ends `FAILED`. It used to end `COMPLETED` with an error in the list.
- The result no longer carries `total_cost`. It was declared, reported and never incremented. Cost returns with real numbers in U10.
- The viewer now records validation failures and feedback, because it runs the same loop as everything else.
- The CLI no longer requires a `config.yaml` in the working directory. The MCP server's command, which never passed one, now works.
- Feedback record identifiers take the last twelve characters of the identifier instead of the first twelve, so an injected sequential source does not collide.

## Alternatives considered

- **Keep the orchestrator class and have the viewer call `execute`.** Rejected: `execute` returns only at the end, which is why the viewer and the demo runner copied the loop in the first place. Events remove the reason to copy.
- **A callback argument instead of a generator.** Rejected: a generator lets a Streamlit caller render in its own control flow, and a plain caller ignore events entirely.
- **Convert agents to read typed contract objects now.** Rejected for this slice: it would change every agent at once with behavior at stake. Agents still read dictionaries, and the runner guarantees those dictionaries have passed validation.

## Consequences

- `databricks/app` still holds its own copies of the pipeline, the formatter, the feedback loop and the prompts. They are untouched until U9, and the two targets can drift until then.
- The moved agent modules and the formatter are exempt from the line-length rule. U4 replaces the formatter.
- The manifest still reports artifact paths under `output/` whatever `output_dir` is. The `files` list has the real paths. U4 fixes the manifest.
- The Compose stack itself has not been started since the build context moved. CI covers the image builds and `docker compose config`. A full `docker compose up` is still owed on a machine with Docker.
