# Databricks notebook source
# MAGIC %md
# MAGIC # 03. Run the delivery pipeline on a stored use case
# MAGIC
# MAGIC Loads the intake from Unity Catalog, runs the seven agents, validates the artifacts
# MAGIC and writes them to a volume. The run is recorded in the `run` table with its artifacts,
# MAGIC sensitive columns and lineage. This is the same loop the web app and the CLI run.
# MAGIC
# MAGIC The DDL is rendered in the Databricks dialect (`USING DELTA`, names qualified with the
# MAGIC catalog) and parsed before it is written. Nothing is executed against your data: the
# MAGIC artifacts are files for a person to review.

# COMMAND ----------

dbutils.widgets.text("catalog", "delivery_dev", "Unity Catalog")
dbutils.widgets.text("use_case_id", "UC-STU-2026-001", "Use case id")
dbutils.widgets.text("output_dir", "", "Output folder (blank: /Volumes/<catalog>/delivery/artifacts)")
dbutils.widgets.text("repo_root", "", "Repo root (blank: derive from this notebook's path)")

# COMMAND ----------

# MAGIC %pip install pydantic==2.14.4 sqlglot==30.41.0 Jinja2==3.1.6 PyYAML==6.0.5 openpyxl==3.1.5 --quiet

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

import os
import sys


def repo_root() -> str:
    chosen = dbutils.widgets.get("repo_root").strip()
    if chosen:
        return chosen
    notebook = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
    root = os.path.dirname(os.path.dirname(os.path.dirname(notebook)))
    return root if root.startswith("/Workspace") else "/Workspace" + root


ROOT = repo_root()
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# COMMAND ----------

import html
from datetime import date
from pathlib import Path

from delivery.governance.evaluate import evaluate
from delivery.persistence.unity_catalog import UnityCatalogRepository, spark_connection
from delivery.pipeline.events import AgentFinished, AgentStarted, ArtifactsWritten, PipelineFinished
from delivery.services.runs import run_stored

CATALOG = dbutils.widgets.get("catalog").strip()
USE_CASE_ID = dbutils.widgets.get("use_case_id").strip()
repository = UnityCatalogRepository(spark_connection(spark), CATALOG)
OUTPUT_DIR = dbutils.widgets.get("output_dir").strip() or repository.volume_path()

# The artifact layer qualifies generated table names with this catalog.
config = {"database": {"catalog": CATALOG}}

result = None
for event in run_stored(repository, USE_CASE_ID, "databricks", OUTPUT_DIR, config):
    if isinstance(event, AgentStarted):
        print(f"[{event.index}/7] {event.display} ...")
    elif isinstance(event, AgentFinished):
        for warning in event.warnings:
            print(f"      warning: {warning}")
    elif isinstance(event, ArtifactsWritten):
        print("Artifacts written:")
        for name, path in sorted(event.manifest.items()):
            print(f"  {name}: {path}")
    elif isinstance(event, PipelineFinished):
        result = event.result

print(f"\nStatus: {result.status}")
for error in result.state.errors:
    print(f"Error: {error}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Governance gaps
# MAGIC
# MAGIC Advisory in Sandbox. Blocking gaps stop promotion to Managed, nothing else.

# COMMAND ----------

report = evaluate(repository.load_use_case(USE_CASE_ID), date.today())
print("No blocking gaps recorded" if report.ready_for_promotion else "Blocking gaps recorded")
for gap in report.gaps:
    print(f"- [{gap.severity.value}] {gap.title}: {gap.issue}")

# COMMAND ----------

summary = Path(OUTPUT_DIR, USE_CASE_ID, "delivery_summary.md")
if summary.exists():
    # The summary holds project text as typed, so it is escaped before it becomes HTML.
    text = html.escape(summary.read_text(encoding="utf-8"))
    displayHTML("<pre style='white-space: pre-wrap'>" + text + "</pre>")
