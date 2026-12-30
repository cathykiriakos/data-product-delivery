# Databricks notebook source
# MAGIC %md
# MAGIC # 01. Set up the platform schema
# MAGIC
# MAGIC Creates the platform's own tables in Unity Catalog from the table manifest in
# MAGIC `delivery/persistence/manifest.yaml`, the same manifest that renders the PostgreSQL
# MAGIC schema. It creates what is missing and never alters or drops a table unless you
# MAGIC choose **recreate**, which drops the `delivery` schema and everything stored in it.
# MAGIC
# MAGIC Then it seeds the pick lists (units, roles and so on) from `docker/config/config.yaml`,
# MAGIC and creates a volume for pipeline artifacts.
# MAGIC
# MAGIC **Before you run it:** the catalog must exist and you need `USE CATALOG` and
# MAGIC `CREATE SCHEMA` on it. This notebook runs on the cluster's own Spark session, so
# MAGIC it needs no SQL warehouse.

# COMMAND ----------

dbutils.widgets.text("catalog", "delivery_dev", "Unity Catalog")
dbutils.widgets.text("repo_root", "", "Repo root (blank: derive from this notebook's path)")
dbutils.widgets.dropdown("recreate", "no", ["no", "yes"], "Drop the schema first (deletes stored data)")

# COMMAND ----------

# MAGIC %pip install pydantic==2.13.4 sqlglot==30.40.0 Jinja2==3.1.6 PyYAML==6.0.1 openpyxl==3.1.2 --quiet

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

import os
import sys


def repo_root() -> str:
    """The repository checkout this notebook lives in (a Git folder)."""
    chosen = dbutils.widgets.get("repo_root").strip()
    if chosen:
        return chosen
    notebook = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
    root = os.path.dirname(os.path.dirname(os.path.dirname(notebook)))  # databricks/notebooks/<this>
    return root if root.startswith("/Workspace") else "/Workspace" + root


ROOT = repo_root()
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
print(f"Using the shared package from {ROOT}")

# COMMAND ----------

import yaml

from delivery.persistence.setup import seed_reference_lists
from delivery.persistence.unity_catalog import UnityCatalogRepository, spark_connection

CATALOG = dbutils.widgets.get("catalog").strip()
repository = UnityCatalogRepository(spark_connection(spark), CATALOG)

repository.apply_schema(recreate=dbutils.widgets.get("recreate") == "yes")
print(f"Schema `{CATALOG}`.`{repository.manifest.schema}` is at version {repository.manifest.version}.")

# COMMAND ----------

with open(f"{ROOT}/docker/config/config.yaml", encoding="utf-8") as handle:
    config = yaml.safe_load(handle)

seeded = seed_reference_lists(repository, config)
print("Seeded pick lists: " + (", ".join(seeded) if seeded else "none (all already had values)"))

# COMMAND ----------

spark.sql(f"CREATE VOLUME IF NOT EXISTS `{CATALOG}`.`{repository.manifest.schema}`.`artifacts`")
display(spark.sql(f"SHOW TABLES IN `{CATALOG}`.`{repository.manifest.schema}`"))
