"""An in-memory repository.

It keeps the same promises as the database adapters, and the same contract
tests run against it. Use it in tests and for a run with no database.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from datetime import datetime
from typing import Any

from delivery.contracts import QuarantineItem, UseCaseIntake
from delivery.persistence.port import (
    ReferenceValue,
    RunSnapshot,
    UseCaseNotFound,
    UseCaseSummary,
)


class InMemoryRepository:
    def __init__(self, clock: Callable[[], datetime] = datetime.now):
        self._clock = clock
        self._reset()

    def _reset(self) -> None:
        self._intakes: dict[str, str] = {}  # stored as JSON, as a database would
        self._updated: dict[str, str] = {}
        self._runs: dict[str, RunSnapshot] = {}
        self._feedback: dict[str, dict[str, Any]] = {}
        self._quarantine: dict[str, str] = {}  # stored as JSON
        self._reference: dict[str, list[ReferenceValue]] = {}

    # --- schema ------------------------------------------------------------
    def apply_schema(self, recreate: bool = False) -> None:
        if recreate:
            self._reset()

    # --- use cases ---------------------------------------------------------
    def save_use_case(self, intake: UseCaseIntake) -> None:
        self._intakes[intake.use_case_id] = intake.model_dump_json()
        self._updated[intake.use_case_id] = self._clock().isoformat()

    def load_use_case(self, use_case_id: str) -> UseCaseIntake:
        if use_case_id not in self._intakes:
            raise UseCaseNotFound(use_case_id)
        return UseCaseIntake.model_validate_json(self._intakes[use_case_id])

    def list_use_cases(self) -> list[UseCaseSummary]:
        summaries = []
        for use_case_id in self._intakes:
            intake = self.load_use_case(use_case_id)
            governance = intake.governance
            summaries.append(
                UseCaseSummary(
                    use_case_id=use_case_id,
                    use_case_name=intake.use_case_name,
                    tier=governance.tier.value,
                    owner_name=governance.owner.name if governance.owner else None,
                    classification=(
                        governance.classification.value if governance.classification else None
                    ),
                    submitted_on=governance.submitted_on,
                    expires_on=governance.earliest_expiry(),
                    updated_at=self._updated[use_case_id],
                )
            )
        return sorted(summaries, key=lambda s: (s.updated_at, s.use_case_id), reverse=True)

    def delete_use_case(self, use_case_id: str) -> None:
        self._intakes.pop(use_case_id, None)
        self._updated.pop(use_case_id, None)
        self._runs = {k: r for k, r in self._runs.items() if r.use_case_id != use_case_id}
        self._feedback = {
            k: f for k, f in self._feedback.items() if f.get("use_case_id") != use_case_id
        }
        prefix = f"{use_case_id}:"
        self._quarantine = {k: i for k, i in self._quarantine.items() if not k.startswith(prefix)}

    # --- runs ----------------------------------------------------------------
    def save_run(self, run: RunSnapshot) -> None:
        self._runs[run.run_id] = run

    def list_runs(self, use_case_id: str) -> list[RunSnapshot]:
        runs = [run for run in self._runs.values() if run.use_case_id == use_case_id]
        return sorted(runs, key=lambda r: (r.started_at, r.run_id), reverse=True)

    # --- feedback ------------------------------------------------------------
    def save_feedback(self, record: dict[str, Any]) -> None:
        self._feedback[record["miss_id"]] = copy.deepcopy(record)

    def load_feedback(self, use_case_id: str) -> list[dict[str, Any]]:
        records = [r for r in self._feedback.values() if r["use_case_id"] == use_case_id]
        records.sort(key=lambda r: (r.get("created_at") or "", r["miss_id"]))
        return copy.deepcopy(records)

    # --- quarantine ------------------------------------------------------------
    def save_quarantine(self, items: list[QuarantineItem]) -> None:
        for item in items:
            self._quarantine[item.item_id] = item.model_dump_json()

    def list_quarantine(self, use_case_id: str | None = None) -> list[QuarantineItem]:
        items = [QuarantineItem.model_validate_json(text) for text in self._quarantine.values()]
        if use_case_id is not None:
            items = [item for item in items if item.use_case_id == use_case_id]
        return sorted(items, key=lambda item: (item.resolve_by, item.item_id))

    # --- reference lists -------------------------------------------------------
    def replace_reference_list(self, list_name: str, values: list[ReferenceValue]) -> None:
        self._reference[list_name] = list(values)

    def list_reference(self, list_name: str) -> list[ReferenceValue]:
        values = self._reference.get(list_name, [])
        return sorted(values, key=lambda v: (v.sort_order, v.label))
