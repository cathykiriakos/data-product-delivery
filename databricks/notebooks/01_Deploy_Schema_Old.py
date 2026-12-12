# Databricks notebook source
# MAGIC %md
# MAGIC # NiData - Schema Deployment
# MAGIC
# MAGIC This notebook deploys the complete NiData schema to Unity Catalog (or Hive metastore for Community Edition).
# MAGIC
# MAGIC ## What This Notebook Does
# MAGIC
# MAGIC 1. Creates catalog and schemas (if using Unity Catalog)
# MAGIC 2. Creates all Delta tables with proper constraints
# MAGIC 3. Loads reference data (lookup tables)
# MAGIC 4. Creates volumes for file storage
# MAGIC 5. Verifies the deployment
# MAGIC
# MAGIC ## 📊 Tables Created
# MAGIC
# MAGIC ### use_cases schema (26 tables)
# MAGIC - Core tables: use_case_master, functional_requirements, nonfunctional_requirements
# MAGIC - Data lineage: source_systems, source_tables, target_tables, transformation_rules
# MAGIC - Quality: data_quality_rules, business_rules, validation_results
# MAGIC - Reference data: 14+ lookup tables (priorities, statuses, etc.)
# MAGIC
# MAGIC ### reports schema (2 tables)
# MAGIC - report_catalog, report_lineage
# MAGIC
# MAGIC ### orchestration schema (3 tables)
# MAGIC - agent_executions, agent_artifacts, workflow_state
# MAGIC
# MAGIC ## ⚠️ Warning
# MAGIC
# MAGIC Setting `drop_existing=True` will **DELETE ALL DATA** in the catalog!
# MAGIC Only use this for initial deployment or when you want to start fresh.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Configuration

# COMMAND ----------

import sys
import os

# ============================================================================
# CONFIGURATION - Edit these values as needed
# ============================================================================

# Environment: 'dev' or 'prod'
ENVIRONMENT = "dev"

# Drop existing tables and recreate? (WARNING: This deletes all data!)
DROP_EXISTING = False  # Set to True only if you want to start fresh

# ============================================================================

# Catalog name (for Unity Catalog - ignored on Community Edition)
CATALOG_NAME = f"nidata_{ENVIRONMENT}"

# Repository path - auto-detected from notebook location
# Removes '/databricks/notebooks/<notebook_name>' from the path
notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
REPO_PATH = '/'.join(notebook_path.split('/')[:-3])  # Go up to repo root (NiData)

# For DBFS file operations, we need the path without /Workspace prefix
REPO_PATH_DBFS = REPO_PATH.replace('/Workspace', '')

# Configuration file path (use Workspace path for file system operations)
CONFIG_FILE = f"{REPO_PATH}/docker/config/config.{ENVIRONMENT}.yaml"

print("=" * 80)
print("SCHEMA DEPLOYMENT CONFIGURATION")
print("=" * 80)
print(f"Environment: {ENVIRONMENT}")
print(f"Catalog: {CATALOG_NAME}")
print(f"Config file: {CONFIG_FILE}")
print(f"Repository path: {REPO_PATH}")
print(f"Drop existing: {DROP_EXISTING}")
if DROP_EXISTING:
    print("⚠️  WARNING: All existing data will be deleted!")
print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Add Application Code to Path

# COMMAND ----------

# Add application code to Python path (use Workspace path for sys.path)
app_path = f"{REPO_PATH}/docker/app"
config_path = f"{REPO_PATH}/docker/config"

# For DBFS file operations, use path without /Workspace
app_path_dbfs = f"{REPO_PATH_DBFS}/docker/app"

print("=" * 80)
print("PYTHON PATH CONFIGURATION")
print("=" * 80)
print(f"Repository path: {REPO_PATH}")
print(f"App path (Python): {app_path}")
print(f"App path (DBFS): {app_path_dbfs}")
print(f"Config path: {config_path}")
print("=" * 80)

# Add paths to sys.path (use Workspace paths)
if app_path not in sys.path:
    sys.path.insert(0, app_path)
    print(f"✅ Added to Python path: {app_path}")

