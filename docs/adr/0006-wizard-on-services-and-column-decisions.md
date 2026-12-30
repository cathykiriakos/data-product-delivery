# ADR 0006: The wizard calls services, and an undecided restricted column fails closed

- Status: accepted
- Date: 2026-12-15
- Slice: U7
- Supersedes: decisions 2, 9 and 10 of ADR 0004
- Extended by: ADR 0009, which keeps decision 1 and adds a quarantine record for each omitted column

## Context

Three things were true before this slice.

The wizard saved nothing. Submit wrote a JSON file on PostgreSQL and did nothing on Databricks, it never collected a source table or a column, and its unit screen ran SQL against a table that no longer existed. It asked for a business owner, a business domain and an approver.

A restricted column with no masking decision stayed in clear in the generated design while a project was in Sandbox, and only blocked promotion. ADR 0004 named that as the decision most worth revisiting. Reading the code for this slice showed the check was also weaker than it looked: every name-matched type carried a default strategy, so a Social Security number passed on a default hash that no person chose.

Nobody who works with an IRB or a privacy office had read the policy wording. The project is not in production use, so the review was done by model personas of an IRB administrator and a privacy officer working with the registrar. Their regulatory points come from model knowledge and were not checked against a source.

## Decisions

### Column decisions

1. **The run does not stop. The column fails closed.** A flagged column with no recorded decision is protected in every generated artifact. A column flagged from its name gets the default masking for its type. A column its owner marked restricted, and any government identifier, is left out of every generated table and view.
2. **A default is not a decision.** `ColumnFlag.decided` is true only when a person chose a treatment. A restricted column that is not decided blocks promotion, including one the design is already masking by default.
3. **Two new treatments.** `REMOVE` leaves the column out. `KEEP` shows it in clear and counts only with a name and a reason. The old `NONE` is gone: there is no state in which a flagged column is unprotected and nobody is named.
4. **`NOT_SENSITIVE` replaces `CLEARED`.** The old word read as a privacy clearance. Marking a column not sensitive is one step when the name suggests a confidential type. When the name suggests a restricted type it needs a name and a reason, and until then the suggestion stands.
5. **A government identifier cannot be hashed or shortened.** A hash without a secret key can be reversed for a nine-digit number by trying every value, and the last four digits are still sensitive. The choices are remove, redact, or keep with a named decision.
6. **A data quality rule on a removed column is reported, not dropped.** It is listed in `dq_assertions.json` as not generated, with the reason that the column is not in the generated schema.

Both personas reached decision 1 independently. Stopping the run was rejected because the pipeline writes designs and moves no data, a flag can come from a column name nobody has confirmed, and a researcher who is blocked moves to a laptop where no office sees the work. The risk is the artifact, which people copy into a real warehouse, so the control is on the artifact.

### Policy, version 2

7. **A self-answered "no" on human subjects needs a name** when the data is about people. The platform records who said so and when.
8. **The IRB decision list gains two values:** reviewed by another institution's IRB under a reliance agreement (with that IRB's name), and submitted and pending. Pending blocks promotion.
9. **The protocol or determination number is required** with any recorded IRB decision. The separate advisory check is gone.
10. **Answering yes with a recorded decision of "not human subjects research" is a contradiction** and is reported as one.
11. **Education records:** "unsure" blocks promotion whatever the columns are called. "Yes" needs the basis for use and who confirmed it. "No" with column names that look like student records is advisory.
12. **A claimed de-identification level needs a name.** Recording data as de-identified or as a limited data set blocks promotion until someone is named as having confirmed it.
13. **A health source question is added.** It is advisory, and its guidance separates HIPAA from student health records held under FERPA.
14. **Gaps are grouped.** Each check belongs to `ethics_and_privacy` or `data_design`, so an IRB gap is not shown as one of several equal engineering items.
15. **Wording.** The responsible person is not called the owner of the source data. A lapsed IRB approval says work on identifiable data has to stop. Guidance says the platform grants and removes no access. `ready_for_promotion` is shown as "No blocking gaps recorded", with a line that it is not a clearance to share. "Marked shareable" is removed from the operating model.

