"""The Data Product Delivery intake wizard.

Screens only. Every action is a call into ``delivery.services``: this file holds
no SQL, no storage code and no pipeline logic. The draft being edited is the
intake as a dictionary in ``st.session_state.draft``, in the shape of the
intake contract, so saving and reloading it restores every step.

Every button acts through an ``on_click`` callback, which Streamlit runs before
it redraws the page. A callback reads the widgets by key, changes the draft or
the view, and returns. Nothing here calls ``st.rerun``.

    streamlit run streamlit_app.py
"""

from __future__ import annotations

import os
from datetime import date, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

import _bootstrap  # noqa: F401  (makes delivery importable from a checkout)
import streamlit as st
import yaml
from streamlit_artifact_viewer import render_artifact_viewer
from utils.error_manager import get_error_manager

from delivery.contracts import OutstandingIssue, QuarantineItem
from delivery.contracts.governance import (
    Classification,
    DeidentificationLevel,
    Gap,
    GapReport,
    Group,
)
from delivery.contracts.risk_profile import RiskProfile
from delivery.domains import active_pack
from delivery.domains.facts import Fact, Placement, Section, load_facts
from delivery.governance import NOT_SENSITIVE, MaskStrategy, disclaimer
from delivery.governance.profile import configured_appetite, explain_profile
from delivery.governance.quarantine import overdue
from delivery.governance.tree import Tree, load_tree, walk
from delivery.persistence import Repository, UseCaseNotFound, open_repository
from delivery.profiling import ProfileError, join_hints
from delivery.services import intake as intake_service
from delivery.services import quarantine as quarantine_service
from delivery.services import reference as reference_service

APP_DIR = Path(__file__).resolve().parent
WIDGET = "w_"  # every wizard widget key starts with this, so a loaded draft can reset them

STEPS = (
    "Project",
    "People",
    "Data sources",
    "Sensitivity and risk",
    "Requirements and quality (optional)",
    "Model and refresh (optional)",
    "Review and submit",
)
VIEWS = {
    "wizard": "Project intake",
    "artifacts": "Designs",
    "quarantine": "Quarantine",
    "admin": "Units",
}

NOT_RECORDED = "Not recorded"

# The domain's own questions are not written here. The active pack declares them
# in its facts.yaml, with the sections they are asked in and the step each section
# sits on, and its decision tree under trees/. The screens render both.
LEVELS = {level: level.value.title() for level in Classification}
DEIDENTIFICATION = {
    item: item.value.replace("_", " ").capitalize() for item in DeidentificationLevel
}
DECISIONS = {
    "": "No decision yet",
    MaskStrategy.REMOVE.value: "Remove it from the design",
    MaskStrategy.REDACT.value: "Mask: replace with a fixed marker",
    MaskStrategy.HASH.value: "Mask: one-way hash, still joinable",
    MaskStrategy.YEAR_ONLY.value: "Mask: keep only the year of a date",
    MaskStrategy.LAST4.value: "Mask: keep only the last four characters",
    MaskStrategy.KEEP.value: "Keep it in clear (needs a name and a reason)",
    NOT_SENSITIVE: "Not sensitive (a restricted type needs a name and a reason)",
}
GROUPS = {Group.ETHICS_AND_PRIVACY: "Ethics and privacy", Group.DATA_DESIGN: "Data design"}
RULE_TYPES = ("NOT_NULL", "UNIQUE", "RANGE_CHECK", "OTHER")
SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW")
REFRESH = ("On demand", "Each term", "Monthly", "Weekly", "Daily")

st.set_page_config(page_title="Data Product Delivery - Intake", page_icon="🎯", layout="wide")


# --- setup -------------------------------------------------------------------------------


def load_config() -> dict[str, Any]:
    """The base configuration file, or an empty configuration when there is none."""
    candidates = (
        os.environ.get("DELIVERY_CONFIG", ""),
        "config/config.yaml",
        "/app/config/config.yaml",
        str(APP_DIR.parent / "config" / "config.yaml"),
    )
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return yaml.safe_load(Path(candidate).read_text(encoding="utf-8")) or {}
    get_error_manager().add_error(error_code="CONFIG_FILE_MISSING")
    return {}


def connect(config: dict[str, Any]) -> Repository | None:
    """The repository for this deployment, or None when there is no database."""
    try:
        return open_repository(config, os.environ)
    except Exception as error:  # a driver or connection problem is shown, not raised
        get_error_manager().add_error(error_code="DB_CONNECTION_FAILED", details=str(error))
        return None


class App:
    """What the screens and their callbacks need: configuration, storage and the date."""

    def __init__(
        self, config: dict[str, Any], repository: Repository | None, today: date | None = None
    ):
        self.config = config
        self.repository = repository
        self._today = today

    @property
    def today(self) -> date:
        return self._today or date.today()

    @property
    def appetite(self) -> str:
        """The organization's risk appetite, from the environment or the config."""
        return configured_appetite(self.config)

    def pick_list(self, list_name: str) -> list[Any]:
        return reference_service.pick_list(self.repository, self.config, list_name)


# --- state -------------------------------------------------------------------------------


def start_draft(draft: dict[str, Any]) -> None:
    """Make ``draft`` the one being edited, from the first step."""
    for key in [key for key in st.session_state if str(key).startswith(WIDGET)]:
        del st.session_state[key]
    st.session_state.draft = draft
    st.session_state.step = 0
    st.session_state.view = "wizard"
    st.session_state.pop("submission", None)
    # Profiles of files read in this session. They are kept for join hints and never saved.
    st.session_state.profiles = {}
    st.session_state.upload_notes = []


def _draft() -> dict[str, Any]:
    return st.session_state.draft


def _governance() -> dict[str, Any]:
    return _draft().setdefault("governance", {})


def _section(name: str) -> dict[str, Any]:
    """A nested block of the governance facts, created empty if missing."""
    block = _governance().get(name)
    if not isinstance(block, dict):
        block = _governance()[name] = {}
    return block


def _facts() -> dict[str, Any]:
    """The domain facts of the draft: the pack's questions, by fact id."""
    return _section("domain_facts")


