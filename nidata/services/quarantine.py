"""Keep the quarantine records of stored use cases up to date.

The rules are in ``nidata.governance.quarantine``. This module loads, applies
and saves. Recording a decision on a quarantined column is an edit to the
intake, so it is in ``nidata.services.intake``.

A notice is a record of who should be told and what. Nothing here sends mail:
the notices are shown on the Quarantine screen.
"""

from __future__ import annotations

from datetime import date

from nidata.contracts import QuarantineItem, UseCaseIntake
from nidata.contracts.quarantine import QuarantineStatus
from nidata.governance import quarantine as rules
from nidata.persistence.port import Repository, UseCaseNotFound


class QuarantineItemNotFound(LookupError):
    def __init__(self, item_id: str):
        super().__init__(f"quarantine record {item_id!r} was not found")


def sync(repository: Repository, intake: UseCaseIntake, today: date) -> list[QuarantineItem]:
    """Bring one use case's records up to date and return them all."""
    before = repository.list_quarantine(intake.use_case_id)
    after = rules.reconcile(intake, before, today)
    known = {item.item_id: item for item in before}
    changed = [item for item in after if known.get(item.item_id) != item]
    if changed:
        repository.save_quarantine(changed)
    return after


def refresh(repository: Repository | None, today: date) -> list[QuarantineItem]:
    """Every record, after adding the notices that have come due. Open ones first."""
    if repository is None:
        return []
    open_use_cases = {item.use_case_id for item in repository.list_quarantine() if item.is_open}
    for use_case_id in sorted(open_use_cases):
        try:
            sync(repository, repository.load_use_case(use_case_id), today)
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


def mark_applied(repository: Repository, use_case_id: str, run_id: str) -> list[QuarantineItem]:
    """Note the run on each resolved record that no completed run has used yet.

    This closes the loop: the decision was recorded, and a run has now built
    the design with it.
    """
    applied = [
        QuarantineItem.model_validate({**item.model_dump(), "applied_in_run": run_id})
        for item in repository.list_quarantine(use_case_id)
        if item.status is QuarantineStatus.RESOLVED and not item.applied_in_run
    ]
    if applied:
        repository.save_quarantine(applied)
    return applied