Eight checks now block promotion: a named responsible person, the human subjects answer, the IRB decision, the IRB expiration date, data use agreements, the education records answer, restricted column decisions, and a confirmed de-identification level.

### The wizard

16. **Screens call services.** `delivery/services/intake.py`, `reference.py` and `runs.py` hold everything the screens do. `docker/app/streamlit_app.py` has no SQL, no storage code and no pipeline logic, and a test fails if that changes.
17. **The draft is the intake.** The wizard edits one dictionary in the shape of the intake contract. A draft and a submitted use case are the same stored document. A draft has no submission date.
18. **Submit saves through the port** and writes no file. Without a database it says so and saves nothing. A gap never stops a submission. Only a draft the contract rejects does.
19. **Submitting again keeps the first submission date,** so editing a project does not extend its Sandbox period.
20. **The wizard collects source tables and columns.** Without them the pipeline had nothing to design from. Columns are typed one per line. File upload and profiling come in U14.
21. **Seven steps, three of them optional.** Project, People, Data sources, Sensitivity and ethics, Requirements and quality, Model and refresh, Review and submit. The approver checkbox, the business domain and the go-live date are gone.
22. **The viewer runs only a stored project.** It used to run on an empty made-up intake when the project was not found. It now reports that the project was not found.
23. **Buttons act through `on_click` callbacks and nothing calls `st.rerun`.** See the consequences below.

## Contract and schema changes

| Item | Version | Change |
|---|---|---|
| `use_case_intake` | 2.1.0 | New governance fields for decisions 7 to 13. Column rows may carry `decision_by` and `decision_reason`. |
| `governance_gap_report` | 2.0.0 | Each gap carries `group`. |
| `agent_senior_data_engineering`, `agent_quality_engineering` | 3.0.0 | Sensitive columns carry `decided`, `decided_by` and `reason`. `strategy` may be `REMOVE` or `KEEP` and is never `NONE`. |
| Platform schema manifest | 2 | `sensitive_column` stores `decided`, `decided_by` and `reason`. |
| Policy | 2 | As above. |

A database set up at manifest version 1 needs `schema_setup.py --recreate`. No database with real data exists yet.

## Alternatives considered

- **Stop the run on an undecided restricted column.** Rejected for the reasons under decision 1. Both personas said to switch to a real stop for owner-confirmed restricted columns once the platform touches real data. U14 starts to, so this is revisited there.
- **Mask every undecided column, including government identifiers.** Rejected: no safe default masking exists for a Social Security number without a managed key, so the safe default is absence.
- **Keep `st.rerun()` and add an extra run in each test.** Rejected: the tests would have passed while hiding that a screen can be drawn incomplete.
- **Save an invalid draft.** Rejected: the store holds validated intakes only. Saving a draft that fails the contract reports the problem and saves nothing.

## Consequences and known limits

- The wizard has still not been clicked through in a browser. Its tests drive the real script with Streamlit's `AppTest`, in memory and against PostgreSQL in CI. That covers logic and wiring, and it does not cover layout, styling or anything a person would notice by looking.
- Three limits of `AppTest` in Streamlit 1.30 shaped the code. After a `st.rerun()` in the middle of a script, `AppTest` returns an incomplete screen. A pick list with `format_func` cannot be read back once it holds a value. Expanders are not exposed. So buttons use callbacks, pick lists hold the label they show, and gaps are listed inline.
- The dark mode toggle was removed. It set a theme attribute from a script tag, and Streamlit does not run script tags placed with `st.markdown`, so it never worked.
- The persona review is not a review by an IRB or a privacy office. Open points it raised and this slice did not act on: whether a student identifier should be restricted, whether citizenship and visa status should be, column-name tokens that will give false positives (`tin`, `sat`, `cell`), whether the classification level should block promotion, a check that an IRB protocol covers the data and the people named, small-group suppression for aggregates, and a retention date check.
- With no authentication, every name recorded with a decision is typed text.
- `docs/user-guides/` still describes the old nine-step wizard. U8 rewrites those guides.
