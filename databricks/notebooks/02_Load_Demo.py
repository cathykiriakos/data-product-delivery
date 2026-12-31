# Databricks notebook source
# MAGIC %md
# MAGIC # 02. Load the student retention demo
# MAGIC
# MAGIC Builds the demo intake the way the wizard would: the four extracts under
# MAGIC `tests/fixtures/student_retention/extracts/` are profiled, and `demo.yaml` adds what a
# MAGIC person would type. The intake is submitted to the repository as a Sandbox use case.
# MAGIC
# MAGIC The enrollment extract has a Social Security number column with no recorded decision,
# MAGIC so submitting the demo opens one quarantine record on purpose. Run `01_Setup_Schema` first.

# COMMAND ----------

dbutils.widgets.text("catalog", "delivery_dev", "Unity Catalog")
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

from datetime import date

from delivery.demo import build_draft
from delivery.persistence.unity_catalog import UnityCatalogRepository, spark_connection
from delivery.services import intake as intake_service

CATALOG = dbutils.widgets.get("catalog").strip()
repository = UnityCatalogRepository(spark_connection(spark), CATALOG)

submission = intake_service.submit(
    repository, build_draft(f"{ROOT}/tests/fixtures/student_retention"), date.today()
)
print(f"Stored {submission.intake.use_case_id} in tier {submission.intake.governance.tier.value}")
for item in submission.quarantine:
    print(f"Quarantined: {item.label}, decide by {item.resolve_by.isoformat()}")

# COMMAND ----------

for summary in repository.list_use_cases():
    print(
        f"{summary.use_case_id}  {summary.use_case_name}  {summary.tier}  "
        f"{summary.owner_name or '-'}  {summary.submitted_on or '-'}"
    )