if config_path not in sys.path:
    sys.path.insert(0, config_path)
    print(f"✅ Added to Python path: {config_path}")

# Verify the files exist (use DBFS path)
print("\nVerifying file system access...")
try:
    files_list = dbutils.fs.ls(app_path_dbfs)
    print(f"✅ Found {len(files_list)} files in {app_path_dbfs}")
    print("\nFiles in docker/app directory:")
    for f in files_list[:10]:  # Show first 10 files
        print(f"   - {f.name}")
except Exception as e:
    print(f"❌ Cannot access {app_path_dbfs}: {e}")
    print(f"\n🔍 Troubleshooting:")
    print(f"   1. Check repository path: {REPO_PATH}")
    print(f"   2. Notebook path: {notebook_path}")
    print(f"   3. DBFS path: {app_path_dbfs}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Import Schema Setup Module

# COMMAND ----------

print("=" * 80)
print("IMPORTING SCHEMA SETUP MODULE")
print("=" * 80)

# Check if the file exists (use DBFS path)
schema_setup_dbfs = f"{app_path_dbfs}/schema_setup.py"
print(f"Looking for schema_setup.py at: {schema_setup_dbfs}")

try:
    # Check if file exists (use DBFS path)
    try:
        file_info = dbutils.fs.ls(schema_setup_dbfs)
        print(f"✅ schema_setup.py exists (size: {file_info[0].size} bytes)")
    except Exception as file_err:
        print(f"❌ schema_setup.py NOT FOUND at {schema_setup_dbfs}")
        print(f"   Error: {file_err}")
        print(f"\n🔍 Files in {app_path_dbfs}:")
        try:
            for f in dbutils.fs.ls(app_path_dbfs):
                print(f"   - {f.name}")
        except:
            print(f"   Cannot list directory")

    # Try to import (uses Workspace path from sys.path)
    print("\nAttempting import...")
    from schema_setup import SchemaSetup
    print("✅ Successfully imported SchemaSetup")

except ImportError as e:
    print(f"\n❌ Failed to import SchemaSetup: {e}")
    print(f"\n🔍 Troubleshooting:")
    print(f"   1. Repository path: {REPO_PATH}")
    print(f"   2. App path in sys.path: {app_path}")
    print(f"   3. Python sys.path entries: {sys.path[:3]}...")
    print(f"\n💡 The file exists but Python can't import it.")
    print(f"   This usually means the module has syntax errors or missing dependencies.")
    raise
except Exception as e:
    print(f"\n❌ Unexpected error: {e}")
    import traceback
    traceback.print_exc()
    raise

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Initialize Schema Setup
# MAGIC
# MAGIC This will:
# MAGIC - Load configuration from YAML
# MAGIC - Detect Unity Catalog vs Hive metastore
# MAGIC - Set deployment mode to 'databricks'

# COMMAND ----------

# Initialize SchemaSetup
setup = SchemaSetup(
    config_path=CONFIG_FILE,
    environment=ENVIRONMENT,
    deployment_mode="databricks"
)

print("✅ SchemaSetup initialized successfully")
print(f"   Deployment mode: {setup.deployment_mode}")
print(f"   Database engine: {setup.db_engine}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Deploy Schema
# MAGIC
# MAGIC This will take 2-5 minutes depending on your cluster size.

# COMMAND ----------

print("=" * 80)
print("STARTING SCHEMA DEPLOYMENT")
print("=" * 80)

try:
    result = setup.full_deployment(drop_existing=DROP_EXISTING)

    if result:
        print("=" * 80)
        print("✅ SCHEMA DEPLOYMENT SUCCESSFUL!")
        print("=" * 80)
    else:
        print("=" * 80)
        print("❌ SCHEMA DEPLOYMENT FAILED")
        print("=" * 80)
        print("Check the logs above for error details")

except Exception as e:
    print("=" * 80)
    print("❌ SCHEMA DEPLOYMENT FAILED WITH EXCEPTION")
    print("=" * 80)
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
    raise

# COMMAND ----------

# MAGIC %md
# MAGIC ## Verify Deployment
# MAGIC
# MAGIC Let's verify that all tables were created successfully.

# COMMAND ----------

# Check Unity Catalog availability
unity_catalog_enabled = True
try:
    catalogs = spark.sql("SHOW CATALOGS").collect()
    print(f"✅ Unity Catalog available: {len(catalogs)} catalogs found")
except:
    unity_catalog_enabled = False
    print("⚠️  Unity Catalog not available - using Hive metastore")

# Determine schema prefix
if unity_catalog_enabled:
    schema_prefix = CATALOG_NAME
else:
    schema_prefix = "hive_metastore.default"

print(f"\nUsing schema prefix: {schema_prefix}")

# COMMAND ----------

# MAGIC %md
# MAGIC ### Verify use_cases Schema

# COMMAND ----------

print("=" * 80)
print("USE CASES SCHEMA - TABLES")
print("=" * 80)

tables_df = spark.sql(f"SHOW TABLES IN {schema_prefix}")
tables_df.display()

table_count = tables_df.count()
print(f"\n✅ Found {table_count} tables in use_cases schema")

# COMMAND ----------

# MAGIC %md
# MAGIC ### Verify Reference Data
# MAGIC
# MAGIC Check that reference/lookup tables have been populated.

# COMMAND ----------

# Check priority levels
print("=" * 80)
print("REFERENCE DATA: Priority Levels")
print("=" * 80)
spark.sql(f"SELECT * FROM {schema_prefix}.ref_priority_levels ORDER BY priority_order").display()

# COMMAND ----------

# Check status types
print("=" * 80)
print("REFERENCE DATA: Status Types")
print("=" * 80)
spark.sql(f"SELECT * FROM {schema_prefix}.ref_status_types ORDER BY status_order").display()

# COMMAND ----------

# Check data types
print("=" * 80)
print("REFERENCE DATA: Data Types")
print("=" * 80)
spark.sql(f"SELECT * FROM {schema_prefix}.ref_data_types ORDER BY data_type_code").display()

# COMMAND ----------

# MAGIC %md
# MAGIC ### Verify Volumes (Unity Catalog only)

# COMMAND ----------

if unity_catalog_enabled:
    print("=" * 80)
    print("VOLUMES")
    print("=" * 80)

    try:
        volumes_df = spark.sql(f"SHOW VOLUMES IN {CATALOG_NAME}.use_cases")
        volumes_df.display()

        volume_count = volumes_df.count()
        print(f"\n✅ Found {volume_count} volumes")

        # Expected volumes: app_data, working_data
        if volume_count >= 2:
            print("✅ All expected volumes created")
        else:
            print(f"⚠️  Expected 2 volumes, found {volume_count}")

    except Exception as e:
        print(f"⚠️  Could not list volumes: {e}")
else:
    print("⚠️  Volumes not available in Hive metastore mode")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Deployment Summary

# COMMAND ----------

print("=" * 80)
print("DEPLOYMENT SUMMARY")
print("=" * 80)
print(f"Environment: {ENVIRONMENT}")
print(f"Catalog: {schema_prefix}")
print(f"Tables created: {table_count}")
print(f"Unity Catalog: {'Yes' if unity_catalog_enabled else 'No (Hive metastore)'}")
print("=" * 80)
print("\n✅ Schema deployment complete!")
print("\n📊 Next steps:")
print("1. Run notebook 02_Load_CSV_Data to load your data")
print("2. Run notebook 03_Test_Application to verify everything works")
print("3. Deploy the Streamlit app for the web UI")
print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Troubleshooting
# MAGIC
# MAGIC ### Issue: Permission denied creating catalog
# MAGIC **Solution:** You need CREATE CATALOG permission. Contact your workspace admin or use existing catalog.
# MAGIC
# MAGIC ### Issue: Tables already exist
# MAGIC **Solution:** Set `drop_existing=True` in the widget above to recreate tables (⚠️ deletes data!).
# MAGIC
# MAGIC ### Issue: Import errors
# MAGIC **Solution:** Verify the repository path is correct and files exist in docker/app/.
# MAGIC
# MAGIC ### Issue: Community Edition - Unity Catalog not available
# MAGIC **Solution:** This is expected. Tables will be created in default Hive metastore instead.
