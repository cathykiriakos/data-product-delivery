"""The intake wizard, driven without a browser.

These tests need Streamlit, which the Docker image has and the plain test
environment does not. CI runs them in the ``app`` job.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
APP_FILE = REPO_ROOT / "docker" / "app" / "streamlit_app.py"
TODAY = date(2026, 12, 14)


def _app():
    from datetime import date

    import streamlit as st
    import streamlit_app

    from delivery.persistence import InMemoryRepository

    repository = st.session_state.setdefault("repository", InMemoryRepository())
    streamlit_app.main(repository=repository, today=date(2026, 12, 14))


def _start() -> AppTest:
    at = AppTest.from_function(_app, default_timeout=30)
    at.run()
    assert not at.exception, at.exception
    return at


def _click(at: AppTest, label: str) -> AppTest:
    button = next(b for b in at.button if b.label == label)
    button.click()
    at.run()
    assert not at.exception, at.exception
    return at


def _key(at: AppTest, key: str) -> AppTest:
    at.button(key=f"w_{key}").click()
    at.run()
    assert not at.exception, at.exception
    return at


def _fill(at: AppTest, **values: str) -> None:
    """Set widgets by key. A pick list or a radio takes the label the screen shows."""
    for key, value in values.items():
        widget_key = f"w_{key}"
        for kind in (at.text_input, at.text_area, at.selectbox, at.radio):
            matches = [w for w in kind if w.key == widget_key]
            if matches:
                matches[0].set_value(value)
                break
        else:
            raise AssertionError(f"no widget with key {widget_key}")


def _project(at: AppTest, name: str = "Student retention study") -> AppTest:
    _fill(at, project_name=name, project_question="Which first-year students return?")
    return _click(at, "Save and continue")


def _people(at: AppTest, **values: str) -> AppTest:
    _fill(
        at,
        **{
            "requestor_name": "Dana Reyes",
            "fact_requestor_role": "Faculty PI",
            "owner_name": "Dana Reyes",
            "owner_email": "dreyes@example.edu",
            **values,
        },
    )
    return _click(at, "Save and continue")


def _table(at: AppTest) -> AppTest:
    _fill(
        at,
        table_system="registrar",
        table_name="students",
        table_columns="student_id, varchar, key\nssn\ncumulative_gpa, decimal(3,2)\nentry_term",
    )
    return _click(at, "Add table")


def _to_review(at: AppTest) -> AppTest:
    return _key(at, f"step_{6}")


def _text_of(at: AppTest) -> str:
    parts = [*at.markdown, *at.error, *at.success, *at.info, *at.warning, *at.caption]
    return "\n".join(str(element.value) for element in parts)


def _set(at: AppTest, **values: str) -> AppTest:
    """Set widgets outside a form and rerun, so their callbacks run."""
    _fill(at, **values)
    at.run()
    assert not at.exception, at.exception
    return at


def _repository(at: AppTest):
    return at.session_state["repository"]


def _complete(at: AppTest) -> AppTest:
    _project(at)
    _people(at)
    _table(at)
    _key(at, "data_continue")
    return at


# --- submit -------------------------------------------------------------------------------


def test_complete_intake_is_stored_as_a_sandbox_use_case_expiring_in_ninety_days():
    at = _complete(_start())
    _fill(at, fact_human_subjects="No", fact_contains_education_records="Yes")
    _click(at, "Save and continue")
    _to_review(at)
    _key(at, "submit")

    [summary] = _repository(at).list_use_cases()
    stored = _repository(at).load_use_case(summary.use_case_id)
    assert stored.use_case_name == "Student retention study"
    assert stored.governance.tier == "sandbox"
    assert stored.governance.submitted_on == TODAY
    assert stored.governance.owner.name == "Dana Reyes"
    assert [c["column_name"] for c in stored.source_columns] == [
        "student_id",
        "ssn",
        "cumulative_gpa",
        "entry_term",
    ]
    assert at.session_state["submission"]["expires_on"] == "2027-03-14"
    assert "Saved as a Sandbox project" in _text_of(at)


def test_submitting_writes_no_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DELIVERY_CONFIG", str(REPO_ROOT / "docker" / "config" / "config.yaml"))
    at = _complete(_start())
    _to_review(at)
    _key(at, "submit")

    assert len(_repository(at).list_use_cases()) == 1
    assert list(tmp_path.iterdir()) == []


def test_unsure_about_human_subjects_still_submits_and_points_to_the_irb_office():
    at = _complete(_start())
    _to_review(at)

    assert "Say whether this work is human subjects research" in _text_of(at)
    assert "Nothing below stops you from submitting" in _text_of(at)

    _key(at, "submit")
    assert len(_repository(at).list_use_cases()) == 1
    assert "IRB office" in _text_of(at)


def test_fellow_without_a_sponsor_can_submit_and_sees_the_blocking_gap():
    """Nothing blocks a prototype: the missing sponsor is a gap, not a refusal (ADR 0018)."""
    at = _start()
    _project(at)
    _people(at, fact_requestor_role="Student fellow")
    _to_review(at)

    text = _text_of(at)
    assert "Fix these before you submit" not in text
    assert "student fellow and no sponsoring faculty member is recorded" in text
    assert [b for b in at.button if b.key == "w_submit"]


def test_review_separates_ethics_and_privacy_from_data_design():
    at = _complete(_start())
    _to_review(at)

    headings = [h.value for h in at.subheader]
    assert headings == ["Ethics and privacy", "Data design"]
    assert "Needed before this project can move from Sandbox to Managed" in _text_of(at)
    assert "Worth doing" in _text_of(at)


# --- the pack's questions and the project tree (D5) -----------------------------------------------


def _radio_keys(at: AppTest) -> set[str]:
    return {str(r.key) for r in at.radio}


def test_the_domain_step_names_the_pack_and_the_appetite_and_asks_its_questions():
    at = _complete(_start())

    text = _text_of(at)
    assert "Domain pack: Education, version 3. Organization risk appetite: balanced." in text
    assert "makes no determination under FERPA, HIPAA or the Common Rule" in text
    assert [h.value for h in at.subheader][:3] == [
        "How this project handles student data",
        "About the data",
        "Student records and health sources",
    ]
    assert "w_fact_identifiable" in _radio_keys(at)
    assert "w_fact_leaves_university" not in _radio_keys(at)  # asked once the first is answered
    labels = {str(w.label) for w in [*at.text_input, *at.selectbox, *at.radio]}
    assert "Is this work human subjects research?" in labels
    assert "The IRB's decision, as written in its letter" in labels
    assert "IRB expiration date" in labels


def test_answering_the_tree_changes_the_profile_on_the_review_page():
    at = _complete(_start())
    _to_review(at)
    text = _text_of(at)
    assert "Risk profile: balanced." in text
    assert "project questions on the Sensitivity and risk step are not answered" in text

    _key(at, "step_3")
    _set(at, fact_identifiable="Yes")
    assert "w_fact_leaves_university" in _radio_keys(at)
    assert at.session_state["draft"]["governance"]["domain_facts"]["identifiable"] == "Yes"
    _to_review(at)
    text = _text_of(at)
    assert "not all answered, so no project outcome applies yet" in text
    assert "The next one is: Will the data, or results that could identify a person" in text

    _key(at, "step_3")
    _set(at, fact_leaves_university="Not sure yet")
    assert "Outcome: Identifiable data or results leaving the university." in _text_of(at)
    _to_review(at)
    text = _text_of(at)
    assert "Risk profile: balanced, Identifiable data or results leaving the university." in text
    assert "Can a person in this data be identified, directly or by combining columns? **Yes**" in (
        text
    )
    assert "go outside the university? **Not sure yet**" in text  # the label, not "Unsure"
    assert "Days a Sandbox project lives: 60 (the pack default is 90)" in text
    assert "Record the data classification level: needed before promotion" in text
    assert "Changed from the pack defaults:" in text


def test_changing_an_earlier_tree_answer_drops_the_answers_no_longer_on_the_path():
    at = _complete(_start())
    _set(at, fact_identifiable="Yes")
    _set(at, fact_leaves_university="No")
    _set(at, fact_health_adjacent="No")
    assert "Outcome: Identifiable student data, used within the university." in _text_of(at)

    _set(at, fact_identifiable="No")

    facts = at.session_state["draft"]["governance"]["domain_facts"]
    assert facts["identifiable"] == "No"
    assert "leaves_university" not in facts and "health_adjacent" not in facts
    assert "Outcome: Aggregate or de-identified data only." in _text_of(at)
    assert _radio_keys(at) & {"w_fact_leaves_university", "w_fact_health_adjacent"} == set()


def test_the_tree_answers_are_submitted_with_the_intake():
    at = _complete(_start())
    _set(at, fact_identifiable="No")
    _to_review(at)
    _key(at, "submit")

    [summary] = _repository(at).list_use_cases()
    stored = _repository(at).load_use_case(summary.use_case_id)
    assert stored.governance.fact("identifiable") == "No"
    assert "Aggregate or de-identified data only" in _text_of(at)


# --- another pack, no code change -----------------------------------------------------------------

CORE_CHECKS = (
    "owner_named",
    "agreements_current",
    "restricted_columns_decided",
    "deidentification_confirmed",
    "classification_recorded",
    "column_decisions_complete",
    "quality_rule_present",
    "primary_keys_defined",
    "foreign_keys_documented",
    "source_files_documented",
)

TINY_PACK = """\
id: tiny
label: Tiny
version: 1
disclaimer: >-
  Sensitivity flags are suggestions based on column names. They are not a
  determination under any rule, and a column without a flag has not been cleared.