def _value(key: str) -> Any:
    """What a widget holds, by its short key. Text comes back stripped."""
    value = st.session_state.get(WIDGET + key, "")
    return value.strip() if isinstance(value, str) else value


def _picked(key: str, labels: dict[Any, str]) -> str:
    """The stored value behind the label a pick list or a radio holds, or empty."""
    shown = _value(key)
    for item, label in labels.items():
        if label == shown:
            return str(item.value if isinstance(item, StrEnum) else item)
    return ""


def _flash(kind: str, text: str) -> None:
    st.session_state.flash = (kind, text)


def _advance() -> None:
    st.session_state.step = min(st.session_state.step + 1, len(STEPS) - 1)


def _go_to_step(position: int) -> None:
    st.session_state.step = position


def _show(view: str) -> None:
    st.session_state.view = view


def _new_project() -> None:
    start_draft(intake_service.new_draft(datetime.now()))


# --- widgets -------------------------------------------------------------------------------


def _text(label: str, key: str, value: Any, **options: Any) -> None:
    st.text_input(label, value=str(value or ""), key=WIDGET + key, **options)


def _date(label: str, key: str, value: Any, help: str | None = None) -> None:
    _text(label, key, value, placeholder="YYYY-MM-DD", help=help)


def _stored(item: Any) -> str:
    return str(item.value if isinstance(item, StrEnum) else item)


def _choice(label: str, key: str, labels: dict[Any, str], value: Any, **options: Any) -> None:
    """A pick from an optional list. The widget holds the label it shows.

    ``_picked`` turns the label back into the stored value. Holding the label,
    and not the value behind it, keeps the widget readable by Streamlit's
    ``AppTest``.
    """
    current = next((text for item, text in labels.items() if _stored(item) == value), None)
    shown = [NOT_RECORDED, *labels.values()]
    st.selectbox(
        label,
        options=shown,
        index=shown.index(current) if current else 0,
        key=WIDGET + key,
        **options,
    )


def _remove_row(rows: list[Any], position: int) -> None:
    rows.pop(position)


def _removable(name: str, rows: list[dict[str, Any]], label_of: Any) -> None:
    """List rows of the draft, each with a remove button."""
    for position, row in enumerate(rows):
        left, right = st.columns([6, 1])
        left.write(label_of(row))
        right.button(
            "Remove",
            key=f"{WIDGET}remove_{name}_{position}",
            on_click=_remove_row,
            args=(rows, position),
        )


# --- the pack's questions ---------------------------------------------------------------------


def _pack_facts():
    """The facts of the active pack, read when a screen draws, so a pack change needs no code."""
    return load_facts()


def _project_tree() -> Tree | None:
    pack = active_pack()
    return load_tree(pack.project_tree) if pack.project_tree else None


def _fact_key(fact_id: str) -> str:
    return f"fact_{fact_id}"


def _labels(fact: Fact) -> dict[str, str]:
    return {option.value: option.label for option in fact.options}


def _fact_widget(fact: Fact, value: Any) -> None:
    """One question of the pack, drawn for its kind. The widget holds what the screen shows.

    A choice with a default is a row of radio buttons with the default selected,
    the way a yes, no or not-sure question reads. A choice without one is a pick
    list that starts at "Not recorded".
    """
    key, help_text = _fact_key(fact.id), fact.help or None
    if fact.kind == "choice" and fact.default is not None:
        labels = _labels(fact)
        current = value if value in labels else fact.default
        st.radio(
            fact.label,
            options=list(labels.values()),
            index=list(labels).index(current),
            horizontal=True,
            key=WIDGET + key,
            help=help_text,
        )
    elif fact.kind == "choice":
        _choice(fact.label, key, _labels(fact), value, help=help_text)
    elif fact.kind == "date":
        _date(fact.label, key, value, help=help_text)
    else:
        _text(fact.label, key, value, help=help_text)


def _fact_answer(fact: Fact) -> str:
    """What the person entered for a fact, as the value the intake stores."""
    if fact.kind == "choice":
        return _picked(_fact_key(fact.id), _labels(fact))
    return _value(_fact_key(fact.id))


def section_questions(section: Section) -> None:
    """One section of the pack's facts. A radio takes the full width; the rest pair up."""
    if section.title:
        st.subheader(section.title)
    if section.intro:
        st.caption(section.intro)
    facts = _facts()
    paired: list[Fact] = []

    def flush() -> None:
        if not paired:
            return
        columns = st.columns(2)
        for position, fact in enumerate(paired):
            with columns[position % 2]:
                _fact_widget(fact, facts.get(fact.id))
        paired.clear()

    for fact in _pack_facts().facts_in(section.id):
        if fact.kind == "choice" and fact.default is not None:
            flush()
            _fact_widget(fact, facts.get(fact.id))
        else:
            paired.append(fact)
    flush()


def pack_questions(placement: Placement) -> None:
    """The sections the pack asks on one step, in the order it declares them."""
    for section in _pack_facts().sections_for(placement):
        section_questions(section)


def save_pack_answers(placement: Placement) -> None:
    """Read every fact asked on a step into the draft."""
    schema = _pack_facts()
    for section in schema.sections_for(placement):
        for fact in schema.facts_in(section.id):
            _facts()[fact.id] = _fact_answer(fact)


def _tree_answers(tree: Tree) -> dict[str, str]:
    facts = _facts()
    return {node: str(facts[node]) for node in tree.nodes if facts.get(node) not in (None, "")}


def answer_tree_question(node_id: str) -> None:
    """Record one answer of the tree, and drop the answers no longer on the path."""
    tree = _project_tree()
    facts = _facts()
    answer = _picked(_fact_key(node_id), _labels(_pack_facts().by_id[node_id]))
    if answer:
        facts[node_id] = answer
    else:
        facts.pop(node_id, None)
    walked = walk(tree, _tree_answers(tree))
    on_path = {step.node for step in walked.path}
    if walked.pending is not None:
        on_path.add(walked.pending)
    for node in tree.nodes:
        if node not in on_path:
            facts.pop(node, None)


