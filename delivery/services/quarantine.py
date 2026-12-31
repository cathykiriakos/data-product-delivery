"""Keep the quarantine records of stored use cases up to date.

The rules are in ``delivery.governance.quarantine``. This module loads, applies
and saves. Recording a decision on a quarantined column is an edit to the
intake, so it is in ``delivery.services.intake``.

A notice is a record of who should be told and what. Nothing here sends mail:
the notices are shown on the Quarantine screen, and ``as_csv`` gives the aging
view as a file that can be sent on.
"""

from __future__ import annotations

import csv
import io
from datetime import date

from delivery.contracts import OutstandingIssue, QuarantineItem, UseCaseIntake
from delivery.governance import quarantine as rules
from delivery.governance.profile import profile_for
from delivery.persistence.port import Repository, UseCaseNotFound


class QuarantineItemNotFound(LookupError):
    def __init__(self, item_id: str):
        super().__init__(f"quarantine record {item_id!r} was not found")


def sync(
    repository: Repository,
    intake: UseCaseIntake,
    today: date,
    appetite: str | None = None,
) -> list[QuarantineItem]:
    """Bring one use case's records up to date and return them all.

    Column decisions and the clock follow the use case's own profile under
    ``appetite`` (else the configured one), so a page refresh never closes a
    record that the next run would open.
    """
    before = repository.list_quarantine(intake.use_case_id)
    after = rules.reconcile(intake, before, today, profile=profile_for(intake, appetite))
    known = {item.item_id: item for item in before}
    changed = [item for item in after if known.get(item.item_id) != item]
    if changed:
        repository.save_quarantine(changed)
    return after


def refresh(
    repository: Repository | None, today: date, appetite: str | None = None
) -> list[QuarantineItem]:
    """Every record, after adding the notices that have come due. Open ones first."""
    if repository is None:
        return []
    open_use_cases = {item.use_case_id for item in repository.list_quarantine() if item.is_open}
    for use_case_id in sorted(open_use_cases):
        try:
            sync(repository, repository.load_use_case(use_case_id), today, appetite)
        except UseCaseNotFound:  # deleted between the two reads
            continue
    items = repository.list_quarantine()
    return sorted(items, key=lambda item: (not item.is_open, item.resolve_by, item.item_id))


def find(repository: Repository, use_case_id: str, item_id: str) -> QuarantineItem:
    for item in repository.list_quarantine(use_case_id):
        if item.item_id == item_id:
            return item
    raise QuarantineItemNotFound(item_id)


def acknowledge(
    repository: Repository, use_case_id: str, item_id: str, acknowledged_by: str, today: date
) -> QuarantineItem:
    """Record that a named person has seen an open record. Raises ``ValueError`` otherwise."""
    item = rules.acknowledge(find(repository, use_case_id, item_id), acknowledged_by, today)
    repository.save_quarantine([item])
    return item


def mark_applied(
    repository: Repository, intake: UseCaseIntake, run_id: str, appetite: str | None = None
) -> list[QuarantineItem]:
    """Note the run on each resolved record whose decision the run's intake held.

    ``intake`` is the snapshot the completed run used. A decision recorded while
    the run was going is left for the next run to claim. This closes the loop:
    the decision was recorded, and a run has now built the design with it.
    """
    applied = [
        QuarantineItem.model_validate({**item.model_dump(), "applied_in_run": run_id})
        for item in rules.applied_in(
            intake,
            repository.list_quarantine(intake.use_case_id),
            profile_for(intake, appetite),
        )
    ]
    if applied:
        repository.save_quarantine(applied)
    return applied


def _intake_or_none(repository: Repository, use_case_id: str) -> UseCaseIntake | None:
    try:
        return repository.load_use_case(use_case_id)
    except UseCaseNotFound:
        return None


def outstanding(
    repository: Repository | None,
    today: date,
    items: list[QuarantineItem] | None = None,
    *,
    use_case_id: str | None = None,
) -> list[OutstandingIssue]:
    """The aging view: every open record, the longest overdue and then the oldest first.

    Pass ``items`` when ``refresh`` has just been called, to skip a second one.
    Pass ``use_case_id`` to list one use case's records only.
    """
    records = refresh(repository, today) if items is None else items
    items = [
        item
        for item in records
        if item.is_open and (use_case_id is None or item.use_case_id == use_case_id)
    ]
    intakes = {
        use_case_id: _intake_or_none(repository, use_case_id)
        for use_case_id in {item.use_case_id for item in items}
    }
    issues = [rules.outstanding(item, intakes[item.use_case_id], today) for item in items]
    return sorted(issues, key=lambda issue: (-issue.days_overdue, -issue.days_open, issue.item_id))


def nudge(
    repository: Repository, use_case_id: str, item_id: str, nudged_by: str, today: date
) -> QuarantineItem:
    """Record a nudge from a named person. Raises ``ValueError`` when it is refused."""
    item = rules.nudge(
        find(repository, use_case_id, item_id),
        _intake_or_none(repository, use_case_id),
        nudged_by,
        today,
    )
    repository.save_quarantine([item])
    return item


def as_csv(issues: list[OutstandingIssue]) -> str:
    """The aging view as CSV text, one row per open record."""
    fields = list(OutstandingIssue.model_fields)
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for issue in issues:
        row = issue.model_dump(mode="json")
        row["escalated_to"] = "; ".join(row["escalated_to"])
        writer.writerow(row)
    return out.getvalue()