"""

TINY_FACTS = """\
version: 1
intro: The tiny pack asks two questions and has no decision tree.
sections:
  - id: matter
    title: The matter
facts:
  - id: matter_type
    section: matter
    label: What kind of matter is this?
    kind: choice
    options:
      - {value: litigation, label: Litigation}
      - {value: advisory, label: Advisory}
  - id: client_reference
    section: matter
    label: Client reference
    kind: text
"""

TINY_APPETITES = """\
conservative:
  check_severity:
    "*": blocks_promotion
balanced: {}
exploratory:
  sandbox_expiry_days: 180
"""


@pytest.fixture
def tiny_pack(tmp_path, monkeypatch, activate_pack):
    """A pack of two questions, written to a folder and made the active one for the test."""
    import yaml

    from delivery import domains

    folder = tmp_path / "tiny"
    folder.mkdir()
    (folder / "pack.yaml").write_text(TINY_PACK, encoding="utf-8")
    (folder / "facts.yaml").write_text(TINY_FACTS, encoding="utf-8")
    (folder / "appetites.yaml").write_text(TINY_APPETITES, encoding="utf-8")
    (folder / "sensitivity.yaml").write_text(
        domains.read_pack_text("sensitivity.yaml", "education"), encoding="utf-8"
    )
    education = domains.read_pack_yaml("policy.yaml", "education")
    education["checks"] = [r for r in education["checks"] if r["id"] in CORE_CHECKS]
    (folder / "policy.yaml").write_text(yaml.safe_dump(education), encoding="utf-8")

    original = domains._folder
    monkeypatch.setattr(
        domains, "_folder", lambda pack_id: folder if pack_id == "tiny" else original(pack_id)
    )
    activate_pack("tiny")
    return folder


def test_switching_the_pack_changes_the_questions_with_no_code_change(tiny_pack):
    at = _start()
    _project(at)
    _fill(at, requestor_name="Dana Reyes", owner_name="Dana Reyes", owner_email="d@example.edu")
    _click(at, "Save and continue")
    _table(at)
    _key(at, "data_continue")

    text = _text_of(at)
    assert "Domain pack: Tiny, version 1. Organization risk appetite: balanced." in text
    assert "The tiny pack asks two questions and has no decision tree." in text
    labels = {str(w.label) for w in [*at.text_input, *at.selectbox, *at.radio]}
    assert {"What kind of matter is this?", "Client reference"} <= labels
    assert "Is this work human subjects research?" not in labels
    assert at.radio == [] and "The matter" in [h.value for h in at.subheader]

    _fill(at, fact_matter_type="Litigation", fact_client_reference="M-2026-17")
    _click(at, "Save and continue")
    facts = at.session_state["draft"]["governance"]["domain_facts"]
    assert facts == {"matter_type": "litigation", "client_reference": "M-2026-17"}

    _to_review(at)
    text = _text_of(at)
    assert "Risk profile: balanced." in text
    assert "Domain pack Tiny, version 1." in text
    assert "Every setting is the pack default." in text
    assert "project questions" not in text  # no tree, nothing to ask
    _key(at, "submit")
    [summary] = _repository(at).list_use_cases()
    stored = _repository(at).load_use_case(summary.use_case_id)
    assert stored.governance.domain == "tiny"
    assert stored.governance.fact("matter_type") == "litigation"


# --- column decisions ---------------------------------------------------------------------------


def test_undecided_columns_show_the_protection_the_design_applies():
    at = _complete(_start())
    _to_review(at)
    assert "Record a decision for each restricted column" in _text_of(at)
    _key(at, "step_3")

    text = _text_of(at)
    assert "students.ssn" in text
    assert "For now the design applies: Remove it from the design." in text
    assert "students.cumulative_gpa" in text
    assert "Mask: replace with a fixed marker" in text


def test_a_recorded_decision_is_saved_on_the_column_and_clears_the_gap():
    at = _complete(_start())
    # candidates are listed in column order: student_id, ssn, cumulative_gpa
    _fill(
        at,
        decision_1="Mask: replace with a fixed marker",
        decision_2="Keep it in clear (needs a name and a reason)",
    )
    _fill(at, decision_by_2="Registrar, A. Novak", decision_reason_2="The outcome under study")
    _click(at, "Save column decisions")

    columns = {c["column_name"]: c for c in at.session_state["draft"]["source_columns"]}
    assert columns["ssn"]["masking_strategy"] == "REDACT"
    assert columns["cumulative_gpa"]["masking_strategy"] == "KEEP"
    assert columns["cumulative_gpa"]["decision_by"] == "Registrar, A. Novak"

    assert "Column decisions saved." in _text_of(at)
    _to_review(at)
    assert "Record a decision for each restricted column" not in _text_of(at)


# --- drafts -----------------------------------------------------------------------------------


def test_saved_draft_reloads_with_every_step_restored():
    at = _complete(_start())
    _fill(
        at,
        fact_human_subjects="Yes",
        fact_irb_determination="Exempt",
        fact_irb_protocol="IRB26-0042",
    )
    _click(at, "Save and continue")
    saved = dict(at.session_state["draft"])
    _key(at, "save_draft")
    assert "Draft saved." in _text_of(at)

    _key(at, "start_over")
    assert at.session_state["draft"]["use_case_name"] == ""
    _key(at, "open_saved")

    draft = at.session_state["draft"]
    assert draft["use_case_name"] == saved["use_case_name"]
    assert draft["description"] == saved["description"]
    assert draft["source_tables"] == saved["source_tables"]
    assert draft["source_columns"] == saved["source_columns"]
    assert draft["governance"]["owner"]["email"] == "dreyes@example.edu"
    assert draft["governance"]["domain_facts"]["irb_protocol"] == "IRB26-0042"
    assert draft["governance"]["submitted_on"] is None  # still a draft
    assert at.text_input(key="w_project_name").value == "Student retention study"


def test_a_draft_the_contract_rejects_is_not_saved_and_says_why():
    at = _start()
    _key(at, "save_draft")

    assert "The draft was not saved." in _text_of(at)
    assert _repository(at).list_use_cases() == []


# --- units ------------------------------------------------------------------------------------


def test_unit_list_is_edited_through_the_repository():
    at = _start()
    _key(at, "view_admin")
    _fill(at, unit_label="Center for Applied AI")
    _click(at, "Add unit")

    labels = [value.label for value in _repository(at).list_reference("units")]
    assert labels[-1] == "Center for Applied AI"
    assert "Lab" in labels  # the configured list was kept, not replaced

    _key(at, "remove_unit_CENTER_FOR_APPLIED_AI")
    assert "Center for Applied AI" not in [
        value.label for value in _repository(at).list_reference("units")
    ]


# --- uploaded files ---------------------------------------------------------------------------


def _upload_app():
    from datetime import date
    from pathlib import Path

    import streamlit as st
    import streamlit_app

    from delivery.persistence import InMemoryRepository

    # AppTest cannot put a file in an upload box, so the box is read through this.
    folder = Path(st.session_state["fixture_dir"])
    streamlit_app._uploaded = lambda: [
        (name, (folder / name).read_bytes()) for name in st.session_state["fake_uploads"]
    ]
    repository = st.session_state.setdefault("repository", InMemoryRepository())
    streamlit_app.main(repository=repository, today=date(2026, 12, 14))


def _start_with_files(*names: str) -> AppTest:
    at = AppTest.from_function(_upload_app, default_timeout=30)
    at.session_state["fixture_dir"] = str(REPO_ROOT / "tests" / "fixtures" / "messy")
    at.session_state["fake_uploads"] = list(names)
    at.run()
    assert not at.exception, at.exception
    return at


def test_uploaded_files_fill_in_the_tables_and_show_what_was_repaired_and_a_join_hint():
    at = _start_with_files(
        "registrar_students.csv", "retention_survey.csv", "Advising Contacts.csv"
    )
    _project(at)
    _people(at)
    _fill(at, file_supplier="Office of the Registrar", file_received="2026-12-01")
    _click(at, "Read files")

    draft = at.session_state["draft"]
    assert [t["table_name"] for t in draft["source_tables"]] == [
        "registrar_students",
        "retention_survey",
        "advising_contacts",
    ]
    assert len(draft["source_columns"]) == 22
    assert {f["supplier"] for f in draft["source_files"]} == {"Office of the Registrar"}
    text = _text_of(at)
    assert "Read 3 table(s) from 3 file(s)" in text
    assert "registrar_students.csv: 40 rows, from Office of the Registrar" in text
    assert "registrar_students and retention_survey both have a column named student_id" in text
    warnings = [str(w.value) for w in at.warning]
    assert "Advising Contacts.csv, advising_contacts: Column 3 has no header." in warnings[0]


def test_a_prefilled_column_can_be_edited_on_the_sources_step():
    at = _start_with_files("retention_survey.csv")
    _project(at)
    _people(at)
    _click(at, "Read files")

    area = next(a for a in at.text_area if a.key == "w_columns_retention_survey")
    assert area.value.splitlines()[0] == "response_id, INT, key"
    area.set_value(area.value.replace("response_id, INT, key", "response_id, BIGINT, key"))
    _key(at, "save_columns_retention_survey")

    columns = at.session_state["draft"]["source_columns"]
    assert columns[0]["data_type"] == "BIGINT" and columns[0]["distinct_count"] == 30


def test_a_file_that_cannot_be_read_and_a_bad_date_are_reported_and_change_nothing():
    at = _start_with_files("retention_survey.csv")
    _project(at)
    _people(at)
    _fill(at, file_received="12/1/2026")
    _click(at, "Read files")
    assert "Write the date received as YYYY-MM-DD." in _text_of(at)

    at.session_state["fake_uploads"] = []
    _click(at, "Read files")

    assert "Choose at least one file." in _text_of(at)
    assert at.session_state["draft"]["source_tables"] == []


# --- quarantine --------------------------------------------------------------------------------


def _submitted_with_a_government_identifier() -> AppTest:
    at = _complete(_start())  # the students table has an ssn column
    _to_review(at)
    return _key(at, "submit")


def test_submitting_with_a_restricted_column_goes_through_and_says_it_is_quarantined():
    at = _submitted_with_a_government_identifier()

    assert "Saved as a Sandbox project" in _text_of(at)
    (warning,) = [str(w.value) for w in at.warning]
    assert warning.startswith("students.ssn is restricted and has no recorded decision")
    assert "Acknowledge it by 2026-12-17 and record a decision by 2026-12-28" in warning


def test_the_quarantine_page_takes_an_acknowledgement_and_then_a_decision():
    at = _submitted_with_a_government_identifier()
    (item,) = _repository(at).list_quarantine()
    _key(at, "view_quarantine")
    assert "**students.ssn** in " in _text_of(at) and "(open)" in _text_of(at)
    notice = "Notice 2026-12-14 to Dana Reyes <dreyes@example.edu>, Data engineering team"
    assert notice in _text_of(at)

    _fill(at, **{f"q_ack_by_{item.item_id}": "Dana Reyes"})
    _key(at, f"q_ack_{item.item_id}")
    assert "Acknowledged by Dana Reyes on 2026-12-14." in _text_of(at)

    _fill(
        at,
        **{
            f"q_decision_{item.item_id}": "Mask: replace with a fixed marker",
            f"q_by_{item.item_id}": "Registrar, A. Novak",
            f"q_reason_{item.item_id}": "Not needed for the study",
        },
    )
    _key(at, f"q_resolve_{item.item_id}")

    text = _text_of(at)
    assert "students.ssn is out of quarantine: decision recorded: REDACT." in text
    assert "No column is waiting for a decision." in text
    assert "Resolved 2026-12-14 by Registrar, A. Novak" in text
    (stored,) = _repository(at).list_quarantine()
    assert stored.status.value == "RESOLVED"
    intake = _repository(at).load_use_case(stored.use_case_id)
    ssn = next(c for c in intake.source_columns if c["column_name"] == "ssn")
    assert ssn["masking_strategy"] == "REDACT"


def test_a_decision_with_no_name_is_refused_on_the_quarantine_page():
    at = _submitted_with_a_government_identifier()
    (item,) = _repository(at).list_quarantine()
    _key(at, "view_quarantine")

    _fill(at, **{f"q_decision_{item.item_id}": "Remove it from the design"})
    _key(at, f"q_resolve_{item.item_id}")

    assert "A decision on a quarantined column needs a name and a reason." in _text_of(at)
    assert _repository(at).list_quarantine() == [item]


def test_the_quarantine_page_shows_the_aging_table_and_records_a_nudge():
    at = _submitted_with_a_government_identifier()
    (item,) = _repository(at).list_quarantine()
    _key(at, "view_quarantine")

    assert [(m.label, m.value) for m in at.metric] == [
        ("Waiting for a decision", "1"),
        ("Overdue", "0"),
        ("Oldest, in days", "0"),
    ]
    (table,) = at.dataframe
    (row,) = table.value.to_dict("records")
    assert (row["Column"], row["Waiting for"], row["Waiting on"]) == (
        "students.ssn",
        "Acknowledgement",
        "Dana Reyes",
    )
    assert row["Escalated to"] == "Dana Reyes <dreyes@example.edu>, Data engineering team"

    _fill(at, **{f"q_nudge_by_{item.item_id}": "Sam Rivera"})
    _key(at, f"q_nudge_{item.item_id}")

    assert "Nudge recorded for students.ssn, addressed to Dana Reyes," in _text_of(at)
    assert at.dataframe[0].value.to_dict("records")[0]["Nudges"] == 1
    _fill(at, **{f"q_nudge_by_{item.item_id}": "Sam Rivera"})
    _key(at, f"q_nudge_{item.item_id}")
    assert "The next nudge can go on 2026-12-15." in _text_of(at)


# --- what the screens may not contain -------------------------------------------------------------


def test_app_module_has_no_storage_code():
    source = APP_FILE.read_text(encoding="utf-8")

    assert "psycopg2" not in source
    assert "pyspark" not in source and "spark.sql" not in source
    assert not re.search(r"\b(SELECT|INSERT INTO|UPDATE|DELETE FROM|CREATE TABLE)\b", source)
    assert "json.dump" not in source and "open(" not in source


def test_the_shipped_legal_pack_asks_its_own_questions_and_tree(activate_pack):
    activate_pack("legal")
    at = _start()
    labels = {str(w.label) for w in [*at.text_input, *at.selectbox]}
    assert "Internal reference for this work" in labels  # a legal fact on the project step
    _project(at)
    _fill(at, requestor_name="Priya Natarajan", owner_name="Jordan Avery", owner_email="j@x.com")
    _fill(at, fact_requestor_role="Legal operations", fact_supervising_attorney="Jordan Avery")
    _click(at, "Save and continue")
    _fill(
        at,
        table_system="matters",
        table_name="matters",
        table_columns="matter_id, varchar, key\nclient_id\nwork_product_notes\nopened_on",
    )
    _click(at, "Add table")
    _key(at, "data_continue")

    text = _text_of(at)
    assert "Domain pack: Legal, version 1." in text
    assert "makes no determination of privilege or confidentiality" in text
    assert "How this project handles matter data" in [h.value for h in at.subheader]
    assert "w_fact_identifiable" in _radio_keys(at)
    labels = {str(w.label) for w in [*at.text_input, *at.selectbox, *at.radio]}
    assert "Does this data include privileged communications or attorney work product?" in labels
    assert "Is this work human subjects research?" not in labels
    assert "matters.work_product_notes" in text  # flagged by the legal pack's types
    assert "For now the design applies: Remove it from the design." in text

    _set(at, fact_identifiable="Yes")
    _set(at, fact_leaves_firm="No")
    _set(at, fact_privileged_or_sealed="Not sure yet")
    assert "Outcome: Data from a privileged or sealed source." in _text_of(at)
    _to_review(at)
    text = _text_of(at)
    assert "Risk profile: balanced, Data from a privileged or sealed source." in text
    assert "Domain pack Legal, version 1." in text
    assert "Days to decide on a quarantined column: 7 (the pack default is 14)" in text
    _key(at, "submit")
    [summary] = _repository(at).list_use_cases()
    stored = _repository(at).load_use_case(summary.use_case_id)
    assert stored.governance.domain == "legal"
    assert stored.governance.fact("privileged_or_sealed") == "Unsure"


def test_the_shipped_finance_pack_asks_its_own_questions_and_tree(activate_pack):
    activate_pack("finance")
    at = _start()
    labels = {str(w.label) for w in [*at.text_input, *at.selectbox]}
    assert "Whose data is in scope" in labels  # a finance fact on the project step
    _project(at)
    _fill(at, requestor_name="Priya Natarajan", owner_name="Jordan Avery", owner_email="j@x.com")
    _fill(at, fact_requestor_role="Business or finance analyst", fact_business_sponsor="J. Avery")
    _click(at, "Save and continue")
    _fill(
        at,
        table_system="core",
        table_name="accounts",
        table_columns="account_id, varchar, key\ncustomer_id\ncard_number\nopened_on",
    )
    _click(at, "Add table")
    _key(at, "data_continue")

    text = _text_of(at)
    assert "Domain pack: Finance, version 1." in text
    assert "gives no compliance opinion" in text
    assert "How this project handles customer data" in [h.value for h in at.subheader]
    assert "w_fact_market_sensitive" in _radio_keys(at)
    labels = {str(w.label) for w in [*at.text_input, *at.selectbox, *at.radio]}
    assert "What the data is used for in this project" in labels
    assert "Is this work human subjects research?" not in labels
    assert "accounts.card_number" in text  # flagged by the finance pack's types
    assert "For now the design applies: Remove it from the design." in text

    _set(at, fact_market_sensitive="No")
    _set(at, fact_feeds_statements="No")
    _set(at, fact_customer_identifiable="Yes")
    _set(at, fact_beyond_servicing="Not sure yet")
    assert "Outcome: Customer data used beyond servicing." in _text_of(at)
    _to_review(at)
    text = _text_of(at)
    assert "Risk profile: balanced, Customer data used beyond servicing." in text
    assert "Domain pack Finance, version 1." in text
    assert "Days a Sandbox project lives: 60 (the pack default is 90)" in text
    _key(at, "submit")
    [summary] = _repository(at).list_use_cases()
    stored = _repository(at).load_use_case(summary.use_case_id)
    assert stored.governance.domain == "finance"
    assert stored.governance.fact("beyond_servicing") == "Unsure"