def _tree_question(tree: Tree, node_id: str, answer: str | None) -> None:
    node, labels = tree.nodes[node_id], _labels(_pack_facts().by_id[node_id])
    shown = list(labels.values())
    st.radio(
        node.question,
        options=shown,
        index=shown.index(labels[answer]) if answer in labels else None,
        horizontal=True,
        key=WIDGET + _fact_key(node_id),
        help=node.help or None,
        on_change=answer_tree_question,
        args=(node_id,),
    )


def project_tree() -> None:
    """The pack's decision tree, one question at a time, and the outcome the answers reach.

    The questions sit outside the form so that each answer shows the next one
    at once. Each answer is saved to the draft as it is given.
    """
    tree = _project_tree()
    if tree is None:
        return
    st.subheader(tree.title or "About this project")
    st.caption(
        "Each answer can tighten the risk profile of this project, never loosen it. "
        "Not knowing takes the careful branch."
    )
    walked = walk(tree, _tree_answers(tree))
    for step in walked.path:
        _tree_question(tree, step.node, step.answer)
    if walked.pending is not None:
        _tree_question(tree, walked.pending, None)
    if walked.outcome is not None:
        st.caption(
            f"Outcome: {tree.outcomes[walked.outcome].label}. The review step shows what "
            "that changes."
        )


# --- step 1: project -----------------------------------------------------------------------


def save_project() -> None:
    if not _value("project_name"):
        _flash("error", "Give the project a name.")
        return
    _draft().update(
        use_case_name=_value("project_name"),
        unit=_value("project_unit"),
        description=_value("project_question"),
    )
    _governance().update(
        project_end_date=_value("project_end"), fund_account=_value("project_fund")
    )
    save_pack_answers("project")
    _advance()


def step_project(app: App) -> None:
    st.header("Project")
    st.write("Say what you want to build and the question it answers. Rough is fine.")
    draft, governance = _draft(), _governance()
    units = [value.label for value in app.pick_list("units")]

    with st.form("project"):
        _text("Project name *", "project_name", draft.get("use_case_name"))
        current_unit = draft.get("unit") or ""
        st.selectbox(
            "Unit",
            options=["", *units],
            index=units.index(current_unit) + 1 if current_unit in units else 0,
            key=WIDGET + "project_unit",
            help="The school, department, lab or office this work belongs to.",
        )
        st.text_area(
            "Research or operational question",
            value=draft.get("description") or "",
            key=WIDGET + "project_question",
            help="What you want to learn or report, in a sentence or two.",
        )
        left, right = st.columns(2)
        with left:
            _date("Project end date", "project_end", governance.get("project_end_date"))
        with right:
            _text(
                "Fund or account for compute and storage",
                "project_fund",
                governance.get("fund_account"),
            )
        pack_questions("project")
        st.form_submit_button("Save and continue", on_click=save_project)


# --- step 2: people ------------------------------------------------------------------------


def save_people() -> None:
    _section("requestor").update(
        name=_value("requestor_name"),
        unit=_draft().get("unit") or "",
        access_end_date=_value("requestor_end"),
    )
    save_pack_answers("people")
    _section("owner").update(name=_value("owner_name"), email=_value("owner_email"))
    _section("technical_contact").update(
        name=_value("technical_name"), email=_value("technical_email")
    )
    _advance()


def add_person() -> None:
    if _value("person_name"):
        _draft()["stakeholders"].append(
            {
                "name": _value("person_name"),
                "email": _value("person_email"),
                "role": _value("person_role"),
            }
        )


def step_people(app: App) -> None:
    st.header("People")
    st.write(
        "Who is asking, who is responsible for how the data is used, and who to call "
        "about the technical side. Nobody here approves anything."
    )
    requestor = _section("requestor")
    owner, technical = _section("owner"), _section("technical_contact")

    with st.form("people"):
        st.subheader("Requester")
        left, right = st.columns(2)
        with left:
            _text("Your name", "requestor_name", requestor.get("name"))
        with right:
            _date(
                "Date your access to this data should end, if it is for a term",
                "requestor_end",
                requestor.get("access_end_date"),
                help="Usually the end of a term, an appointment or an engagement. "
                "The platform does not grant or remove access.",
            )
        pack_questions("people")

        st.subheader("Responsible person")
        st.caption(
            "The PI or unit head responsible for how this project uses the data. One person, "
            "not a team or a shared mailbox. This is not the owner of the source data."
        )
        left, right = st.columns(2)
        with left:
            _text("Name", "owner_name", owner.get("name"))
        with right:
            _text("Email", "owner_email", owner.get("email"))

        st.subheader("Technical contact")
        left, right = st.columns(2)
        with left:
            _text("Name", "technical_name", technical.get("name"))
        with right:
            _text("Email", "technical_email", technical.get("email"))
        st.form_submit_button("Save and continue", on_click=save_people)

    with st.expander("Add another person involved"):
        with st.form("add_person", clear_on_submit=True):
            st.text_input("Name", key=WIDGET + "person_name")
            st.text_input("Email", key=WIDGET + "person_email")
            st.selectbox(
                "Role",
                options=[value.label for value in app.pick_list("stakeholder_roles")],
                key=WIDGET + "person_role",
            )
            st.form_submit_button("Add person", on_click=add_person)
    _removable(
        "person",
        _draft()["stakeholders"],
        lambda row: f"{row['name']} ({row.get('role') or 'no role'})",
    )


# --- step 3: data sources -------------------------------------------------------------------


def add_table() -> None:
    if not _value("table_name"):
        _flash("error", "Give the table a name.")
        return
    intake_service.add_source_table(
        _draft(), _value("table_system"), _value("table_name"), _value("table_columns")
    )


def _uploaded() -> list[tuple[str, bytes]]:
    """The files in the upload box, as (name, content)."""
    return [(file.name, file.getvalue()) for file in st.session_state.get(WIDGET + "upload") or []]


