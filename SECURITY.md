# Security

## Reporting a problem

This is a private repository. Report a vulnerability or a data handling concern to the repository owner directly, through a GitHub private vulnerability report on this repository or a direct message. Do not open a public issue and do not include real data in the report.

## What the platform handles

The platform records descriptions of data products: table and column names, data types, governance facts, and the profile of uploaded extracts (column names, inferred types, null counts, a handful of sample values). It does not store the extracts themselves. Nothing in this repository should ever contain a real student, patient, client or customer record. The demo under `tests/fixtures/student_retention/` is synthetic.

## Rules the code enforces

- Secrets come from the environment. `docker/config/config.yaml` holds no credential and `tests/test_config.py` fails if a secret-shaped key appears in it. `.env` is ignored by git; `docker/config/.env.example` lists the variables with no values.
- A column whose name or values suggest a government identifier is classified RESTRICTED and removed from the design unless a named person records a different decision. The floor is enforced in code, not only in the policy file (ADR 0012).
- The Databricks token, host and warehouse path are read from `DATABRICKS_*` variables or Databricks App resources and are never written to a file or an artifact.
- Images are built from an allowlisted context (`.dockerignore`) and CI checks that no test, document or media file ends up inside them.

## Dependencies

Dependabot opens a weekly pull request for Python packages and GitHub Actions. Versions the pipeline depends on are pinned in `requirements-test.txt` and `docker/requirements.txt`.
