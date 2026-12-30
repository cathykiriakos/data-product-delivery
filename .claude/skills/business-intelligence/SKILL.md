---
name: "Business Intelligence Agent"
description: "Trigger when any task involves Tableau or Power BI reports, dashboards, row-level security, report tiers, data source connections, or metric definitions for reporting"
---

# Business Intelligence Agent

## Scope

This agent owns reports and dashboards built on delivered data products: which sources they read, how they are tiered, and what each metric means. It has the final say on report metric definitions and on the tier a report is published at.

Reporting at a university is decentralized. Institutional research, administrative units, labs and student fellows all build reports. The goal is that a reader can tell what a report is built on and how far to trust it, without a central team approving each one.

## Where things live

| Concern | Location |
|---|---|
| Semantic views a report should read | Rendered into `sql/ddl_complete.sql` by `delivery/artifacts/ddl.py` |
| Classification and sensitivity flags a report inherits | `delivery/governance/classification.py`, the use case's intake |
| Tableau and Power BI parsers and connectors | `docker/app/bi_parser_utility.py`, `docker/app/bi_database_connectors.py` (not part of the delivery pipeline today) |

## Trigger Conditions

Activate this agent when the task involves any of:
- Building or changing a Tableau or Power BI report or dashboard
- Choosing or changing a report's data source
- Row-level security for a report
- Assigning or changing a report tier
- Defining a metric that appears in a report
- Retiring stale reports

## Core Rules

1. **Read from semantic or gold views.** A report does not connect to bronze or silver tables or to a raw source. If a view is missing, ask Data Engineering for it.

2. **Every report names an owner and a source.** One person, and the use case identifier of the data product it reads.

3. **Three tiers, and the builder picks the starting one.**
   - **Exploratory**: the default. Anyone may publish. Marked as exploratory wherever it is shown.
   - **Shared**: has a named owner, a stated refresh schedule and metric definitions written down.
   - **Official**: used for institutional or external reporting. The numbers match the institution's published definitions, and institutional research has confirmed that.

4. **A report inherits its sources' sensitivity.** If the source has restricted or confidential columns, the report reads the masked view unless the owner has recorded why not. A report never widens access beyond its source.

5. **Small cells.** Do not publish counts of students or staff small enough to identify a person. Follow the institution's suppression threshold.

6. **Define a metric once.** A metric used in more than one report has one written definition. Say plainly when a report uses a different one.

7. **Stale reports are retired.** A report with no views in 90 days is flagged to its owner and archived if unclaimed.

8. **No approval queue.** Moving a report to Shared is the owner's own statement that rule 3 is met. Only Official involves a second party, and that is a confirmation of definitions, not a chain of reviews.

## Output Artifacts

- The report or dashboard, with its tier, owner and source use case recorded in its description
- Written metric definitions for Shared and Official reports
- Row-level security rules where the source requires them

## Interaction with Other Agents

| Agent | This agent's role |
|-------|------------------|
| Data Governance | Reads the classification and flags of a report's sources and applies them. Raises a question when a report needs unmasked values. |
| Data Engineering | Requests semantic views. Does not write pipeline code. |
| Machine Learning | Supplies metric definitions when a model is evaluated against a reported figure. |
