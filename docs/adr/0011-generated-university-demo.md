# ADR 0011: The demo is a university scenario that the code generates

Date: 2026-12-17
Status: Accepted

## Context

The repository shipped a credit-risk demo: three folders of artifacts that the code could not regenerate, partly written by hand, with defects the audit recorded (Spark types under a PostgreSQL header, a join before its `FROM`). Two test suites named after it imported no application code. The seed fixture every characterization test used was the same banking use case, loaded from the Databricks sample folder.

## Decision

1. **The demo is a student retention study.** It joins registrar enrollment and grades to an advising system export and a belonging survey collected under an IRB protocol. It exercises education records, an IRB determination with an expiry, a data use agreement, a student fellow with a sponsoring faculty member, and file provenance. Every value is synthetic.
2. **Tables and columns come from the files.** The four extracts under `tests/fixtures/student_retention/extracts/` are profiled by the same function the wizard's upload uses. `demo.yaml` holds only what a person would enter: the project, where each file came from, the governance facts, the join columns, two column decisions and four quality rules.
3. **One command builds it.** `python -m delivery.demo` builds the intake and writes the artifacts. `--check` compares the committed intake and golden files with what the code generates, `--write` rewrites them, and `--store` submits the intake to the configured database the way the wizard does.
4. **A small golden set is committed.** `intake.json`, and under `golden/` the table definitions, the quality assertions and the lineage graph. The run record, the summaries and the validation report are not committed, because they repeat the same content or differ between runs by design.
5. **The demo carries one undecided restricted column on purpose.** The enrollment extract has a Social Security number column. The design leaves it out, the gap report names it as the one thing blocking promotion, and submitting the demo opens a quarantine record. The values use the `000` area number, which is never issued.
6. **The shared test fixture is the demo.** `full_use_case` now loads the committed intake. Tests of the CSV seed format write their own small folder.
7. **Compose seeds the demo.** The `demo-seed` service replaces `csv-loader` and runs `python -m delivery.demo --store`. CI checks that the use case, its run, its artifacts and its open quarantine record are in the database.
8. **The banking demo is removed outside `databricks/`.** The three artifact folders, the two credit-risk suites, `demo_runner.py` and `demo_seed.sh` are deleted. `README.md` and the pitch page are rewritten for the university model and make no claim the code does not meet.

## What was not done

- **The Databricks sample folder is unchanged.** `databricks/volumes/app_data/test_data/` still holds the credit-risk use case, and the opt-in Databricks tests still read it. U9 moves that target to the shared package and replaces the folder.
- **The older guides are not rewritten.** The files under `docs/user-guides/` and `docs/developer-guides/` and `SOLUTION_ARCHITECTURE.md` describe the earlier system. Lines with banking terms were removed so the term scan passes, and the README says the guides are out of date. They go with the legacy modules in U12.
- **No browser test replaces the deleted one.** The wizard is covered by `AppTest`. A click-through in a real browser is still unverified.
- **No stress suite replaces the deleted one.** It asserted on mocks. Load behaviour is untested.

## A defect this slice found

The graph explorer could not load any `graph.json` written since file nodes were added in U14. Its graph class did not know the `SOURCE_FILE` node type, and the loader caught the error and fell back to a graph built from the intake, with no files in it. The node type is added and the demo test loads the golden graph with the explorer's own class.

## Consequences

- The term scan's pending list no longer has any U8 entry.
- The demo folder is marked `-text` in `.gitattributes`, because each file's checksum is part of the intake.
- A change to an agent, a template or the profiler that alters the demo output fails `test_demo_regenerates.py` until `python -m delivery.demo --write` is run and the diff is committed.
