"""Characterization tests for generated artifacts.

The passing tests pin current behavior. The strict expected failures pin known
defects in the generated SQL. Slice U4 (validated artifact generation) fixes
them, and each one then has to be turned into a normal passing test: a strict
xfail that starts passing fails the suite on purpose.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from multi_agent_delivery import MultiAgentDeliveryOrchestrator


@pytest.fixture(autouse=True)
def _offline(monkeypatch, in_tmp_cwd):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


def _artifacts(use_case: dict, platform: str) -> dict[str, str]:
    orchestrator = MultiAgentDeliveryOrchestrator(config={}, platform=platform, output_dir="out")
    results = orchestrator.execute(use_case["use_case_id"], use_case)
    return {
        f["filename"]: Path(f["path"]).read_text(encoding="utf-8")
        for f in results["artifacts"]["files"]
    }


def _statements(sql: str) -> list[str]:
    without_comments = re.sub(r"--[^\n]*", "", sql)
    return [s.strip() for s in without_comments.split(";") if s.strip()]


def test_databricks_ddl_uses_delta(full_use_case):
    ddl = _artifacts(full_use_case, "databricks")["ddl_complete.sql"]

    assert "USING DELTA" in ddl


def test_lineage_metadata_is_valid_json(full_use_case):
    lineage = _artifacts(full_use_case, "postgresql")["lineage_metadata.json"]

    assert isinstance(json.loads(lineage), dict)


def test_generated_test_suite_compiles_and_needs_spark(full_use_case):
    suite = _artifacts(full_use_case, "postgresql")["test_suite.py"]

    compile(suite, "test_suite.py", "exec")
    # Known gap: generated tests run only on Spark, even for PostgreSQL.
    assert "spark_session" in suite


def test_minimal_use_case_writes_all_artifacts(minimal_use_case):
    artifacts = _artifacts(minimal_use_case, "postgresql")

    assert len(artifacts) == 5


@pytest.mark.xfail(strict=True, reason="U4: PostgreSQL DDL is emitted with the Spark STRING type")
def test_postgres_ddl_has_no_string_type(full_use_case):
    ddl = _artifacts(full_use_case, "postgresql")["ddl_complete.sql"]

    assert not re.search(r"\bSTRING\b", ddl)


@pytest.mark.xfail(strict=True, reason="U4: semantic views put JOIN before FROM")
def test_views_put_from_before_join(full_use_case):
    ddl = _artifacts(full_use_case, "postgresql")["ddl_complete.sql"]

    views = [s for s in _statements(ddl) if re.search(r"\bJOIN\b", s)]
    assert views, "expected at least one view with a JOIN"
    for view in views:
        assert view.index("FROM") < view.index("JOIN")