def read_files(app: App) -> None:
    files = _uploaded()
    if not files:
        _flash("error", "Choose at least one file.")
        return
    received = _value("file_received")
    try:
        date.fromisoformat(received or "2000-01-01")
    except ValueError:
        _flash("error", "Write the date received as YYYY-MM-DD.")
        return

    notes, tables = [], 0
    for name, data in files:
        try:
            profile = intake_service.add_profiled_file(
                _draft(),
                name,
                data,
                app.today,
                _value("file_supplier"),
                received,
                _value("file_agreement"),
            )
        except ProfileError as error:
            notes.append(str(error))
            continue
        for table in profile.tables:
            tables += 1
            st.session_state.profiles[table.table_name] = table
            st.session_state.pop(f"{WIDGET}columns_{table.table_name}", None)
            notes += [f"{profile.file_name}, {table.table_name}: {p}" for p in table.problems]
    st.session_state.upload_notes = notes
    if tables:
        _flash("success", f"Read {tables} table(s) from {len(files)} file(s). Check them below.")
    else:
        _flash("error", "No file could be read. See the notes below.")


def save_columns(table_name: str) -> None:
    count = intake_service.update_source_columns(
        _draft(), table_name, _value(f"columns_{table_name}")
    )
    _flash("success", f"{table_name}: {count} columns saved.")


def remove_table(table_name: str) -> None:
    intake_service.remove_source_table(_draft(), table_name)
    st.session_state.profiles.pop(table_name, None)


def upload_files(app: App) -> None:
    st.subheader("Start from your files")
    st.write(
        "Upload CSV or Excel extracts and the tables and columns are filled in for you. "
        "The file is read once to count and classify its columns. It is not stored: only "
        "its name, its checksum and what you say about where it came from are kept."
    )
    with st.form("upload_files", clear_on_submit=True):
        st.file_uploader(
            "Files",
            type=["csv", "tsv", "txt", "xlsx", "xlsm"],
            accept_multiple_files=True,
            key=WIDGET + "upload",
        )
        left, middle, right = st.columns(3)
        left.text_input(
            "Who supplied them",
            key=WIDGET + "file_supplier",
            help="The office or person the files came from. For example: Office of the Registrar.",
        )
        middle.text_input("Date received", key=WIDGET + "file_received", placeholder="YYYY-MM-DD")
        right.text_input(
            "Agreement reference",
            key=WIDGET + "file_agreement",
            help="The data use agreement that covers these files, if there is one.",
        )
        st.form_submit_button("Read files", on_click=read_files, args=(app,))

    for note in st.session_state.upload_notes:
        st.warning(note)
    for file in _draft()["source_files"]:
        origin = f", from {file['supplier']}" if file.get("supplier") else ""
        received = f", received {file['received_on']}" if file.get("received_on") else ""
        st.caption(
            f"{file['file_name']}: {file['row_count']} rows{origin}{received}. "
            f"Checksum {file['sha256'][:12]}."
        )
    current = {row["table_name"] for row in _draft()["source_tables"]}
    profiles = [p for name, p in st.session_state.profiles.items() if name in current]
    for hint in join_hints(profiles):
        st.info(
            f"{hint.left_table} and {hint.right_table} both have a column named {hint.column}, "
            f"and {hint.overlap:.0%} of its values match. If it links the two tables, add "
            "'join' to that column."
        )


def step_data(app: App) -> None:
    st.header("Data sources")
    upload_files(app)
    st.subheader("Or list a table by hand")
    st.write(
        "List each table, file or sheet you plan to use and its columns. Column names are "
        "enough to start: types and keys can come later."
    )
    with st.form("add_table", clear_on_submit=True):
        left, right = st.columns(2)
        left.text_input(
            "Where it comes from",
            key=WIDGET + "table_system",
            help="A system, an office or a file share. For example: registrar, survey.",
        )
        right.text_input("Table, file or sheet name *", key=WIDGET + "table_name")
        st.text_area(
            "Columns, one per line",
            key=WIDGET + "table_columns",
            height=180,
            help="Write each line as: name, type, key. The type and the last word are "
            "optional. Use 'key' for the table's key and 'join' for a column that links "
            "to another table. Example: student_id, varchar, key",
        )
        st.form_submit_button("Add table", on_click=add_table)

    counts: dict[str, int] = {}
    for column in _draft()["source_columns"]:
        counts[column["table_name"]] = counts.get(column["table_name"], 0) + 1
    if _draft()["source_tables"]:
        st.subheader("Tables in this project")
    for position, row in enumerate(_draft()["source_tables"]):
        name = row["table_name"]
        left, right = st.columns([6, 1])
        source = f" from {row['schema_name']}" if row.get("schema_name") else ""
        rows = f", {row['row_count']} rows" if row.get("row_count") is not None else ""
        left.write(f"**{name}**{source}: {counts.get(name, 0)} columns{rows}")
        right.button(
            "Remove",
            key=f"{WIDGET}remove_table_{position}",
            on_click=remove_table,
            args=(name,),
        )
        with st.expander(f"Edit the columns of {name}"):
            st.text_area(
                "Columns, one per line: name, type, key",
                value=intake_service.columns_as_text(_draft(), name),
                key=f"{WIDGET}columns_{name}",
                height=200,
            )
            st.button(
                "Save columns",
                key=f"{WIDGET}save_columns_{name}",
                on_click=save_columns,
                args=(name,),
            )
    st.button("Continue", key=WIDGET + "data_continue", on_click=_advance)


# --- step 4: sensitivity and risk -------------------------------------------------------------


def save_sensitivity() -> None:
    subjects = [part.strip() for part in _value("data_subjects").split(",") if part.strip()]
    _governance().update(
        classification=_picked("classification", LEVELS),
        data_subjects=subjects,
        deidentification_level=_picked("deidentification_level", DEIDENTIFICATION),
        deidentification_determined_by=_value("deidentification_by"),
    )
    save_pack_answers("domain")
    _advance()


def add_agreement() -> None:
    if _value("agreement_reference"):
        _governance().setdefault("agreements", []).append(
            {
                "reference": _value("agreement_reference"),
                "provider": _value("agreement_provider"),
                "expiry": _value("agreement_expiry"),
            }
        )


