# ADR 0019: The wizard renders the pack

Date: 2026-12-31
Status: Accepted

## Context

After D4 (ADR 0018) every domain question was a fact of the active pack and every tree question was a fact with the node's id, but the wizard still wrote the education copy by hand: the labels, the help text, the section headings and the order were Python in `docker/app/streamlit_app.py`, and the three tree questions were not asked at all. A second pack would have shipped its `facts.yaml` and found that the screens still asked about student records and the IRB. The plan of 2026-12-30 (D5) asks for one step that renders the pack's facts and tree, and a review page that shows the profile, the path of answers and what changed from the pack defaults.

## Decision

1. **`facts.yaml` says how its facts are asked.** The file gains `intro`, shown at the top of the domain step, and `sections`: each with an id, an optional title and intro, and a `placement` of `project`, `people` or `domain`. Each fact names its section. The wizard renders the sections of a placement in the order declared, on the step the placement names. The project and people steps keep their core fields and add the pack's sections after them; the domain step is the pack's own.
2. **A fact with no section is a tree question.** The wizard walks the pack's tree outside the form, asking one question at a time from the tree's own wording, and saves each answer to the draft as it is given. Changing an earlier answer drops the answers no longer on the path. The outcome's label is shown as soon as the walk reaches one. `validate_pack_profiles` refuses a pack with a fact that no section asks and no tree asks, or a tree question that also sits in a section, so a fact nobody could answer fails at load.
3. **A fact's kind decides its widget.** A choice with a default is a row of radio buttons with the default selected, the way a yes, no or not sure question reads. A choice without a default is a pick list that starts at "Not recorded". A date is a text box that expects YYYY-MM-DD, and text is a text box. Every widget key is `w_fact_<id>`, so a test can set any fact of any pack by its id.
4. **The review page explains the profile.** `explain_profile(profile)` in `delivery/governance/profile.py` returns the pack's label and version, the appetite, the outcome, the path of answers in the words the person saw, the next unanswered question when the walk is incomplete, and every setting that differs from the pack defaults (the policy file under the balanced appetite), each named the way the screen names it with the default beside it. The wizard renders that above the gap report. The domain step names the pack and the appetite at its top.
5. **Core copy is domain-neutral.** The requester's end date reads "Date your access to this data should end", and the classification help names the organization's policy. The education wording lives in the education pack's `facts.yaml` and `trees/project_risk.yaml`.

## Consequences

- Switching `DELIVERY_DOMAIN_PACK` changes every domain question, heading, intro and tree on the wizard with no code change. A test writes a two-question pack to a folder, makes it active, drives the wizard through intake, review and submit, and reads the stored facts.
- Streamlit's `AppTest` runs widget callbacks on the next run, so the tree questions use `on_change` and the tests set an answer and rerun before looking for the next question.
- The wizard imports `delivery.domains` and `delivery.governance.tree` for rendering only. The draft is still saved through `delivery.services`, and the test that forbids storage code in the screens still passes.
- Every pack-reading cache (`active_pack`, `load_facts`, `load_policy`, `shipped_checks`, `shipped_profile`, `_pack_validated`, the quarantine policy) is keyed by nothing or by the pack id, so a process serves one pack. The pack-swap test clears them all, and a deployment that changes packs restarts.
- Facts are still asked all at once within a section. A fact that applies only when another has a given answer ("If no: who told you so") is shown with that wording rather than hidden. A `shown_when` condition is the natural next step if a pack needs it.
- The `required_facts` overlay setting is listed among the changes when an appetite sets it, but no check enforces it yet (ADR 0018).
