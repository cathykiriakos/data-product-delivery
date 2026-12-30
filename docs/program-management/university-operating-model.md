# University operating model

This document records how the platform's governance is meant to work for a university, and which frameworks from `Data_Program_Management_Resources` it adopts, lightens or drops. It is the reference for slices U5, U7, U11 and U14 in the refactor plan.

Status on 2026-12-15: the sensitivity types (U4), the policy check with its intake fields (U5) and the wizard that collects them and shows the gap report (U7) are implemented. An undecided restricted column is masked in, or left out of, every generated design (ADR 0006). Promotion and expiry (U11) are not built yet. The policy wording was reviewed by model personas of an IRB administrator and a privacy officer, not by those offices.

## Principles

1. **Nothing blocks a prototype.** A new use case lands in a Sandbox tier with no blocking gate. Checks advise.
2. **Checks block only promotion.** Moving a use case from Sandbox to Managed runs an automated pre-flight. A small set of checks can stop it.
3. **The platform records and routes.** It captures FERPA, IRB and data use agreement facts and points people to the privacy office or the IRB. It makes no legal determination. Sensitivity flags are suggestions from column names and file profiles, not a clearance.
4. **One individual owns each use case.** A PI or a unit head, by name. Not a mailing list.
5. **Footprint is visible.** Each use case shows what it costs in model tokens, artifact size and storage.

## Who uses it

| Role | Typical request | What they need from governance |
|---|---|---|
| Faculty PI | A research dataset joined from several sources | IRB and agreement facts recorded once, and a reproducible run record |
| Institutional researcher | Recurring reporting data products | Clear ownership, classification and lineage |
| Administrative unit | Operational analytics on student or staff records | Education-record flags and masking rules |
| Student fellow | A time-boxed prototype under a sponsor | A named sponsoring faculty member and an access end date |

A fellow cannot submit without a sponsor. No other role has a prerequisite.

## Tiers and lifecycle

| Tier | Meaning | How it is reached |
|---|---|---|
| Sandbox | Default. Expires 90 days after submission unless renewed. | Submitting the intake |
| Managed | The responsible person has attested that the promotion checks pass. No expiry. It means the recorded facts were complete on that date. It does not mean the data may be shared. | Owner promotes, pre-flight passes |
| Governed, Institutional | Reserved for stewarded and officially reported data. | Not implemented |

A Managed use case returns to Sandbox when an IRB expiry or an agreement expiry passes. The tier is computed from current dates whenever the use case is loaded, so a lapse needs no scheduler.

Managed is a recorded attestation. The application has no authentication, so the person recorded is typed text.

## Promotion checks

| Check | Sandbox | Promotion |
|---|---|---|
| Human-subjects data has a recorded IRB determination, and any recorded expiry is in the future | Advisory | Blocks |
| Human-subjects answer is "unsure" | Advisory, points to the IRB office | Blocks |
| Data use agreement has not expired | Advisory | Blocks |
| An individual owner is named | Advisory | Blocks |
| Every restricted column has a masking rule | Advisory | Blocks |
| Primary keys defined on source tables | Advisory | Advisory |
| Foreign keys documented | Advisory | Advisory |
| At least one data quality rule | Advisory | Advisory |

IRB determination types are: approved with expiry, approved without continuing review, exempt, and not human subjects research. The last three carry no expiry and pass.

The check returns a gap report: a ready flag and a list of gaps, each with a severity, the check name and the issue. The shape comes from the pre-flight report in the certification framework.

## Quarantine

A restricted column with no recorded decision is left out of every generated design, and the run continues without it. That covers a column its owner marked restricted and any government identifier, whether the flag came from the column's name or from the shape of its values in an uploaded file. Each such column gets a quarantine record. Decided on 2026-12-16 and recorded in ADR 0009.

| Step | What happens | Who |
|---|---|---|
| Opened | The record is created at submission, or at the start of a run that finds a new such column. A notice is addressed to the responsible person. | The platform |
| Acknowledge | A named person records that they have seen it. Due 3 days after opening. | The responsible person or the backup contact |
| Decide | A named person records a decision and a reason: mask, keep in clear, leave out for good, or not sensitive. Due 14 days after opening. | The person with authority over the column |
| Applied | The next completed run builds the design with the decision, and the record names that run. | The platform |

The periods, the roles and the escalation steps are in the `quarantine` section of `delivery/domains/education/policy.yaml`, which is a validated contract (ADR 0010). The periods default to 3 and 14 days. Passing a date does not stop a run, change the tier or remove anything: the column stays out until someone decides. Clearing a decision later opens the record again.

| Escalation step | When | Who is told |
|---|---|---|
| Opened | The day the record opens | Responsible person, data engineering |
| Acknowledgement overdue | The day after the acknowledge-by date | Responsible person, backup contact, data steward |
| Decision overdue | The day after the decide-by date | All four roles |
| Decision overdue, one week | Eight days after the decide-by date | All four roles |

