# ADR 0010: Quarantine escalation as a contract, with an aging view and a nudge

Date: 2026-12-17
Status: Accepted
Extends: ADR 0009, decisions 13 to 15

## Context

ADR 0009 gave every omitted restricted column a quarantine record with two dates. Passing a date recorded a notice to the responsible person and the backup contact, and nobody else. The review of that slice asked for four things: the periods should be configurable with defaults of 3 and 14 days; data engineering should be told; escalation should be a tree that can be configured across owners, data stewards and engineering; and there should be one view of what is outstanding, how long it has been open, who it waits on, and a way to nudge that person. The request was that a data contract drive the outcome.

## Decision

1. **The `quarantine` section of `policy.yaml` is a published contract.** `QuarantinePolicy` in `delivery/contracts/quarantine.py` validates it, and its JSON Schema is `docs/contracts/quarantine_policy.schema.json`. An edit that names a role that does not exist, repeats a step name, has no step for the day a record opens, or sets the acknowledge period no shorter than the decide period is refused when the policy is read.
2. **The periods default in the contract.** `acknowledge_within_days` is 3 and `resolve_within_days` is 14 when the file leaves them out. The file can set any other values.
3. **Roles are data.** A role is filled either from the project's intake (`owner`, `backup_owner`, `requestor`) or by a list of contacts that is the same for every project. The shipped policy defines four: responsible person, backup contact, data steward and data engineering. The last two are placeholder team names with no address.
4. **Escalation is an ordered list of steps.** Each step has a name, a trigger, a number of days past that trigger, and the roles to tell. `OPENED` counts from the day the record opened, so a step can fire on age alone. `ACKNOWLEDGEMENT_OVERDUE` and `RESOLUTION_OVERDUE` count from the missed date. A step records one notice per time the record is opened, and the notice carries the step name. The shipped tree tells the responsible person and data engineering on day zero, adds the backup contact and the data steward when acknowledgement is late, tells all four when the decision is late, and tells them again a week after that.
5. **No step does anything but record a notice.** ADR 0009, decision 14, stands. No step stops a run, changes a tier or puts a column back.
6. **The aging view is a contract too.** `OutstandingIssue` is one row per open record: when it was first seen, days open, what it waits for, who it waits on, days overdue, the latest escalation step and who that step told, and the nudges so far. `delivery.governance.quarantine.outstanding` builds a row from a record, its intake and a date. The Quarantine page shows the rows as a table under three counts, with an overdue filter and a CSV download of the same fields.
7. **Who a record waits on is derived.** Before acknowledgement it is the responsible person, then the backup contact, then the requester. After acknowledgement it is the person who acknowledged.
8. **A nudge is a recorded notice from a named person.** It is addressed to whoever the record waits on and to everyone the latest step told. `nudge_wait_days` (1 by default) is the least time between two nudges on one record. A nudge is not an escalation step and does not move any date.
9. **A deployment can supply its own policy file.** `DELIVERY_POLICY_FILE` names a YAML file to read in place of the shipped one. It replaces the whole policy, including the promotion checks, so it must be a complete file.

## What was not done

- **No delivery.** A notice is still a record. Nothing sends mail or posts to chat, so "data engineering is told" means their name is on the notice and on the aging view. The CSV download is the only way a list leaves the application. This is the main gap.
- **No automatic repeat.** A step fires once per opening. Repeats come from adding steps or from a nudge.
- **No per-source data steward.** The data steward role is one contact list for every project. A steward per source system needs a field on the source, which the intake does not have yet.
- **No business-day calendar**, as before.
- **No login.** The name on a nudge is typed text, like the names on an acknowledgement and a decision.

## Consequences

- The quarantine record contract is at 1.1.0: a notice gains `step` and `sent_by`, and there is a `NUDGE` kind. The policy is at version 4. Two schemas are added, for 14 in all. No table changes.
- Tests that assert who a notice goes to read the shipped tree, so changing the tree in `policy.yaml` changes those expectations.
