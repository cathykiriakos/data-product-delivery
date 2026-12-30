"""Checks a policy file cannot express with a primitive, registered by id.

A policy rule with no ``check`` block is looked up here by its ``id``. Keep
this list short: a check belongs here only when it reads several fields in a
way no primitive covers. Each one says in its docstring why.

Wording here is fixed in code, so a pack that wants different words for one
of these needs a primitive or a new Python check. Five remain after D2.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from delivery.contracts.governance import Answer, IrbDetermination
from delivery.contracts.intake import UseCaseIntake
from delivery.governance.checks.primitives import flags_of
from delivery.pipeline.intake_rows import as_bool, columns_of, table_name

Check = Callable[[UseCaseIntake, date], list[str]]

PYTHON_CHECKS: dict[str, Check] = {}


def python_check(check: Check) -> Check:
    PYTHON_CHECKS[check.__name__] = check
    return check


def _named(value: str | None) -> bool:
    return bool((value or "").strip())


@python_check
def human_subjects_answered(intake: UseCaseIntake, today: date) -> list[str]:
    """A ``no`` needs a name only when the data is about people, which is read
    from the data subjects list and from the column flags together."""
    governance = intake.governance
    ethics = governance.ethics
    if ethics.human_subjects is Answer.UNSURE:
        return ["Whether this is human subjects research is marked unsure."]
    about_people = bool(governance.data_subjects) or bool(flags_of(intake))
    if (
        ethics.human_subjects is Answer.NO
        and about_people
        and not _named(ethics.human_subjects_determined_by)
    ):
        return [
            "You answered no for data about people and did not record who told you so."
        ]
    return []


@python_check
def irb_determination_recorded(intake: UseCaseIntake, today: date) -> list[str]:
    """Which fields a decision needs depends on which decision it is, and a
    contradiction between two answers is reported as one issue."""
    ethics = intake.governance.ethics
    decision = ethics.irb_determination
    if ethics.human_subjects is not Answer.YES:
        return []
    if decision is None:
        return ["You answered yes to human subjects research and no IRB decision is recorded."]
    if decision is IrbDetermination.PENDING:
        return ["The IRB submission is recorded as pending. No decision has been made yet."]
    issues = []
    if decision is IrbDetermination.NOT_HUMAN_SUBJECTS_RESEARCH:
        issues.append(
            "You answered yes to human subjects research, and the recorded IRB decision "
            "says it is not. Change one of them."
        )
    if not _named(ethics.irb_protocol):
        issues.append("An IRB decision is recorded without a protocol or determination number.")
    if decision is IrbDetermination.RELIED_ON_EXTERNAL_IRB and not _named(ethics.reviewing_irb):
        issues.append("Another institution's IRB reviewed this and its name is not recorded.")
    return issues


@python_check
def primary_keys_defined(intake: UseCaseIntake, today: date) -> list[str]:
    """Reads the loosely typed table and column rows, which have no contract fields."""
    use_case = intake.model_dump()
    missing = [
        table_name(table)
        for table in use_case["source_tables"]
        if not str(table.get("key_columns") or "").strip("[] ")
        and not any(
            as_bool(column.get("is_primary_key"), default=False)
            for column in columns_of(use_case, table)
        )
    ]
    return [f"No key is marked on: {', '.join(missing)}."] if missing else []


@python_check
def foreign_keys_documented(intake: UseCaseIntake, today: date) -> list[str]:
    """Reads the loosely typed column rows, and only when there are two tables or more."""
    use_case = intake.model_dump()
    if len(use_case["source_tables"]) < 2:
        return []
    linked = any(
        as_bool(column.get("is_foreign_key"), default=False)
        for column in use_case["source_columns"]
    )
    return [] if linked else ["There are several source tables and no join column is marked."]


@python_check
def source_files_documented(intake: UseCaseIntake, today: date) -> list[str]:
    """Two fields of each file are needed together; one issue per file, not per field."""
    return [
        f"{file.file_name} has no recorded supplier or received date."
        for file in intake.source_files
        if not (file.supplier and file.received_on)
    ]