The Quarantine page is the aging view. It lists every open record with the day it was first seen, days open, who it waits on, days overdue and who the latest step told, and it downloads as CSV. Anyone can record a nudge with their name, at most once a day per record. The data steward and data engineering contacts in the policy are placeholders.

Notices are records shown on the Quarantine page. No email is sent yet. The application has no authentication, so the names on an acknowledgement and a decision are typed text.

## Intake fields

Assembled from the vendor intake form, the certification request, the metric request template and the data contract schema in the program management repository. Fields marked (new) exist in none of them.

- **Request:** title, requestor name and unit, requestor role (new), sponsoring faculty and access end date for fellows (new), plain-language purpose, intended consumers.
- **Sources** (repeatable): provider name, provider type (internal unit, peer institution, agency, commercial) (new), delivery method, frequency, estimated volume, data subjects, classification, de-identification level (new), contains education records (new), contains human-subjects research data (new), data use agreement reference and expiry.
- **Ethics:** human-subjects research yes, no or unsure (new), IRB protocol number, determination type, optional expiry (new), funder and award number (new).
- **Ownership:** owner (an individual), technical contact, backup owner.
- **Footprint:** storage estimate, project end date, fund or grant account (new).
- **Reproducibility:** code repository, environment specification (new).
- **Files**: name, checksum, supplier, received date, governing agreement. Recorded when a file is uploaded and profiled. The file itself is not kept.

## Framework mapping

| Framework element | Call | Change for a university |
|---|---|---|
| Four certification tiers | Adopt lightened | Sandbox is the default. Only Sandbox and Managed are implemented. No CDO sign-off or change board. |
| Five pillars | Adopt lightened | Keep Ownership, Data Quality, Lineage, Access Control. Replace SLA with Freshness and Reproducibility. |
| Owner, steward, custodian | Adopt lightened | Owner is a PI or unit head. One person may hold two roles. |
| Five-stage certification flow | Adopt lightened | Three steps: request, automated pre-flight, owner attestation. |
| Decertification triggers, 90-day zero-use rule | Adopt as is | Drives Sandbox expiry. |
| Medallion gates | Adopt lightened | Keep audit columns and sensitivity tagging at landing. Drop the 7-day pass streak. |
| Data contract schema | Adopt lightened | Keep identity, ownership, columns with `pii` and `classification`, quality, lineage, usage agreement. Cut platform and SLA fields. |
| Four classification levels | Adopt lightened | Examples become education records and human-subjects data. Level names are configuration, to match the institution's own scheme. |
| DQ severity ladder, only CRITICAL blocks | Adopt as is | Business-day targets, no paging. |
| Seven test layers, config-driven tests | Adopt as is | Statistical layer optional. |
| Agent handoff rules (AGT-MUL-01, AGT-MUL-02) | Adopt as is | Structured fields, logged handoffs, upstream text treated as data. |
| Human gates (AGT-HUM-01) | Adopt as is | Few, meaningful gates. |
| Agent charter and registry | Adopt later | Deferred to follow-up work. |
| ML run metadata standards | Adopt lightened | Source for the run record: code commit, pinned dependencies, input hash. |
| Cost tagging and guardrails | Adopt lightened | Fund or grant account, PI and project end date replace cost center. |
| Vendor intake form | Adopt lightened | Becomes the data-provider block of the intake form. |
| Incident severity and record | Adopt lightened | Keep labels and record fields. Relax the clocks. |
| KPI registries | Adopt lightened | About eight measures: ownership, classification, lineage and metadata coverage, critical DQ pass rate, time to trust, stale asset rate, spend against budget. |
| Three Lines of Defense, auditing guides | Drop | The automated pre-flight replaces them. |
| 35 RACI tables | Drop | One short table over university roles. |
| Regulatory clock table | Drop | A pointer to the privacy office and the IRB. |
| AI-first stage gates | Drop | Built on SOX, SR 11-7 and BCBS 239. |
| Change advisory board | Drop | Risk-sized review without a board. |
| Vendor risk scoring | Drop | Central procurement and security review own it. |
| Semantic layer guidebook | Drop for now | Platform-specific. |

## What the source repository does not supply

The program management repository has no higher-education content. A search found no mention of universities, faculty, IRB, principal investigators or de-identification, and FERPA appears only as a noted gap. These are built in this repository:

- A use-case intake form.
- IRB protocol tracking with determination types.
- Data use agreements as records with an expiry.
- PI ownership and fellow sponsorship.
- De-identification level.
- File-level provenance for spreadsheets and extracts.
- A reproducibility record per run.
- Footprint reporting per use case.

Not built here, and deferred: publication records (DOI, repository deposit, embargo), research security and export control review, FERPA disclosure logging, and consent-scope tracking.

## Caveat

No external research on FERPA or IRB practice was done for this model. Before the governance slices ship, someone who works with the institution's privacy office and IRB should read the promotion checks and the wizard copy.
