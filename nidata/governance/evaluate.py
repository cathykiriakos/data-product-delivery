"""Evaluate an intake against the promotion policy and return a gap report.

``evaluate`` is a pure function of the intake, the policy and a date. It reads
nothing else and writes nothing. The policy file decides each check's severity
and wording. This module decides only whether a check has something to report.

Import this module by name (``nidata.governance.evaluate``). The package root
does not import it, so the contracts can depend on the sensitivity types
without a cycle.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from datetime import date
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import yaml

from nidata.contracts.governance import (
    Answer,
    DeidentificationLevel,
    Gap,
    GapReport,
    Group,
    IrbDetermination,
    RequestorRole,
    Severity,
)
from nidata.contracts.intake import UseCaseIntake
from nidata.governance.classification import ColumnFlag, MaskStrategy, Sensitivity, flag_column
from nidata.pipeline.intake_rows import as_bool, columns_of, table_name

Check = Callable[[UseCaseIntake, date], list[str]]

# Names a policy file to use in place of the one shipped in this package.
POLICY_FILE_VARIABLE = "NIDATA_POLICY_FILE"

# A local part that names a team or a shared mailbox, not a person.
_GROUP_MAILBOX = re.compile(
    r"(^|[-_.])(team|office|admin|group|dept|department|list|help|info|support|data|noreply)"
    r"($|[-_.])"
)


@cache
def load_policy() -> dict[str, Any]:
    """The policy: the file named by ``NIDATA_POLICY_FILE``, or the one shipped here."""
    override = os.environ.get(POLICY_FILE_VARIABLE, "").strip()
    if override:
        return yaml.safe_load(Path(override).read_text(encoding="utf-8"))
    text = resources.files("nidata.governance").joinpath("policy.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(text)


def _intake_dict(intake: UseCaseIntake) -> dict[str, Any]:
    return intake.model_dump()


# --- checks that block promotion -------------------------------------------------


def owner_named(intake: UseCaseIntake, today: date) -> list[str]:
    owner = intake.governance.owner
    if owner is None:
        return ["Nobody is named as responsible for this project."]
    local_part = owner.email.split("@")[0].lower()
    if owner.is_group or _GROUP_MAILBOX.search(local_part):
        return [f"{owner.name!r} is a team or shared mailbox, not one person."]
    return []


def _flags(intake: UseCaseIntake) -> list[tuple[str, ColumnFlag]]:
    """Every flagged source column as (table name, flag)."""
    use_case = _intake_dict(intake)
    return [
        (table_name(table), flag)
        for table in use_case["source_tables"]
        for column in columns_of(use_case, table)
        if (flag := flag_column(column)) is not None
    ]


def _named(value: str | None) -> bool:
    return bool((value or "").strip())


def human_subjects_answered(intake: UseCaseIntake, today: date) -> list[str]:
    governance = intake.governance
    ethics = governance.ethics
    if ethics.human_subjects is Answer.UNSURE:
        return ["Whether this is human subjects research is marked unsure."]
    about_people = bool(governance.data_subjects) or bool(_flags(intake))
    if (
        ethics.human_subjects is Answer.NO
        and about_people
        and not _named(ethics.human_subjects_determined_by)
    ):
        return [
            "You answered no for data about people and did not record who told you so."
        ]
    return []


def irb_determination_recorded(intake: UseCaseIntake, today: date) -> list[str]:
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


def irb_current(intake: UseCaseIntake, today: date) -> list[str]:
    ethics = intake.governance.ethics
    if ethics.irb_determination is not IrbDetermination.APPROVED_WITH_EXPIRY:
        return []  # no other recorded decision carries an expiration date
    if ethics.irb_expiry is None:
        return ["The approval is recorded as having an expiration date and none is recorded."]
    if ethics.irb_expiry < today:
        expired = ethics.irb_expiry.isoformat()
        return [f"The IRB expiration date you recorded ({expired}) has passed."]
    return []


def agreements_current(intake: UseCaseIntake, today: date) -> list[str]:
    return [
        f"The end date you recorded for agreement {agreement.reference!r} "
        f"({agreement.expiry.isoformat()}) has passed."
        for agreement in intake.governance.agreements
        if agreement.expiry is not None and agreement.expiry < today
    ]


def education_records_answered(intake: UseCaseIntake, today: date) -> list[str]:
    governance = intake.governance
    if governance.contains_education_records is Answer.UNSURE:
        return ["Whether this data includes student education records is marked unsure."]
    if governance.contains_education_records is Answer.NO:
        return []
    issues = []
    if governance.education_records_basis is None:
        issues.append("The reason you may use these education records is not recorded.")
    if not _named(governance.education_records_confirmed_by):
        issues.append("Who confirmed that reason is not recorded.")
    return issues


def restricted_columns_decided(intake: UseCaseIntake, today: date) -> list[str]:
    actions = {MaskStrategy.REMOVE: "left out of the design"}
    return [
        f"{table}.{flag.column_name} looks restricted and has no recorded decision. "
        f"Until then it is {actions.get(flag.strategy, 'masked by default')}."
        + (f" {flag.problem}" if flag.problem else "")
        for table, flag in _flags(intake)
        if flag.sensitivity is Sensitivity.RESTRICTED and not flag.decided
    ]


_NEEDS_CONFIRMATION = (DeidentificationLevel.DEIDENTIFIED, DeidentificationLevel.LIMITED_DATA_SET)


def deidentification_confirmed(intake: UseCaseIntake, today: date) -> list[str]:
    governance = intake.governance
    level = governance.deidentification_level
    if level in _NEEDS_CONFIRMATION and not _named(governance.deidentification_determined_by):
        label = level.value.replace("_", " ")
        return [f"The data is recorded as {label} and nobody is named as having confirmed it."]
    return []


# --- advisory checks ----------------------------------------------------------------


def classification_recorded(intake: UseCaseIntake, today: date) -> list[str]:
    return [] if intake.governance.classification else ["No data classification is recorded."]


def education_record_names_checked(intake: UseCaseIntake, today: date) -> list[str]:
    if intake.governance.contains_education_records is not Answer.NO:
        return []
    suggested = sorted(
        f"{table}.{flag.column_name}"
        for table, flag in _flags(intake)
        if flag.code in {"EDUCATION_RECORD", "STUDENT_ID"}
    )
    if not suggested:
        return []
    shown = ", ".join(suggested[:5]) + (" and others" if len(suggested) > 5 else "")
    return [f"You answered no, but some column names look like student records ({shown})."]


def health_source_answered(intake: UseCaseIntake, today: date) -> list[str]:
    if intake.governance.from_covered_component is Answer.UNSURE:
        return ["Whether any data comes from a clinic or health plan unit is marked unsure."]
    return []


def column_decisions_complete(intake: UseCaseIntake, today: date) -> list[str]:
    return [
        f"{table}.{flag.column_name}: {flag.problem}"
        for table, flag in _flags(intake)
        if flag.problem and flag.sensitivity is not Sensitivity.RESTRICTED
    ]


def fellow_access_end_date(intake: UseCaseIntake, today: date) -> list[str]:
    requestor = intake.governance.requestor
    if (
        requestor is not None
        and requestor.role is RequestorRole.STUDENT_FELLOW
        and requestor.access_end_date is None
    ):
        return [f"{requestor.name} is a student fellow with no end date recorded."]
    return []


def primary_keys_defined(intake: UseCaseIntake, today: date) -> list[str]:
    use_case = _intake_dict(intake)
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


def foreign_keys_documented(intake: UseCaseIntake, today: date) -> list[str]:
    use_case = _intake_dict(intake)
    if len(use_case["source_tables"]) < 2:
        return []
    linked = any(
        as_bool(column.get("is_foreign_key"), default=False)
        for column in use_case["source_columns"]
    )
    return [] if linked else ["There are several source tables and no join column is marked."]


def quality_rule_present(intake: UseCaseIntake, today: date) -> list[str]:
    return [] if intake.data_quality_rules else ["No data quality rule is defined."]


def source_files_documented(intake: UseCaseIntake, today: date) -> list[str]:
    return [
        f"{file.file_name} has no recorded supplier or received date."
        for file in intake.source_files
        if not (file.supplier and file.received_on)
    ]


CHECKS: dict[str, Check] = {
    check.__name__: check
    for check in (
        owner_named,
        human_subjects_answered,
        irb_determination_recorded,
        irb_current,
        agreements_current,
        education_records_answered,
        restricted_columns_decided,
        deidentification_confirmed,
        classification_recorded,
        education_record_names_checked,
        health_source_answered,
        column_decisions_complete,
        fellow_access_end_date,
        primary_keys_defined,
        foreign_keys_documented,
        quality_rule_present,
        source_files_documented,
    )
}


def evaluate(
    intake: UseCaseIntake | dict[str, Any],
    today: date,
    policy: dict[str, Any] | None = None,
) -> GapReport:
    """The gaps an intake has against the policy on a given day.

    A raw dictionary is validated against the intake contract first, so an
    intake the contract rejects raises here and never gets a report.
    """
    if not isinstance(intake, UseCaseIntake):
        intake = UseCaseIntake.model_validate(intake)
    policy = policy or load_policy()

    gaps = [
        Gap(
            check=rule["id"],
            group=Group(rule["group"]),
            severity=Severity(rule["severity"]),
            title=rule["title"],
            issue=issue,
            guidance=" ".join(rule["guidance"].split()),
        )
        for rule in policy["checks"]
        for issue in CHECKS[rule["id"]](intake, today)
    ]
    return GapReport(
        use_case_id=intake.use_case_id,
        tier=intake.governance.tier,
        evaluated_on=today,
        policy_version=policy["version"],
        ready_for_promotion=not any(g.severity is Severity.BLOCKS_PROMOTION for g in gaps),
        gaps=gaps,
    )