def save_column_decisions() -> None:
    for position, candidate in enumerate(intake_service.sensitive_candidates(_draft())):
        intake_service.record_decision(
            candidate.row,
            _picked(f"decision_{position}", DECISIONS),
            _value(f"decision_by_{position}"),
            _value(f"decision_reason_{position}"),
        )
    _flash("success", "Column decisions saved.")


def step_sensitivity(app: App) -> None:
    pack, schema = active_pack(), _pack_facts()
    st.header(STEPS[3])
    st.caption(
        f"Domain pack: {pack.label}, version {pack.version}. "
        f"Organization risk appetite: {app.appetite}."
    )
    if schema.intro:
        st.info(schema.intro)
    governance = _governance()
    project_tree()

    with st.form("sensitivity"):
        st.subheader("About the data")
        left, right = st.columns(2)
        with left:
            _choice(
                "Data classification level",
                "classification",
                LEVELS,
                governance.get("classification"),
                help="The level from the organization's data classification policy.",
            )
            _text(
                "Who the data is about",
                "data_subjects",
                ", ".join(governance.get("data_subjects") or []),
                help="For example: students, employees, applicants, clients. Leave empty "
                "if the data is not about people.",
            )
        with right:
            _choice(
                "De-identification level",
                "deidentification_level",
                DEIDENTIFICATION,
                governance.get("deidentification_level"),
            )
            _text(
                "Who confirmed that level",
                "deidentification_by",
                governance.get("deidentification_determined_by"),
                help="Needed for de-identified data and for a limited data set.",
            )
        pack_questions("domain")
        st.form_submit_button("Save and continue", on_click=save_sensitivity)

    st.subheader("Data use agreements")
    with st.form("add_agreement", clear_on_submit=True):
        left, middle, right = st.columns(3)
        left.text_input("Agreement reference", key=WIDGET + "agreement_reference")
        middle.text_input("Data provider", key=WIDGET + "agreement_provider")
        right.text_input("End date", placeholder="YYYY-MM-DD", key=WIDGET + "agreement_expiry")
        st.form_submit_button("Add agreement", on_click=add_agreement)
    _removable(
        "agreement",
        governance.setdefault("agreements", []),
        lambda row: f"{row['reference']} ({row.get('provider') or 'no provider'}"
        + (f", ends {row['expiry']})" if row.get("expiry") else ")"),
    )
    column_decisions()


def column_decisions() -> None:
    st.subheader("Columns that look sensitive")
    st.caption(disclaimer())
    candidates = intake_service.sensitive_candidates(_draft())
    if not candidates:
        st.write("No column name matched a sensitive type.")
        return
    st.write(
        "Until you record a decision, the generated design protects the column for you: "
        "a column flagged from its name is masked, and a government identifier or a column "
        "marked restricted is left out. Nothing here stops a run."
    )
    shown = list(DECISIONS.values())
    with st.form("column_decisions"):
        for position, candidate in enumerate(candidates):
            flag = candidate.flag
            suggested = candidate.suggestion.label if candidate.suggestion else "Marked by hand"
            level = f", {flag.sensitivity.value.lower()}" if flag else ""
            st.markdown(f"**{candidate.label}** ({suggested}{level})")
            if flag and not flag.decided:
                applied = DECISIONS[flag.strategy.value]
                st.caption(
                    f"No decision yet. For now the design applies: {applied}."
                    + (f" {flag.problem}" if flag.problem else "")
                )
            left, middle, right = st.columns([2, 1, 2])
            current = intake_service.recorded_decision(candidate.row)
            left.selectbox(
                "Decision",
                options=shown,
                index=shown.index(DECISIONS.get(current, DECISIONS[""])),
                key=f"{WIDGET}decision_{position}",
            )
            middle.text_input(
                "Decided by",
                value=candidate.row.get("decision_by") or "",
                key=f"{WIDGET}decision_by_{position}",
            )
            right.text_input(
                "Reason",
                value=candidate.row.get("decision_reason") or "",
                key=f"{WIDGET}decision_reason_{position}",
            )
        st.form_submit_button("Save column decisions", on_click=save_column_decisions)


# --- step 5: requirements and quality rules ----------------------------------------------------


def add_requirement() -> None:
    if _value("requirement"):
        rows = _draft()["functional_requirements"]
        rows.append(
            {
                "requirement_id": f"FR-{len(rows) + 1:03d}",
                "requirement_description": _value("requirement"),
            }
        )


def add_rule() -> None:
    if _value("rule_name") and _value("rule_table"):
        _draft()["data_quality_rules"].append(
            {
                "rule_name": _value("rule_name"),
                "rule_type_code": _value("rule_type"),
                "target_table": _value("rule_table"),
                "target_column": _value("rule_column"),
                "severity_level": _value("rule_severity"),
                "rule_sql": "",
            }
        )


def step_rules(app: App) -> None:
    st.header("Requirements and quality rules")
    st.write("Optional. Add what you already know and skip the rest.")
    draft = _draft()

    with st.form("add_requirement", clear_on_submit=True):
        st.text_area(
            "Something the data product must do", height=80, key=WIDGET + "requirement"
        )
        st.form_submit_button("Add requirement", on_click=add_requirement)
    _removable(
        "requirement",
        draft["functional_requirements"],
        lambda row: f"{row['requirement_id']}: {row['requirement_description']}",
    )

    with st.form("add_rule", clear_on_submit=True):
        left, right = st.columns(2)
        left.text_input("Rule name", key=WIDGET + "rule_name")
        right.selectbox("Kind of rule", options=RULE_TYPES, key=WIDGET + "rule_type")
        left.selectbox(
            "Table",
            options=[row["table_name"] for row in draft["source_tables"]],
            key=WIDGET + "rule_table",
        )
        right.text_input("Column", key=WIDGET + "rule_column")
        left.selectbox("Severity", options=SEVERITIES, index=2, key=WIDGET + "rule_severity")
        st.form_submit_button("Add rule", on_click=add_rule)
    _removable(
        "rule",
        draft["data_quality_rules"],
        lambda row: f"{row['rule_name']}: {row['rule_type_code']} on "
        f"{row['target_table']}.{row['target_column']}",
    )
    st.button("Continue", key=WIDGET + "rules_continue", on_click=_advance)


