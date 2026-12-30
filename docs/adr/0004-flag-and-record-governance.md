# ADR 0004: Governance flags and records. It blocks only promotion.

- Status: accepted. Decisions 2, 9 and 10 are superseded by ADR 0006: an undecided restricted column now fails closed in the artifacts, the owner override was renamed and needs a name and a reason for a restricted type, and eight checks block promotion.
- Date: 2026-12-14
- Slice: U5

## Context

The governance model the platform inherited was built for a bank: five blocking gates at submission, an approver who had to be assigned, an 80 percent completeness threshold, an admin override with its own audit log, and standards derived from a business domain. The audit found that none of it ran. About 6,300 lines of intake-gate modules were imported by no entrypoint, and the wizard submitted with no check at all. One piece was reachable: an approver constraint in the knowledge graph used by the legacy pipeline.

A university works differently. Stakeholders are decentralized: a PI, an institutional researcher, an administrative unit, a student fellow. Much of the data is messy and exploratory. The real constraints are few and specific: FERPA for education records, IRB review for human-subjects research, the terms of data use agreements, and knowing who owns the data.

## Decisions

1. **Nothing blocks a prototype.** A use case with an empty governance block is a valid Sandbox use case. Every check is advisory in Sandbox.
2. **Checks block only promotion to Managed.** Six do: no individual owner, the human-subjects question unanswered, human-subjects data with no IRB determination, an IRB approval past its expiry, an expired data use agreement, and a restricted column with no masking strategy.
3. **Rules are data.** `delivery/governance/policy.yaml` holds each check's severity, title and guidance. `delivery/governance/evaluate.py` holds one function per check that reports issues. A test fails if the two lists differ. Changing what blocks is an edit to the YAML.
4. **The check is a pure function.** `evaluate(intake, today)` returns a `GapReport`: a ready flag and a list of gaps with check, severity, issue and guidance. The shape follows the pre-flight report in the certification framework. It is a published contract.
5. **The platform records and routes.** It records what the requester said about ethics review, education records and agreements, and its guidance names the IRB office, the registrar or the privacy office. It never states that a use is permitted.
6. **"Unsure" is a valid answer** to the human-subjects and education-records questions. It is the default. It raises a gap and says who to ask.
7. **IRB expiry is optional.** Only an approval with continuing review has one. Exempt determinations, approvals without continuing review and not-human-subjects determinations pass with no date, and a stale date on them is ignored.
8. **An owner is one named person.** A team or shared mailbox blocks promotion. The check reads an explicit `is_group` flag and the mailbox name.
9. **The owner has the last word on a column.** A source column row can carry `sensitivity` (`RESTRICTED`, `CONFIDENTIAL` or `CLEARED`) and `masking_strategy`. `flag_column` applies them over the name-based suggestion, and both the policy check and the engineering agent call it, so intake and artifacts cannot disagree.
10. **A restricted column with no strategy stays visible in Sandbox.** It passes through the masked view unmasked, the validation report counts it, and it blocks promotion. This is the Sandbox rule applied to masking, and it is the one place a prototype can expose a column its owner marked restricted.
11. **One hard rejection at intake:** a student fellow with no sponsoring faculty member. An unknown requestor role is also rejected, as any invalid enum is.
12. **A scan keeps banking vocabulary out.** `tests/governance/test_no_banking_terms.py` checks every tracked file. Paths a later slice clears are listed with that slice, and an entry with nothing left to clear fails the test.

## What was removed

- `intake_validator.py`, `completion_scorer.py`, `gatekeeper_summary.py`, `intake_gate_integration.py`, `admin_override.py`, `intake_gate_config.py`, `ui_guides.py`, `source_discovery_agent.py`, `docker/config/intake_gate_config.yaml`, and the two intake-gate documents.
- The approver constraint, the `APPROVES` edge type and the `GOVERNANCE_APPROVED` value in `docker/app/agent_knowledge_graph.py`.
- Banking seed rows in `docker/docker/bi_metadata_schema.sql`, replaced by rows that mirror the sensitivity types.
- Business domains, the Approver role, the `use_case_approved` event and seven-year retention in `docker/config`.

The four skills under `.claude/skills/` and the RACI in `CLAUDE.md` were rewritten from a certify-and-sign-off model to this one.

## Contract changes

| Contract | Version | Change |
|---|---|---|
| `use_case_intake` | 2.0.0 | Adds the typed `governance` block. |
| `governance_gap_report` | 1.0.0 | New. |
| `agent_senior_data_engineering`, `agent_quality_engineering` | 2.1.0 | Sensitive columns carry `source` (suggested or owner). |

## Alternatives considered

- **Slim the old gate and wire it in.** Rejected: it gated submission, and its checks (primary keys, foreign keys, a quality rule per source) are the wrong things to demand of a survey export.
- **Hard-code the checks.** Rejected: an institution will want to change what blocks without a code change, and severity in YAML makes the policy readable by someone who is not an engineer.
- **Block artifact generation when a restricted column is unmasked.** Rejected for Sandbox: it would be the one gate on a prototype. It blocks promotion instead. This is the decision most worth revisiting with the privacy office.
- **Derive required checks from classification or unit.** Rejected: that is the domain-to-standard mapping the banking model used.

## Consequences and known limits

- Nothing calls the policy check from the wizard yet. U7 shows the gap report, and U11 builds promotion and expiry. Until then the tier on an intake is a recorded field with no effect.
- With no authentication in the app, the owner and requestor are typed text.
- The group-mailbox check is a heuristic on the address. A person can still be recorded behind a role address by leaving `is_group` false.
- No external review of the FERPA and IRB wording has been done. Someone who works with the privacy office and the IRB should read `policy.yaml` before it is shown to requesters.
- The legacy eight-agent pipeline keeps its own banking PII types until U12.
