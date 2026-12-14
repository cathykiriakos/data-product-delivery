"""
NiData Feedback Loop / Miss Analysis
=====================================

Implements a "Miss Analysis" mechanism for the multi-agent delivery workflow.
When an agent fails validation or a user provides feedback, the system:
1. Logs the miss to a feedback-loop metadata table
2. Categorises the miss (gap type, agent, severity)
3. Provides structured improvement signals for future iterations

Records go to a store: a repository when there is a database, files when there is not.

The clock and the identifier source are injected so a run is repeatable.
Moved from docker/app/feedback_loop.py in slice U3.
"""

import json
import logging
import os
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any

logger = logging.getLogger(__name__)


class MissCategory(StrEnum):
    """Categories of misses detected by the feedback loop."""
    VALIDATION_FAILURE = "VALIDATION_FAILURE"
    INCOMPLETE_REQUIREMENT = "INCOMPLETE_REQUIREMENT"
    ARCHITECTURE_GAP = "ARCHITECTURE_GAP"
    MODELING_DEFICIENCY = "MODELING_DEFICIENCY"
    PII_MISS = "PII_MISS"
    DQ_RULE_GAP = "DQ_RULE_GAP"
    TEST_COVERAGE_GAP = "TEST_COVERAGE_GAP"
    USER_FEEDBACK = "USER_FEEDBACK"
    ALIGNMENT_MISS = "ALIGNMENT_MISS"
    SDLC_GAP = "SDLC_GAP"