# --- step 6: model and refresh -----------------------------------------------------------------


def save_model() -> None:
    name = _value("target_name")
    draft = _draft()
    draft["target_tables"] = [{"table_name": name, "grain": _value("target_grain")}] if name else []
    draft["refresh_frequency"] = _value("refresh")
    _governance()["storage_estimate_gb"] = _value("storage") or None
    _advance()


def step_model(app: App) -> None:
    st.header("Model and refresh")
    st.write(
        "Optional. If you leave this empty, the design proposes tables from your sources "
        "and you can change them later."
    )
    draft, governance = _draft(), _governance()
    target = draft["target_tables"][0] if draft["target_tables"] else {}
    refresh = draft.get("refresh_frequency")

    with st.form("model"):
        left, right = st.columns(2)
        with left:
            _text(
                "Table you want at the end",
                "target_name",
                target.get("table_name"),
                help="Start the name with fact_ for events or measures, dim_ for a list of things.",
            )
            st.selectbox(
                "How often it should refresh",
                options=REFRESH,
                index=REFRESH.index(refresh) if refresh in REFRESH else 0,
                key=WIDGET + "refresh",
            )
        with right:
            _text(
                "What one row stands for",
                "target_grain",
                target.get("grain"),
                help="For example: one student per term.",
            )
            st.number_input(
                "Storage estimate in GB",
                min_value=0.0,
                value=float(governance.get("storage_estimate_gb") or 0.0),
                key=WIDGET + "storage",
            )
        st.form_submit_button("Save and continue", on_click=save_model)


# --- step 7: review and submit -----------------------------------------------------------------


def _show_gaps(title: str, gaps: list[Gap]) -> None:
    if not gaps:
        return
    st.markdown(f"**{title}**")
    for gap in gaps:
        st.markdown(f"- {gap.title}. {gap.issue}")
        st.caption(gap.guidance)


def show_profile(profile: RiskProfile) -> None:
    """Where the risk profile came from and what it changed from the pack defaults."""
    about = explain_profile(profile)
    st.markdown(f"**Risk profile: {profile.label}.**")
    st.caption(
        f"Domain pack {about.pack_label}, version {about.pack_version}. "
        f"Organization risk appetite: {about.appetite}."
    )
    for step in about.path:
        st.markdown(f"- {step.question} **{step.answer}**")
    if profile.tree_id is None and _project_tree() is not None:
        st.warning(
            f"The project questions on the {STEPS[3]} step are not answered, so the profile "
            "is the organization appetite alone."
        )
    elif not about.complete:
        asked = f" The next one is: {about.pending_question}" if about.pending_question else ""
        st.warning(
            "The project questions are not all answered, so no project outcome applies "
            f"yet.{asked} Answer them on the {STEPS[3]} step."
        )
    if about.changes:
        st.markdown("Changed from the pack defaults:")
        for change in about.changes:
            st.markdown(
                f"- {change.setting}: {change.applied} (the pack default is {change.default})"
            )
    else:
        st.caption("Every setting is the pack default.")


def show_gap_report(report: GapReport, name_profile: bool = True) -> None:
    """The gap report, ethics and privacy apart from data design."""
    if name_profile:
        st.caption(f"Risk profile: {report.risk_profile.label}.")
    if not report.gaps:
        st.success("No gaps recorded.")
        return
    for group, heading in GROUPS.items():
        blocking = [gap for gap in report.blocking if gap.group is group]
        advisory = [gap for gap in report.advisory if gap.group is group]
        if not blocking and not advisory:
            continue
        st.subheader(heading)
        _show_gaps("Needed before this project can move from Sandbox to Managed", blocking)
        _show_gaps("Worth doing", advisory)
    if report.ready_for_promotion:
        st.caption(
            "No blocking gaps recorded. That reflects what was entered here on "
            f"{report.evaluated_on.isoformat()}. It is not a clearance to share the data."
        )


def submit(app: App) -> None:
    try:
        submission = intake_service.submit(app.repository, _draft(), app.today, app.appetite)
    except (intake_service.NoStorage, intake_service.IntakeRejected) as error:
        _flash("error", str(error))
        return
    st.session_state.submission = {
        "use_case_id": submission.intake.use_case_id,
        "expires_on": submission.expires_on.isoformat(),
        "report": submission.report.model_dump_json(),
        "quarantined": [
            (item.label, item.acknowledge_by.isoformat(), item.resolve_by.isoformat())
            for item in submission.quarantine
            if item.is_open
        ],
    }
    st.session_state.view = "done"


def step_review(app: App) -> None:
    st.header("Review and submit")
    review = intake_service.review(_draft(), app.today, app.appetite)
    if review.problems:
        st.error("Fix these before you submit:")
        for problem in review.problems:
            st.write(f"- {problem}")
        return

    draft = _draft()
    st.write(
        f"**{draft['use_case_name']}**: {len(draft['source_tables'])} source tables, "
        f"{len(draft['source_columns'])} columns, {len(draft['data_quality_rules'])} quality "
        "rules."
    )
    st.info(
        "Nothing below stops you from submitting or from generating a design. A submitted "
        "project starts in the Sandbox tier, which expires after 90 days unless renewed."
    )
    show_profile(review.report.risk_profile)
    show_gap_report(review.report, name_profile=False)
    st.button("Submit", type="primary", key=WIDGET + "submit", on_click=submit, args=(app,))


STEP_SCREENS = (
    step_project,
    step_people,
    step_data,
    step_sensitivity,
    step_rules,
    step_model,
    step_review,
)


# --- other screens ---------------------------------------------------------------------------


