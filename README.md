# Data Product Delivery

A delivery platform for university data products. A faculty PI, an institutional researcher, an administrative unit or a student fellow describes a project and its source data, and the platform turns that intake into a checked design: table definitions, masked views, data quality assertions, a lineage graph and a delivery summary.

It is built for prototyping on messy data from more than one source. Nothing stops a prototype. Governance facts are recorded and shown, and they block only the move from a Sandbox project to a Managed one.

This repository is the refactor of an earlier banking-oriented platform. `CLAUDE.md` holds the audited state of the code, the rules for changing it and the commands. The decisions are in `docs/adr/`.

## What it does

1. **Intake.** A Streamlit wizard collects the project, its sources, the governance facts and the quality rules. The domain's own questions and its decision tree come from the active domain pack, and the review page shows the risk profile they produce. Uploading a CSV or Excel extract profiles it and fills in the tables, columns, types and keys. The file is read once and not kept. Its checksum, supplier and received date are recorded.
2. **Governance check.** A policy file (`delivery/domains/education/policy.yaml`) is evaluated against the intake. It reports gaps in two groups, ethics and privacy, and data design. It records what the requester said about FERPA, IRB review and data use agreements, and points to the office that decides. It makes no determination itself. The questions that belong to a domain are declared by the active pack in its `facts.yaml` and recorded on the intake as facts, so another domain's pack asks its own. How strict the checks, the default masking and the quarantine clock are comes from a risk profile: the pack's defaults, the organization's appetite (`DELIVERY_APPETITE`: conservative, balanced or exploratory) and the project's answers to the pack's decision tree. Nothing in a profile can loosen the floors.
3. **Sensitive columns.** Column names, and Social Security number shaped values, raise a suggestion. A flagged column with no decision is masked by default. A restricted column with no decision is left out of the design and quarantined: the run continues, a record opens with an acknowledge-by and a decide-by date, and an escalation tree in the policy file says who is told at each step. The Quarantine page lists what is outstanding, how long it has been open and who it waits on.
4. **Pipeline.** Seven deterministic agents run in order: assessment, architecture, modeling, engineering, quality, analysis and review. Each handoff is a Pydantic contract, published as JSON Schema under `docs/contracts/`. No model call is needed.
5. **Artifacts.** Every artifact is rendered, checked and only then written. SQL is parsed for the target dialect. A run that fails a check writes the validation report and nothing else.
6. **Storage.** One persistence port has a PostgreSQL adapter and a Unity Catalog adapter. Both schemas are rendered from one table manifest.

## Try the demos

The platform ships three domain packs, `education`, `legal` and `finance`, and a demo for each. Whoever installs it picks the pack with `DELIVERY_DOMAIN_PACK`; the default is `education`.

The education demo is a student retention study. It joins registrar enrollment and grades to an advising system export and to a belonging survey collected under an IRB protocol. Every value in it is synthetic.

```bash
pip install -r requirements-test.txt
python -m delivery.demo
```

This profiles the four extracts under `tests/fixtures/student_retention/extracts/`, adds the facts in `demo.yaml`, runs the pipeline and writes the artifacts to `output/UC-STU-2026-001/`. The enrollment extract carries a Social Security number column on purpose. Look for it in the output: it is not there, and the intake's gap report says why.

`python -m delivery.demo --check` confirms that the committed intake and golden artifacts are what the code generates.

The legal demo reports matter cycle time and outcomes from a matter register, time entries and a client intake register, all synthetic. Run it with the legal pack active:

```bash
DELIVERY_DOMAIN_PACK=legal python -m delivery.demo --dir tests/fixtures/matter_outcomes
```

The finance demo reports account attrition by product and channel from a customer master, an account extract and posted transactions, all synthetic. The account extract carries a payment card number column with no decision; it appears in no generated artifact. Run it with the finance pack active:

```bash
DELIVERY_DOMAIN_PACK=finance python -m delivery.demo --dir tests/fixtures/account_attrition
```

Its time entries carry a work product column and its client register a tax identifier. Neither is in the generated design, and the gap report says why.

## Run the application

```bash
cd docker/docker
docker compose up -d                                  # database, schema setup, web app
docker compose --profile seed run --rm demo-seed      # optional: load the demo
```

The web app is at http://localhost:8501. Set `POSTGRES_PASSWORD` before real use. Compose builds from the repository root, so run it from `docker/docker`.

## Develop

```bash
pip install -r requirements-test.txt
pip install pre-commit && pre-commit install   # optional: the lint and the generated-file checks before each commit
python -m pytest
python -m ruff check .
python -m delivery.contracts.export --check
python -m delivery.persistence.render --check
```

CI runs on Python 3.11. The wizard tests need Streamlit and run in their own CI job. The PostgreSQL tests need `DELIVERY_TEST_DATABASE_URL` pointed at a scratch database. `CLAUDE.md` lists the rest.

## Layout

| Path | What is there |
|---|---|
| `delivery/contracts/` | Typed contracts for the intake, each agent handoff, the run record and quarantine |
| `delivery/pipeline/` | The single orchestration loop and the seven agents |
| `delivery/artifacts/` | Rendering and validation of SQL, assertions, lineage and documents |
| `delivery/governance/` | The policy file, the gap check, column sensitivity and quarantine rules |
| `delivery/profiling/` | The file profiler |
| `delivery/persistence/` | The storage port, the PostgreSQL and Unity Catalog adapters, and the table manifest |
| `delivery/services/` | What the screens and the command line call |
| `delivery/demo.py` | Builds and runs the demo |
| `docker/app/` | The Streamlit wizard and viewer, and the command-line entry points |
| `docker/docker/` | Dockerfiles, Compose file and the rendered schema |
| `databricks/` | The Databricks target: three notebooks, a Databricks Apps bundle of the wizard and an MCP server, all over the shared package |
| `docs/adr/` | Decision records |
| `docs/program-management/` | The university operating model and the ledger of removed banking assumptions |

## Two ways to deliver

The same package runs on two targets. Docker Compose with PostgreSQL is the local and self-hosted path, described above. Databricks with Unity Catalog is the cloud path: three notebooks, a Databricks Apps bundle of the same wizard and an MCP server, all calling `delivery/`. `databricks/README.md` has the steps. Nothing in the pipeline, the governance checks or the artifacts differs between them except the SQL dialect and the storage adapter.

## Project files

`CONTRIBUTING.md` is the short guide to making a change, `SECURITY.md` says what the platform handles and how to report a problem, and `CHANGELOG.md` lists what each stacked branch adds. The repository has no license file yet; that is the owner's decision.

## What is not here yet

- No login. Names on decisions, acknowledgements and nudges are typed text.
- No email or chat delivery. Quarantine notices are records, shown on the Quarantine page and downloadable as CSV.
- The Databricks target is verified offline only. No live run against a workspace has been recorded.
- The governance wording was reviewed by model personas of an IRB administrator and a privacy officer, not by those offices. Have them read it before real use.
