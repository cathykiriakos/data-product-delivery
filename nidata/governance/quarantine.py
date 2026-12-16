"""Quarantine: what happens to a restricted column nobody has decided on.

The column is already left out of the design by ``flag_column``. The functions
here keep the record that goes with it. They are pure: each takes the intake,
the records so far and a date, and returns the records as they should now be.
Nothing here stops a run or a submission.

The two periods are set in ``policy.yaml`` under ``quarantine``.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from nidata.contracts import UseCaseIntake
from nidata.contracts.quarantine import (
    Notice,
    NoticeKind,
    QuarantineItem,
    QuarantineStatus,
    Resolution,
)
from nidata.governance.classification import NOT_SENSITIVE, ColumnFlag, MaskStrategy, flag_column
from nidata.governance.evaluate import load_policy
from nidata.pipeline.intake_rows import columns_of, table_name

Row = dict[str, Any]

_RESOLUTIONS = {
    MaskStrategy.REMOVE: Resolution.LEFT_OUT,
    MaskStrategy.KEEP: Resolution.KEPT_IN_CLEAR,
}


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


def _recipients(intake: UseCaseIntake, escalate: bool) -> list[str]:
    """Who a notice is addressed to: the responsible person, then the backup."""
    governance = intake.governance
    people = [governance.owner, governance.backup_owner if escalate else None]
    named = [f"{p.name} <{p.email}>" if p.email else p.name for p in people if p is not None]
    if not named and governance.requestor is not None:
        named = [governance.requestor.name]
    return named


def _notice(kind: NoticeKind, item: QuarantineItem, intake: UseCaseIntake, today: date) -> Notice:
    column = f"{item.label} in {item.use_case_id}"
    messages = {
        NoticeKind.OPENED: (
            f"{column} is restricted and has no recorded decision, so it is left out of the "
            f"design. Acknowledge this by {item.acknowledge_by.isoformat()} and record a "
            f"decision by {item.resolve_by.isoformat()}."
        ),
        NoticeKind.ACKNOWLEDGEMENT_OVERDUE: (
            f"Nobody has acknowledged that {column} is quarantined. That was due on "
            f"{item.acknowledge_by.isoformat()}. The column stays out of the design."
        ),
        NoticeKind.RESOLUTION_OVERDUE: (
            f"{column} is still quarantined with no decision. That was due on "
            f"{item.resolve_by.isoformat()}. The column stays out of the design."
        ),
        NoticeKind.RESOLVED: f"{column} is out of quarantine: {item.resolution_note}",
    }
    escalate = kind in (NoticeKind.ACKNOWLEDGEMENT_OVERDUE, NoticeKind.RESOLUTION_OVERDUE)
    return Notice(
        kind=kind,
        sent_on=today,
        recipients=_recipients(intake, escalate),
        message=messages[kind],
    )


def _with(item: QuarantineItem, **changes: Any) -> QuarantineItem:
    return QuarantineItem.model_validate({**item.model_dump(), **changes})


def _opened(
    intake: UseCaseIntake,
    table: str,
    flag: ColumnFlag,
    today: date,
    periods: dict[str, int],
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
        acknowledge_by=today + timedelta(days=periods["acknowledge_within_days"]),
        resolve_by=today + timedelta(days=periods["resolve_within_days"]),
        notices=list(earlier.notices) if earlier else [],
    )
    return _with(item, notices=[*item.notices, _notice(NoticeKind.OPENED, item, intake, today)])


def _resolved(
    item: QuarantineItem, row: Row | None, intake: UseCaseIntake, today: date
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
    return _with(
        closed, notices=[*closed.notices, _notice(NoticeKind.RESOLVED, closed, intake, today)]
    )


def _reminded(item: QuarantineItem, intake: UseCaseIntake, today: date) -> QuarantineItem:
    """Add each overdue notice once per time the item was opened."""
    sent = {notice.kind for notice in item.notices if notice.sent_on >= item.opened_on}
    due = []
    if item.status is QuarantineStatus.OPEN and today > item.acknowledge_by:
        due.append(NoticeKind.ACKNOWLEDGEMENT_OVERDUE)
    if today > item.resolve_by:
        due.append(NoticeKind.RESOLUTION_OVERDUE)
    new = [_notice(kind, item, intake, today) for kind in due if kind not in sent]
    return _with(item, notices=[*item.notices, *new]) if new else item


def reconcile(
    intake: UseCaseIntake,
    items: list[QuarantineItem],
    today: date,
    policy: dict[str, Any] | None = None,
) -> list[QuarantineItem]:
    """The quarantine records of one use case, brought up to date.

    A newly quarantined column gets a record. A record whose column now has a
    decision, or is gone, is resolved. A resolved record whose column is
    quarantined again is opened again, with new dates. An open record past a
    date gets the notice for it.
    """
    periods = (policy or load_policy())["quarantine"]
    columns = _columns(intake)
    quarantined = {
        key: flag for key, row in columns.items() if is_quarantined(flag := flag_column(row))
    }
    known = {(item.table_name, item.column_name): item for item in items}

    result = []
    for key, item in known.items():
        if key in quarantined:
            if item.is_open:
                result.append(_reminded(item, intake, today))
            else:
                result.append(_opened(intake, key[0], quarantined[key], today, periods, item))
        elif item.is_open:
            result.append(_resolved(item, columns.get(key), intake, today))
        else:
            result.append(item)
    result += [
        _opened(intake, key[0], flag, today, periods, None)
        for key, flag in quarantined.items()
        if key not in known
    ]
    return sorted(result, key=lambda item: item.item_id)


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