def screen_done(app: App) -> None:
    submission = st.session_state.submission
    st.success(f"Saved as a Sandbox project: {submission['use_case_id']}")
    st.write(
        f"The Sandbox period ends on **{submission['expires_on']}** unless the responsible "
        "person renews it. Nobody is waiting to approve this: you can generate the design "
        "now and keep editing the intake."
    )
    for label, acknowledge_by, resolve_by in submission["quarantined"]:
        st.warning(
            f"{label} is restricted and has no recorded decision, so it is left out of the "
            f"design and is in quarantine. Acknowledge it by {acknowledge_by} and record a "
            f"decision by {resolve_by}, on the Quarantine page. The design can be generated "
            "without it."
        )
    show_gap_report(GapReport.model_validate_json(submission["report"]))
    left, right = st.columns(2)
    left.button(
        "Generate the design",
        type="primary",
        key=WIDGET + "go_artifacts",
        on_click=_show,
        args=("artifacts",),
    )
    right.button("Start another project", key=WIDGET + "start_another", on_click=_new_project)


def acknowledge_item(app: App, item: QuarantineItem) -> None:
    try:
        quarantine_service.acknowledge(
            app.repository,
            item.use_case_id,
            item.item_id,
            _value(f"q_ack_by_{item.item_id}"),
            app.today,
        )
    except (ValueError, LookupError) as error:
        _flash("error", str(error))


def resolve_item(app: App, item: QuarantineItem) -> None:
    decision = _picked(f"q_decision_{item.item_id}", DECISIONS)
    decided_by, reason = _value(f"q_by_{item.item_id}"), _value(f"q_reason_{item.item_id}")
    try:
        resolved = intake_service.resolve_quarantined(
            app.repository,
            item.use_case_id,
            item.item_id,
            decision,
            decided_by,
            reason,
            app.today,
            app.appetite,
        )
    except (ValueError, LookupError) as error:
        _flash("error", str(error))
        return
    _carry_into_draft(item, decision, decided_by, reason)
    _flash(
        "success",
        f"{resolved.label} is out of quarantine: {resolved.resolution_note} "
        "Generate the design again to apply it.",
    )


def _carry_into_draft(item: QuarantineItem, decision: str, decided_by: str, reason: str) -> None:
    """Put the decision into the open draft too, so saving it does not undo the decision."""
    draft = st.session_state.get("draft")
    if not draft:
        return
    row = intake_service.apply_resolution(draft, item, decision, decided_by, reason)
    if row is None:
        return
    for position, candidate in enumerate(intake_service.sensitive_candidates(draft)):
        if candidate.row is row:  # the column's widgets show the new decision when drawn again
            for key in ("decision", "decision_by", "decision_reason"):
                st.session_state.pop(f"{WIDGET}{key}_{position}", None)


def nudge_item(app: App, item: QuarantineItem) -> None:
    try:
        nudged = quarantine_service.nudge(
            app.repository,
            item.use_case_id,
            item.item_id,
            _value(f"q_nudge_by_{item.item_id}"),
            app.today,
        )
    except (ValueError, LookupError) as error:
        _flash("error", str(error))
        return
    people = ", ".join(nudged.notices[-1].recipients)
    _flash("success", f"Nudge recorded for {item.label}, addressed to {people}.")


def _aging_rows(issues: list[OutstandingIssue]) -> list[dict[str, Any]]:
    return [
        {
            "Project": issue.use_case_name or issue.use_case_id,
            "Column": f"{issue.table_name}.{issue.column_name}",
            "First seen": issue.observed_on.isoformat(),
            "Days open": issue.days_open,
            "Waiting for": issue.waiting_for.capitalize(),
            "Waiting on": issue.waiting_on,
            "Due": (
                issue.resolve_by if issue.waiting_for == "DECISION" else issue.acknowledge_by
            ).isoformat(),
            "Days overdue": issue.days_overdue,
            "Escalated to": ", ".join(issue.escalated_to),
            "Nudges": issue.nudges,
        }
        for issue in issues
    ]


def _aging(app: App, issues: list[OutstandingIssue]) -> None:
    """The summary numbers, the aging table and its download."""
    overdue_count = sum(1 for issue in issues if issue.days_overdue)
    left, middle, right = st.columns(3)
    left.metric("Waiting for a decision", len(issues))
    middle.metric("Overdue", overdue_count)
    right.metric("Oldest, in days", max(issue.days_open for issue in issues))
    st.checkbox("Show overdue only", key=WIDGET + "q_overdue_only")
    shown = [i for i in issues if i.days_overdue] if _value("q_overdue_only") else issues
    st.dataframe(_aging_rows(shown), use_container_width=True, hide_index=True)
    st.download_button(
        "Download this list as CSV",
        data=quarantine_service.as_csv(shown),
        file_name=f"quarantine_{app.today.isoformat()}.csv",
        mime="text/csv",
        key=WIDGET + "q_download",
    )


def _open_item(app: App, item: QuarantineItem) -> None:
    key = item.item_id
    st.markdown(f"**{item.label}** in {item.use_case_id} ({item.status.value.lower()})")
    st.caption(
        f"{item.reason} Opened {item.opened_on.isoformat()}. Acknowledge by "
        f"{item.acknowledge_by.isoformat()}. Decide by {item.resolve_by.isoformat()}."
    )
    late = overdue(item, app.today)
    if late:
        st.warning(f"Overdue. {late} The column stays out of the design.")
    for notice in item.notices:
        people = ", ".join(notice.recipients) or "nobody named on the project"
        st.caption(f"Notice {notice.sent_on.isoformat()} to {people}: {notice.message}")
    left, right = st.columns([3, 1])
    left.text_input("Your name, to nudge", key=f"{WIDGET}q_nudge_by_{key}")
    right.button("Nudge", key=f"{WIDGET}q_nudge_{key}", on_click=nudge_item, args=(app, item))
    if item.acknowledged_by:
        st.caption(f"Acknowledged by {item.acknowledged_by} on {item.acknowledged_on}.")
    else:
        left, right = st.columns([3, 1])
        left.text_input("Your name", key=f"{WIDGET}q_ack_by_{key}")
        right.button(
            "Acknowledge",
            key=f"{WIDGET}q_ack_{key}",
            on_click=acknowledge_item,
            args=(app, item),
        )
    left, middle, right = st.columns([2, 1, 2])
    left.selectbox(
        "Decision", options=[d for d in DECISIONS.values()][1:], key=f"{WIDGET}q_decision_{key}"
    )
    middle.text_input("Decided by", key=f"{WIDGET}q_by_{key}")
    right.text_input("Reason", key=f"{WIDGET}q_reason_{key}")
    st.button(
        "Record decision",
        key=f"{WIDGET}q_resolve_{key}",
        on_click=resolve_item,
        args=(app, item),
    )
    st.markdown("---")


