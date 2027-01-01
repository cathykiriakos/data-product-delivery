"""Quarantine: what happens to a restricted column nobody has decided on.

The column is already left out of the design by ``flag_column``. The functions
here keep the record that goes with it. They are pure: each takes the intake,
the records so far and a date, and returns the records as they should now be.
Nothing here stops a run or a submission.

The periods, the roles and the escalation tree are set in ``policy.yaml`` under
``quarantine``. That section is validated against ``QuarantinePolicy``, and the
functions here read nothing else to decide who is told and when.
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import cache
from typing import Any

from delivery.contracts import UseCaseIntake
from delivery.contracts.quarantine import (
    EscalationStep,
    Notice,
    NoticeKind,
    OutstandingIssue,
    QuarantineItem,
    QuarantinePolicy,
    QuarantineStatus,
    Resolution,
    Trigger,
)
from delivery.contracts.risk_profile import RiskProfile
from delivery.governance.classification import (
    NOT_SENSITIVE,
    ColumnFlag,
    MaskStrategy,
    active_profile,
    flag_column,
    use_profile,
)
from delivery.governance.policy import load_policy
from delivery.pipeline.intake_rows import columns_of, table_name

Row = dict[str, Any]

_RESOLUTIONS = {
    MaskStrategy.REMOVE: Resolution.LEFT_OUT,
    MaskStrategy.KEEP: Resolution.KEPT_IN_CLEAR,
}


@cache
def _shipped_policy() -> QuarantinePolicy:
    return QuarantinePolicy.model_validate(load_policy()["quarantine"])


def quarantine_policy(
    policy: dict[str, Any] | None = None, profile: RiskProfile | None = None
) -> QuarantinePolicy:
    """The validated ``quarantine`` section of a policy, or of the one in use.

    The two periods come from the risk profile when one is given or active in
    this context; the roles and the escalation steps always come from the file.
    """
    if policy is None:
        rules = _shipped_policy()
    else:
        rules = QuarantinePolicy.model_validate(policy["quarantine"])
    profile = profile if profile is not None else active_profile()
    if profile is None:
        return rules
    return rules.model_copy(
        update={
            "acknowledge_within_days": profile.quarantine.acknowledge_within_days,
            "resolve_within_days": profile.quarantine.resolve_within_days,
        }
    )


def is_quarantined(flag: ColumnFlag | None) -> bool:
    """True for a column left out because nobody has decided what to do with it."""
    return flag is not None and not flag.decided and flag.strategy is MaskStrategy.REMOVE


def _columns(intake: UseCaseIntake) -> dict[tuple[str, str], Row]:
    """Every source column row by (table name, column name), lower-cased."""
    use_case = intake.model_dump(mode="json")
    return {
        (table_name(table), str(column.get("column_name") or "").strip().lower()): column
        for table in use_case["source_tables"]
        for column in columns_of(use_case, table)
    }


def item_id(use_case_id: str, table: str, column: str) -> str:
    return f"{use_case_id}:{table}.{column}"


def _named(person: Any) -> str:
    return f"{person.name} <{person.email}>" if person.email else person.name


def _recipients(intake: UseCaseIntake, roles: list[str], policy: QuarantinePolicy) -> list[str]:
    """The people behind the roles, in order, each once.

    A role filled from the intake is skipped when the intake names nobody for
    it. If every such role comes up empty, the requester stands in.
    """
    project, shared, asked = [], [], False
    for name in roles:
        role = policy.roles[name]
        if role.from_intake is not None:
            asked = True
            person = getattr(intake.governance, role.from_intake.value)
            project += [_named(person)] if person is not None else []
        else:
            shared += [_named(contact) for contact in role.contacts]
    if asked and not project and intake.governance.requestor is not None:
        project = [intake.governance.requestor.name]
    return list(dict.fromkeys([*project, *shared]))


def _step_notice(
    step: EscalationStep,
    item: QuarantineItem,
    intake: UseCaseIntake,
    today: date,
    policy: QuarantinePolicy,
) -> Notice:
    column = f"{item.label} in {item.use_case_id}"
    age = (today - item.opened_on).days
    messages = {
        Trigger.OPENED: (
            f"{column} is restricted and has no recorded decision, so it is left out of the "
            f"design. Acknowledge this by {item.acknowledge_by.isoformat()} and record a "
            f"decision by {item.resolve_by.isoformat()}."
            if age == 0
            else f"{column} has been quarantined for {age} days with no decision. "
            f"A decision is due by {item.resolve_by.isoformat()}."
        ),
        Trigger.ACKNOWLEDGEMENT_OVERDUE: (
            f"Nobody has acknowledged that {column} is quarantined. That was due on "
            f"{item.acknowledge_by.isoformat()}. The column stays out of the design."
        ),
        Trigger.RESOLUTION_OVERDUE: (
            f"{column} is still quarantined with no decision. That was due on "
            f"{item.resolve_by.isoformat()}. The column stays out of the design."
        ),
    }
    return Notice(
        kind=NoticeKind(step.trigger.value),
        sent_on=today,
        recipients=_recipients(intake, step.notify, policy),
        message=messages[step.trigger],
        step=step.name,
    )


def _applies(step: EscalationStep, item: QuarantineItem, today: date) -> bool:
    wait = timedelta(days=step.days_past)
    if step.trigger is Trigger.OPENED:
        return today >= item.opened_on + wait
    if step.trigger is Trigger.ACKNOWLEDGEMENT_OVERDUE:
        return item.status is QuarantineStatus.OPEN and today > item.acknowledge_by + wait
    return today > item.resolve_by + wait


def _current(item: QuarantineItem) -> list[Notice]:
    """The notices since the record was last opened."""
    return [notice for notice in item.notices if notice.sent_on >= item.opened_on]


def _with(item: QuarantineItem, **changes: Any) -> QuarantineItem:
    return QuarantineItem.model_validate({**item.model_dump(), **changes})


def _opened(
    intake: UseCaseIntake,
    table: str,
    flag: ColumnFlag,
    today: date,
    policy: QuarantinePolicy,
    earlier: QuarantineItem | None,
) -> QuarantineItem:
    reason = flag.problem or (
        "A government identifier with no recorded decision."
        if flag.code == "GOVERNMENT_ID"
        else "Marked restricted, with no recorded decision."
    )
    item = QuarantineItem(
        item_id=item_id(intake.use_case_id, table, flag.column_name),
        use_case_id=intake.use_case_id,
        table_name=table,
        column_name=flag.column_name,
        sensitivity_type=flag.code,
        reason=reason,
        opened_on=today,
        acknowledge_by=today + timedelta(days=policy.acknowledge_within_days),
        resolve_by=today + timedelta(days=policy.resolve_within_days),
        notices=list(earlier.notices) if earlier else [],
    )
    return _escalated(item, intake, today, policy, fresh=True)


def _resolved(
    item: QuarantineItem,
    row: Row | None,
    intake: UseCaseIntake,
    today: date,
    policy: QuarantinePolicy,
) -> QuarantineItem:
    """Close an item whose column is no longer quarantined, saying what was decided."""
    decided_by = str((row or {}).get("decision_by") or "").strip()
    reason = str((row or {}).get("decision_reason") or "").strip()
    flag = flag_column(row) if row else None
    if row is None:
        resolution, note = Resolution.REMOVED_FROM_SOURCE, "the column is no longer in the intake."
    elif flag is None:
        marked = str(row.get("sensitivity") or "").upper() == NOT_SENSITIVE
        resolution = Resolution.NOT_SENSITIVE
        note = "marked not sensitive." if marked else "the restricted mark was taken off."
    else:
        resolution = _RESOLUTIONS.get(flag.strategy, Resolution.MASKED)
        note = (
            f"decision recorded: {flag.strategy.value}."
            if flag.decided
            else f"no longer restricted. Default masking applies: {flag.strategy.value}."
        )
    if reason:
        note = f"{note} Reason: {reason}"
    closed = _with(
        item,
        status=QuarantineStatus.RESOLVED,
        resolution=resolution,
        resolved_by=decided_by,
        resolved_on=today,
        resolution_note=note,
        applied_in_run="",
    )
    told = list(dict.fromkeys(r for notice in _current(item) for r in notice.recipients))
    notice = Notice(
        kind=NoticeKind.RESOLVED,
        sent_on=today,
        recipients=told or _recipients(intake, policy.escalation[0].notify, policy),
        message=f"{item.label} in {item.use_case_id} is out of quarantine: {note}",
    )
    return _with(closed, notices=[*closed.notices, notice])


def _escalated(
    item: QuarantineItem,
    intake: UseCaseIntake,
    today: date,
    policy: QuarantinePolicy,
    fresh: bool = False,
) -> QuarantineItem:
    """Add the notice of each escalation step that now applies, once per opening."""
    sent = set() if fresh else {notice.step for notice in _current(item)}
    new = [
        _step_notice(step, item, intake, today, policy)
        for step in policy.escalation
        if step.name not in sent and _applies(step, item, today)
    ]
    return _with(item, notices=[*item.notices, *new]) if new else item


def reconcile(
    intake: UseCaseIntake,
    items: list[QuarantineItem],
    today: date,
    policy: dict[str, Any] | None = None,
    profile: RiskProfile | None = None,
) -> list[QuarantineItem]:
    """The quarantine records of one use case, brought up to date.

    A newly quarantined column gets a record. A record whose column now has a
    decision, or is gone, is resolved. A resolved record whose column is
    quarantined again is opened again, with new dates. An open record gets
    the notice of each escalation step that has come to apply.
    """
    profile = profile if profile is not None else active_profile()
    with use_profile(profile):
        return _reconcile(intake, items, today, quarantine_policy(policy, profile))


def _reconcile(
    intake: UseCaseIntake, items: list[QuarantineItem], today: date, rules: QuarantinePolicy
) -> list[QuarantineItem]:
    columns = _columns(intake)
    quarantined = {
        key: flag for key, row in columns.items() if is_quarantined(flag := flag_column(row))
    }
    known = {(item.table_name, item.column_name): item for item in items}

    result = []
    for key, item in known.items():
        if key in quarantined:
            if item.is_open:
                result.append(_escalated(item, intake, today, rules))
            else:
                result.append(_opened(intake, key[0], quarantined[key], today, rules, item))
        elif item.is_open:
            result.append(_resolved(item, columns.get(key), intake, today, rules))
        else:
            result.append(item)
    result += [
        _opened(intake, key[0], flag, today, rules, None)
        for key, flag in quarantined.items()
        if key not in known
    ]
    return sorted(result, key=lambda item: item.item_id)


def applied_in(
    intake: UseCaseIntake, items: list[QuarantineItem], profile: RiskProfile | None = None
) -> list[QuarantineItem]:
    """The resolved records not yet applied whose decision ``intake`` already holds.

    ``intake`` is the snapshot a run built its design from, and it must agree
    with the resolution. A record resolved because the column was removed needs
    the column to be gone from the snapshot. Any other resolution needs the
    column in the snapshot with a decision. A record resolved after the snapshot
    was taken, or for a column the snapshot never had, is left for a later run.
    """
    profile = profile if profile is not None else active_profile()
    with use_profile(profile):
        columns = _columns(intake)

        def held(item: QuarantineItem) -> bool:
            row = columns.get((item.table_name, item.column_name))
            if item.resolution is Resolution.REMOVED_FROM_SOURCE:
                return row is None
            return row is not None and not is_quarantined(flag_column(row))

        return [
            item
            for item in items
            if item.status is QuarantineStatus.RESOLVED and not item.applied_in_run and held(item)
        ]


def acknowledge(item: QuarantineItem, acknowledged_by: str, today: date) -> QuarantineItem:
    """Record that a named person has seen an open item. Raises ``ValueError`` otherwise."""
    name = acknowledged_by.strip()
    if not name:
        raise ValueError("Acknowledging a quarantined column needs a name.")
    if item.status is not QuarantineStatus.OPEN:
        raise ValueError(f"{item.label} is {item.status.value.lower()}, not open.")
    return _with(
        item, status=QuarantineStatus.ACKNOWLEDGED, acknowledged_by=name, acknowledged_on=today
    )


def overdue(item: QuarantineItem, today: date) -> str:
    """What is late about an open item today, or empty."""
    if not item.is_open:
        return ""
    if today > item.resolve_by:
        return f"A decision was due on {item.resolve_by.isoformat()}."
    if item.status is QuarantineStatus.OPEN and today > item.acknowledge_by:
        return f"Acknowledgement was due on {item.acknowledge_by.isoformat()}."
    return ""


def _responsible(intake: UseCaseIntake | None) -> str:
    governance = intake.governance if intake is not None else None
    people = [governance.owner, governance.backup_owner, governance.requestor] if governance else []
    return next((person.name for person in people if person is not None), "Nobody named")


def outstanding(
    item: QuarantineItem,
    intake: UseCaseIntake | None,
    today: date,
    policy: dict[str, Any] | None = None,
) -> OutstandingIssue:
    """The aging row for one open record: how old, how late, and who it waits on."""
    rules = quarantine_policy(policy)
    waiting_for_decision = item.status is QuarantineStatus.ACKNOWLEDGED
    due = item.resolve_by if waiting_for_decision else item.acknowledge_by
    notices = _current(item)
    steps = [notice for notice in notices if notice.step]
    nudges = [notice for notice in notices if notice.kind is NoticeKind.NUDGE]
    last_nudged = nudges[-1].sent_on if nudges else None
    return OutstandingIssue(
        item_id=item.item_id,
        use_case_id=item.use_case_id,
        use_case_name=intake.use_case_name if intake is not None else "",
        table_name=item.table_name,
        column_name=item.column_name,
        sensitivity_type=item.sensitivity_type,
        status=item.status,
        observed_on=item.opened_on,
        days_open=(today - item.opened_on).days,
        acknowledge_by=item.acknowledge_by,
        resolve_by=item.resolve_by,
        waiting_for="DECISION" if waiting_for_decision else "ACKNOWLEDGEMENT",
        waiting_on=item.acknowledged_by if waiting_for_decision else _responsible(intake),
        days_overdue=max((today - due).days, 0),
        escalation_step=steps[-1].step if steps else "",
        escalated_to=steps[-1].recipients if steps else [],
        last_notice_on=notices[-1].sent_on if notices else None,
        nudges=len(nudges),
        last_nudged_on=last_nudged,
        next_nudge_on=(
            last_nudged + timedelta(days=rules.nudge_wait_days) if last_nudged else today
        ),
    )


def nudge(
    item: QuarantineItem,
    intake: UseCaseIntake | None,
    nudged_by: str,
    today: date,
    policy: dict[str, Any] | None = None,
) -> QuarantineItem:
    """Record that a named person asked whoever the record waits on to act.

    The nudge goes to that person and to everyone the latest escalation step
    told. Raises ``ValueError`` with no name, on a resolved record, or sooner
    than ``nudge_wait_days`` after the last nudge.
    """
    name = nudged_by.strip()
    if not name:
        raise ValueError("A nudge needs the name of the person sending it.")
    if not item.is_open:
        raise ValueError(f"{item.label} is resolved, so there is nobody to nudge.")
    issue = outstanding(item, intake, today, policy)
    if today < issue.next_nudge_on:
        raise ValueError(
            f"{item.label} was nudged on {issue.last_nudged_on.isoformat()}. "
            f"The next nudge can go on {issue.next_nudge_on.isoformat()}."
        )
    wanted = "a decision" if issue.waiting_for == "DECISION" else "an acknowledgement"
    notice = Notice(
        kind=NoticeKind.NUDGE,
        sent_on=today,
        recipients=list(dict.fromkeys([issue.waiting_on, *issue.escalated_to])),
        message=(
            f"{name} is asking {issue.waiting_on} for {wanted} on {item.label} in "
            f"{item.use_case_id}. It has been quarantined for {issue.days_open} days."
        ),
        sent_by=name,
    )
    return _with(item, notices=[*item.notices, notice])
