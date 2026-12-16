# ADR 0009: Intake starts from uploaded files, and an omitted restricted column is quarantined

- Status: accepted
- Date: 2026-12-16
- Slice: U14
- Extends: ADR 0006, decision 1

## Context

Before this slice a user typed every table and column into the wizard. The people the platform is for arrive with extracts: a registrar file, a survey export, a spreadsheet from an advising office. Nothing recorded where a file came from.

This is also the first slice in which the platform reads real data. ADR 0006 left one question open for it: whether a run should stop outright when a restricted column has no recorded decision. Cathy decided it on 2026-12-16: the run continues and omits the column, and the column stays in quarantine, with deadlines for next steps, notifications, an acknowledgement, and a resolution that feeds back into the design.

## Decisions

### File profiling

1. **Profile with the standard library and `openpyxl`, not `pandas`.** The plan named `pandas`. A profile is counts over strings, which needs no data frame, and without `pandas` the profiler's tests run in the plain test environment and in every CI job. Type inference is ours and is small: boolean, integer, decimal with its scale, date, timestamp, otherwise text. A number with a leading zero is text, because it is a code.
2. **The file is not kept.** It is read in memory once. What is stored is the file record and, on each column row, its inferred type, null rate and distinct count. A profile holds counts and never a value.
3. **The checksum identifies the file.** Uploading the same bytes twice records one file, with the latest details. A file with a known name and a new checksum is a new version and takes the old record's place.
4. **The file record is part of the intake document.** `source_files` is a typed list on the intake contract: name, SHA-256, size, format, tables, row count, profile date, supplier, date received and agreement reference. It adds no table, in line with ADR 0005. A file with no supplier or received date is an advisory gap (`source_files_documented`).
5. **The file is in the lineage graph.** The engineering output carries `file_origins`, and the graph shows `file.<name>` upstream of `source.<table>` in both `graph.json` and the diagram.
6. **Column names are cleaned.** A header becomes lower case with every run of other characters replaced by `_`, so it is safe as a column name. A blank header, a repeated header and a trailing empty column are repaired and each repair is reported to the user.
7. **Every pre-filled value stays editable.** The Sources step shows each table's columns as text. Saving an edit keeps what else is recorded on a column whose name did not change.
8. **Values can raise a flag the name does not.** A column whose values are shaped like a Social Security number is suggested as a government identifier whatever it is called. The suggestion is stored on the row as `profiled_type` and read by the same `flag_column` rule as a name. This is the only value pattern. Bare nine-digit numbers are not matched, because too many other things look like that.
9. **Join hints are advisory.** Two tables that share a column name and at least half of the smaller side's distinct values get a hint. Nothing is marked for the user. The comparison uses digests of the values, salted with a value made when the process starts, held in the browser session only and never saved.
10. **A file over 100 MB is refused**, because the whole file is read into memory. The message asks for a sample.

### Quarantine

11. **The run continues and the column is omitted.** This confirms ADR 0006, decision 1, for the case it left open. A restricted column with no recorded decision (one its owner marked restricted, or any government identifier) is left out of every generated table and view. Submitting and running both go through.
12. **Every omitted column has a quarantine record.** The record names the column and the reason, and carries two dates: acknowledge by, and decide by. It is opened when the use case is submitted, and again at the start of any run that finds a new such column. Records are stored as documents in one table, `quarantine_item`.
13. **The periods are policy data.** `policy.yaml` holds `quarantine.acknowledge_within_days` (3) and `quarantine.resolve_within_days` (14), in calendar days. Both numbers are placeholders to set with the privacy office.
14. **Passing a date sends a notice and changes nothing else.** The column stays out for as long as it takes. A missed date does not stop a run, delete anything or change a tier. This keeps to "records and routes": the platform makes sure the right people are told, and a person decides.
15. **Notices are records, addressed to named people.** Opening a record addresses the responsible person, or the requester if nobody is named. An overdue notice also addresses the backup contact. Each overdue notice is recorded once per time the record was opened. **No email is sent in this version.** The notices are shown on the Quarantine page. A mail or chat sender can read the same records later.
16. **Acknowledgement needs a name and is not a decision.** It records that a named person has seen the record. The column stays quarantined.
17. **Resolution is a decision on the intake.** Recording a decision from the Quarantine page writes it to the column row of the stored intake, with a name and a reason, which are required for every decision made there. The record closes and says what was decided: masked, kept in clear, left out for good, not sensitive, or removed from the source. A decision the column rule rejects, such as hashing a government identifier, is refused and nothing is saved.
18. **The loop closes on the next run.** The first completed run after a resolution is written on the record as `applied_in_run`, so the record shows the decision reached a design. Clearing a decision later opens the record again with new dates, and keeps its history.
19. **The rules are pure.** `nidata.governance.quarantine.reconcile` takes the intake, the records so far and a date, and returns the records as they should be. Services load, apply and save.

## What was not done

- **No hard stop.** Rejected by the decision above. The reasons in ADR 0006 still hold, and quarantine adds the follow-up that omission alone lacked.
- **No email or chat delivery.** There is no mail service in either deployment yet. This is the main gap between this slice and a working notification.
- **No escalation beyond the backup contact.** Nobody outside the project is told when a date passes. Whether the privacy office should be is a decision for that office.
- **No business-day or holiday calendar.** The periods are calendar days.
- **No value patterns beyond the Social Security number shape.** Emails, phone numbers and names in free text are not detected from values.
- **No profiling of database sources.** Uploaded files only, as the plan scopes it.
- **Excel files are opened with `openpyxl` as is.** It does not guard against a crafted workbook that expands to a very large size. The size limit bounds the input, not the expansion. Acceptable while uploads come from the project's own users.

## Consequences

- The intake contract is at 2.2.0, the engineering output at 3.1.0, the policy at version 3, and the table manifest at version 3. An existing database needs `--recreate`.
- `Repository` has two new methods, `save_quarantine` and `list_quarantine`, and the contract tests cover them for every adapter.
- `submit` returns the quarantine records with the gap report. `run_stored` takes the date, opens or reminds records before the run, and marks resolved ones as applied after it.
- A value-based flag on a column named something harmless will surprise people. The Sensitivity step shows it like any other suggestion, and it can be cleared with a name and a reason.