class MissSeverity(StrEnum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


@dataclass
class MissRecord:
    """A single miss/feedback record."""
    miss_id: str
    workflow_id: str
    use_case_id: str
    agent_name: str
    category: str
    severity: str
    description: str
    expected_outcome: str
    actual_outcome: str
    root_cause: str = ""
    remediation: str = ""
    user_feedback: str = ""
    created_at: str = ""
    resolved: bool = False
    resolved_at: str | None = None
    resolution_notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


class FeedbackLoop:
    """
    Central feedback-loop controller.

    Records, queries, and summarises miss events across the multi-agent pipeline.
    """

    def __init__(
        self,
        config: dict[str, Any],
        platform: str = "generic",
        *,
        clock: Callable[[], datetime] = datetime.now,
        new_id: Callable[[], str] | None = None,
        storage_dir: str | None = None,
        store: Any = None,
    ):
        """``store`` is anything with ``save_feedback`` and ``load_feedback``.

        A repository is one. Without a store, feedback goes to files under
        ``storage_dir``.
        """
        self.config = config
        self.platform = platform
        self.records: list[MissRecord] = []
        self._clock = clock
        self._new_id = new_id or (lambda: uuid.uuid4().hex)
        self.store = store or FileFeedbackStore(storage_dir)

    # -------------------------------------------------------------------------
    # Record misses
    # -------------------------------------------------------------------------

    def record_miss(
        self,
        workflow_id: str,
        use_case_id: str,
        agent_name: str,
        category: str,
        severity: str,
        description: str,
        expected_outcome: str,
        actual_outcome: str,
        root_cause: str = "",
        remediation: str = "",
        user_feedback: str = "",
    ) -> MissRecord:
        """Record a new miss event."""
        record = MissRecord(
            miss_id=f"MISS_{self._new_id().replace('-', '')[-12:].upper()}",
            workflow_id=workflow_id,
            use_case_id=use_case_id,
            agent_name=agent_name,
            category=category,
            severity=severity,
            description=description,
            expected_outcome=expected_outcome,
            actual_outcome=actual_outcome,
            root_cause=root_cause,
            remediation=remediation,
            user_feedback=user_feedback,
            created_at=self._clock().isoformat(),
        )
        self.records.append(record)
        self._persist_record(record)
        logger.info(f"Miss recorded: {record.miss_id} [{severity}] {description[:80]}")
        return record

    def record_validation_failure(
        self,
        workflow_id: str,
        use_case_id: str,
        agent_name: str,
        validation_rule: str,
        expected: str,
        actual: str,
    ) -> MissRecord:
        """Convenience: record a validation failure miss."""
        return self.record_miss(
            workflow_id=workflow_id,
            use_case_id=use_case_id,
            agent_name=agent_name,
            category=MissCategory.VALIDATION_FAILURE.value,
            severity=MissSeverity.HIGH.value,
            description=f"Validation failed: {validation_rule}",
            expected_outcome=expected,
            actual_outcome=actual,
            root_cause=f"Agent {agent_name} output did not satisfy rule: {validation_rule}",
            remediation=f"Re-run {agent_name} with corrected context",
        )

    def record_user_feedback(
        self,
        workflow_id: str,
        use_case_id: str,
        agent_name: str,
        feedback_text: str,
        severity: str = "MEDIUM",
    ) -> MissRecord:
        """Convenience: record user-provided feedback."""
        return self.record_miss(
            workflow_id=workflow_id,
            use_case_id=use_case_id,
            agent_name=agent_name,
            category=MissCategory.USER_FEEDBACK.value,
            severity=severity,
            description=f"User feedback for {agent_name}",
            expected_outcome="User-defined correction",
            actual_outcome="Agent output did not meet user expectations",
            user_feedback=feedback_text,
        )

    # -------------------------------------------------------------------------
    # Resolution
    # -------------------------------------------------------------------------

    def resolve_miss(self, miss_id: str, resolution_notes: str) -> bool:
        """Mark a miss as resolved."""
        for rec in self.records:
            if rec.miss_id == miss_id:
                rec.resolved = True
                rec.resolved_at = self._clock().isoformat()
                rec.resolution_notes = resolution_notes
                self._persist_record(rec)
                logger.info(f"Miss resolved: {miss_id}")
                return True
        return False

    # -------------------------------------------------------------------------
    # Querying
    # -------------------------------------------------------------------------

    def get_misses_by_use_case(self, use_case_id: str) -> list[MissRecord]:
        return [r for r in self.records if r.use_case_id == use_case_id]

    def get_misses_by_agent(self, agent_name: str) -> list[MissRecord]:
        return [r for r in self.records if r.agent_name == agent_name]

    def get_unresolved_misses(self) -> list[MissRecord]:
        return [r for r in self.records if not r.resolved]

    def get_miss_summary(self, use_case_id: str | None = None) -> dict[str, Any]:
        """Generate a summary of all misses, optionally filtered by use case."""
        subset = self.records
        if use_case_id:
            subset = [r for r in subset if r.use_case_id == use_case_id]

        by_category: dict[str, int] = {}
        by_agent: dict[str, int] = {}
        by_severity: dict[str, int] = {}
        unresolved = 0

        for r in subset:
            by_category[r.category] = by_category.get(r.category, 0) + 1
            by_agent[r.agent_name] = by_agent.get(r.agent_name, 0) + 1
            by_severity[r.severity] = by_severity.get(r.severity, 0) + 1
            if not r.resolved:
                unresolved += 1

        return {
            "total_misses": len(subset),
            "unresolved": unresolved,
            "resolved": len(subset) - unresolved,
            "by_category": by_category,
            "by_agent": by_agent,
            "by_severity": by_severity,
        }

    # -------------------------------------------------------------------------
    # Agent context injection
    # -------------------------------------------------------------------------

    def get_improvement_context(self, agent_name: str, use_case_id: str) -> dict[str, Any]:
        """
        Build an improvement context for an agent based on historical misses.

        This is injected into agent prompts to help them avoid repeated mistakes.
        """
        agent_misses = [
            r for r in self.records
            if r.agent_name == agent_name and r.use_case_id == use_case_id
        ]
        historical_misses = [
            r for r in self.records
            if r.agent_name == agent_name and r.use_case_id != use_case_id
        ]

        return {
            "prior_misses_this_use_case": [r.to_dict() for r in agent_misses],
            "historical_patterns": self._extract_patterns(historical_misses),
            "avoid_list": [r.description for r in agent_misses if not r.resolved],
            "total_historical_misses": len(historical_misses),
        }

    def _extract_patterns(self, misses: list[MissRecord]) -> list[str]:
        """Extract recurring patterns from historical misses."""
        patterns: list[str] = []
        category_counts: dict[str, int] = {}
        for m in misses:
            category_counts[m.category] = category_counts.get(m.category, 0) + 1

        for cat, count in sorted(category_counts.items(), key=lambda x: -x[1]):
            if count >= 2:
                patterns.append(f"Recurring {cat}: {count} occurrences - review {cat.lower().replace('_', ' ')} handling")
        return patterns

    # -------------------------------------------------------------------------
    # Persistence
    # -------------------------------------------------------------------------

    def _persist_record(self, record: MissRecord):
        """Hand a miss record to the store."""
        self.store.save_feedback(record.to_dict())

    def load(self, use_case_id: str):
        """Load the misses already stored for a use case."""
        known = {r.miss_id for r in self.records}
        for data in self.store.load_feedback(use_case_id):
            if data["miss_id"] not in known:
                known.add(data["miss_id"])
                self.records.append(MissRecord(**data))


class FileFeedbackStore:
    """Feedback as one JSON Lines file per use case. Used when there is no database.

    A record saved twice, as when a miss is resolved, appears twice in the file,
    and the later line wins when the file is read.
    """

    def __init__(self, storage_dir: str | None = None):
        self.storage_dir = storage_dir or os.path.join("output", "_feedback_loop")

    def _path(self, use_case_id: str) -> str:
        return os.path.join(self.storage_dir, f"misses_{use_case_id}.jsonl")

    def save_feedback(self, record: dict[str, Any]) -> None:
        os.makedirs(self.storage_dir, exist_ok=True)
        with open(self._path(record["use_case_id"]), "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")

    def load_feedback(self, use_case_id: str) -> list[dict[str, Any]]:
        path = self._path(use_case_id)
        if not os.path.exists(path):
            return []
        latest: dict[str, dict[str, Any]] = {}
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    data = json.loads(line)
                    latest[data["miss_id"]] = data
        return list(latest.values())