def screen_quarantine(app: App) -> None:
    st.header("Quarantine")
    st.write(
        "A restricted column with no recorded decision is left out of every generated "
        "design, and the run goes on without it. Each such column is listed here until a "
        "named person decides what to do with it. Recording a decision changes the intake, "
        "and the next design applies it."
    )
    st.caption(
        "Notices are recorded here for the people the escalation policy names at each "
        "step. This version sends no email, so use the download to pass the list on. "
        + disclaimer()
    )
    if app.repository is None:
        st.info("No database is configured, so no quarantine records are kept.")
        return
    records = quarantine_service.refresh(app.repository, app.today, app.appetite)
    issues = quarantine_service.outstanding(app.repository, app.today, records)
    items = {item.item_id: item for item in records}
    if issues:
        _aging(app, issues)
        st.subheader("Act on a column")
    else:
        st.success("No column is waiting for a decision.")
    for issue in issues:
        _open_item(app, items[issue.item_id])
    settled = [item for item in items.values() if not item.is_open]
    if settled:
        st.subheader("Resolved")
    for item in settled:
        used = (
            f"Applied in run {item.applied_in_run}."
            if item.applied_in_run
            else "No design has been generated since."
        )
        who = f" by {item.resolved_by}" if item.resolved_by else ""
        st.markdown(f"**{item.label}** in {item.use_case_id}")
        st.caption(f"Resolved {item.resolved_on}{who}: {item.resolution_note} {used}")


def add_unit(app: App) -> None:
    try:
        reference_service.add_value(app.repository, app.config, "units", _value("unit_label"))
    except ValueError as error:
        _flash("error", str(error).capitalize() + ".")


def screen_admin(app: App) -> None:
    st.header("Units")
    st.write("The schools, departments, labs and offices a project can belong to.")
    units = app.pick_list("units")
    if app.repository is None:
        st.info(
            "No database is configured, so this list comes from the configuration file "
            "and cannot be edited here."
        )
        for value in units:
            st.write(f"- {value.label}")
        return

    with st.form("add_unit", clear_on_submit=True):
        st.text_input("New unit", key=WIDGET + "unit_label")
        st.form_submit_button("Add unit", on_click=add_unit, args=(app,))
    for value in units:
        left, right = st.columns([6, 1])
        left.write(value.label)
        right.button(
            "Remove",
            key=f"{WIDGET}remove_unit_{value.code}",
            on_click=reference_service.remove_value,
            args=(app.repository, app.config, "units", value.code),
        )
    st.caption("Removing a unit does not change projects that already recorded it.")


def save_draft(app: App) -> None:
    try:
        intake_service.save_draft(app.repository, _draft(), app.today, app.appetite)
    except intake_service.IntakeRejected as rejected:
        _flash("error", "The draft was not saved. " + " ".join(rejected.problems))
    except intake_service.NoStorage as error:
        _flash("error", str(error))
    else:
        _flash("success", "Draft saved.")


def open_saved(app: App) -> None:
    try:
        use_case_id = _value("saved_pick").rsplit("(", 1)[-1].rstrip(")")
        start_draft(intake_service.load_draft(app.repository, use_case_id))
    except UseCaseNotFound as error:
        _flash("error", str(error))


def sidebar(app: App) -> None:
    with st.sidebar:
        st.title("Data Product Delivery")
        for view, label in VIEWS.items():
            st.button(
                label,
                use_container_width=True,
                key=f"{WIDGET}view_{view}",
                on_click=_show,
                args=(view,),
            )
        if st.session_state.view != "wizard":
            return

        st.markdown("---")
        for position, name in enumerate(STEPS):
            marker = "➡️ " if position == st.session_state.step else ""
            st.button(
                f"{marker}{position + 1}. {name}",
                use_container_width=True,
                key=f"{WIDGET}step_{position}",
                on_click=_go_to_step,
                args=(position,),
            )

        st.markdown("---")
        st.button(
            "Save draft",
            use_container_width=True,
            key=WIDGET + "save_draft",
            on_click=save_draft,
            args=(app,),
        )
        saved = intake_service.list_saved(app.repository)
        if saved:
            st.selectbox(
                "Saved projects",
                options=[f"{item.use_case_name} ({item.use_case_id})" for item in saved],
                key=WIDGET + "saved_pick",
            )
            st.button(
                "Open",
                use_container_width=True,
                key=WIDGET + "open_saved",
                on_click=open_saved,
                args=(app,),
            )
        st.button(
            "Start over", use_container_width=True, key=WIDGET + "start_over", on_click=_new_project
        )


# --- the app ---------------------------------------------------------------------------------


def render(app: App) -> None:
    if "draft" not in st.session_state:
        _new_project()
    css = (APP_DIR / "assets" / "app.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
    st.markdown('<div class="main-header">Data Product Delivery</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-header">Data product intake for research and administrative units</div>',
        unsafe_allow_html=True,
    )
    get_error_manager().render_notification_widget()
    sidebar(app)

    kind, text = st.session_state.pop("flash", ("", ""))
    if text:
        (st.error if kind == "error" else st.success)(text)

    view = st.session_state.view
    if view == "artifacts":
        render_artifact_viewer(config=app.config)
    elif view == "quarantine":
        screen_quarantine(app)
    elif view == "admin":
        screen_admin(app)
    elif view == "done":
        screen_done(app)
    else:
        step = st.session_state.step
        st.markdown(
            f'<div class="step-indicator">Step {step + 1} of {len(STEPS)}</div>',
            unsafe_allow_html=True,
        )
        STEP_SCREENS[step](app)


def main(repository: Repository | None = None, today: date | None = None) -> None:
    """Run the app. Tests pass a repository and a date. A deployment passes neither."""
    config = load_config()
    render(App(config, repository or connect(config), today))


if __name__ == "__main__":
    main()
