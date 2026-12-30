# Banking removal ledger

One row for each banking-era or enterprise-approval item found in the 2026-12-12 audit. A slice that touches a row updates its status in the same commit. The pattern follows `REFRESH_LEDGER.md` in the program management repository.

Statuses: `open`, `removed`, `renamed`, `replaced`, `deferred`.

Line numbers are from the initial import and will drift. The file path is the stable reference.

## Remove

| ID | Location | Item | Slice | Status |
|---|---|---|---|---|
| BL01 | `docker/app/intake_validator.py` | Five blocking gates, including `approver_assigned`; financial-domain standards derivation | U5 | removed |
| BL02 | `docker/app/completion_scorer.py` | Second gate set; `SOX Compliance` and financial-domain branches | U5 | removed |
| BL03 | `docker/app/admin_override.py`, `docker/config/intake_gate_config.yaml` | Role-based override with audit log | U5 | removed |
| BL04 | `docker/app/gatekeeper_summary.py`, `intake_gate_integration.py`, `intake_gate_config.py` | Unwired gate UI and glue | U5 | removed |
| BL05 | `docker/app/agent_knowledge_graph.py` | `APPROVER_ASSIGNED` constraint, `APPROVES` edge, `GOVERNANCE_APPROVED` value | U5 | removed |
| BL06 | `docker/prompts/requirements_analyzer.txt` | Instruction to check `APPROVER_ASSIGNED` | U5 | removed |
| BL07 | `docker/docker/schema.sql`, `databricks/sql/schema_databricks.sql` | Tables `approvals`, `audit_log`, `workflow_state`, `admin_override_audit`, `admin_override_policy` Removed from the PostgreSQL schema in U6. The Unity Catalog copies remain for U9. | U6, U9 | open |
| BL08 | `docker/docker/schema.sql` | `use_case_implementation.governance_approval_status`, `governance_approver`, `governance_approval_date` | U6 | removed |
| BL09 | `docker/docker/schema.sql`, `databricks/sql/02_seed_reference_data.sql` | `IN_REVIEW` and `APPROVED` lifecycle statuses, `requires_approval` Removed from the PostgreSQL schema in U6. Databricks seeds remain for U9. | U6, U9 | open |
| BL10 | `docker/config/config.yaml`, `config.prod.yaml`, `databricks/config/` | Seven-year audit retention defaults, `use_case_approved` notification Removed from `docker/config` in U5. `databricks/config` remains for U9. | U5, U9 | open |
| BL11 | `docker/app/streamlit_app.py` | `is_approver` checkbox, "Stakeholders & Approvals" step, completion copy promising approver notification | U7 | done in U7 |
| BL12 | `docs/INTAKE_GATE_IMPLEMENTATION_PLAN.md`, `docs/INTAKE_GATE_CONFIGURATION_GUIDE.md` | Documents for the unwired gate | U5 | removed |
| BL13 | `docker/output/UC-CR-2026-001/`, `docker/artifacts/UC-CR-2026-001/`, `output/UC-2026-001/` | Credit-risk demo artifacts, partly hand-authored | U8 | removed in U8 |
| BL14 | `databricks/volumes/app_data/test_data/` | Credit-risk seed data. Used by the characterization fixture until U8. | U8 | open |
| BL15 | `tests/e2e_demo_output/` | Demo video, screenshots and one-off scripts | Import | removed |

## Rename

| ID | Location | Item | Slice | Status |
|---|---|---|---|---|
| BL20 | Wizard, config, schema | Business Owner, Technical Owner, Business Domain, Business Unit, business justification | U5, U7 | done in U7 |
| BL21 | `docker/config/config.yaml` | Stakeholder roles `Data Steward`, `Approver`, `Executive Sponsor` | U5 | renamed |
| BL22 | `docker/app/multi_agent_delivery.py` | Enterprise RBAC role names The architect agent's role descriptions were reworded in U4. The role names themselves are still enterprise ones. | U5 | open |
| BL23 | `delivery/pipeline/agents/review.py`, `delivery/artifacts/templates/` | `audit_status`, `audit_findings`, "Agent Audit". It is an internal quality review. Renamed to `review_status` and `review_findings`. The wording in `delivery/pipeline/prompts/review_summary.txt` is still open. | U4 | renamed |
| BL24 | `README.md`, `pitchbook/index.html` | "Enterprise AI platform" framing | U8 | open |
| BL25 | `tests/e2e/test_credit_risk_ui.py`, `tests/stress/` | Credit-risk test suites that import no application code | U8 | removed in U8 |
| BL26 | `docker/app/agent_orchestration.py`, `bi_enhanced_agents.py`, `bi_enhanced_orchestration.py`, `run_agentic_solution.py`, `agent_metadata_writer.py`, `ddl_generator.py`, `report_metadata_discovery.py`, `tableau_integration.py`, `bi_parser_utility.py`, `bi_database_connectors.py`, `docker/prompts/`, `docker/docker/bi_metadata_schema.sql` | The legacy eight-agent pipeline, the BI connectors and their prompts and seed table. Reached from no entrypoint. | U12 | removed in U12 |
| BL27 | `docs/user-guides/`, `docs/developer-guides/`, `docs/archive/`, `SOLUTION_ARCHITECTURE.md`, `MIGRATION_GUIDE.md`, `docker/README.md` | Guides describing the banking-era system | U12 | removed in U12 |

## Replace

| ID | Location | Item | Slice | Status |
|---|---|---|---|---|
| BL30 | `delivery/governance/classification.py` | PII types `CREDIT_CARD`, `BANK_ACCOUNT`, `FINANCIAL`. Replaced in the delivery pipeline by student identifier, education record, health and demographic types. `docker/app/bi_enhanced_agents.py` kept them until U12 deleted it. | U4, U12 | replaced |
| BL31 | `docker/docker/bi_metadata_schema.sql` | `ref_pii_types` seed rows citing GLBA and PCI-DSS | U5 | replaced |
| BL32 | `docker/prompts/senior_data_engineering.txt`, `architecture_designer.txt` | Banking PII lines, "(GDPR, CCPA)" | U5 | replaced |
| BL33 | `docker/config/config.yaml`, `docker/docker/schema.sql`, `databricks/sql/` | Banking business domains and units in seeds. Config done in U5, PostgreSQL schema seeds removed in U6, the hand-written Databricks SQL and the credit-risk corpus under `databricks/volumes/` deleted in U9. | U5, U6, U9 | removed in U9 |
| BL34 | `.claude/skills/*/SKILL.md`, `CLAUDE.md` RACI | Certify-and-sign-off model with signed data contracts | U5 | replaced |

## Build

A `Build` row is marked `replaced` when the missing capability exists.

| ID | Item | Slice | Status |
|---|---|---|---|
| BL40 | FERPA, IRB, agreement and funding fields at intake and in schema | U5, U6, U7 Intake contract and policy check done in U5. Schema is U6, the wizard is U7. | open |
| BL41 | Persistence for sensitivity findings | U6 | replaced |
| BL42 | Graph persistence, stubbed in `docker/app/graph_query_layer.py` | U12 Lineage nodes and edges are stored per run from U6. The stubbed `persist_to_database` and `load_from_database` were removed in U12. | replaced |
| BL43 | Cost capture in the delivery pipeline | U10 | open |
| BL44 | Run record for reproducibility | U4 | replaced |
| BL45 | Footprint reporting | U11 | open |
| BL46 | File profiling and file-level provenance | U14 | done in U14 |
