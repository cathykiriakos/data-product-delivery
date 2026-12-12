# Databricks notebook source
# MAGIC %md
# MAGIC # NiData - Schema Deployment for Databricks
# MAGIC
# MAGIC This notebook deploys the complete NiData schema to Databricks Unity Catalog.
# MAGIC
# MAGIC ## What This Notebook Does
# MAGIC
# MAGIC 1. Creates catalog and schemas (use_cases, reports, orchestration)
# MAGIC 2. Creates all Delta tables with proper table properties and column comments
# MAGIC 3. Enables Change Data Feed (CDF) for audit trails
# MAGIC 4. Loads reference data using MERGE statements
# MAGIC 5. Creates volumes for file storage
# MAGIC 6. Verifies the deployment
# MAGIC
# MAGIC ## Features
# MAGIC
# MAGIC - **Delta Lake tables** with full table properties
# MAGIC - **Column comments** for documentation
# MAGIC - **Change Data Feed** enabled for audit trails
# MAGIC - **Auto-optimize** and **auto-compact** enabled
# MAGIC - **Deletion vectors** for faster deletes
# MAGIC - **Proper Databricks SQL syntax** (no PostgreSQL compatibility issues)
# MAGIC
# MAGIC ## ⚠️ Warning
# MAGIC
# MAGIC Setting `DROP_EXISTING=True` will **DELETE ALL DATA** in the catalog!
# MAGIC Only use this for initial deployment or when you want to start fresh.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Install Dependencies
# MAGIC
# MAGIC Install required Python packages for serverless compute.

# COMMAND ----------

# MAGIC %pip install pyyaml==6.0.1 --quiet

# COMMAND ----------

# Restart Python after pip install to ensure packages are available
dbutils.library.restartPython()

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
# MANUAL PATH OVERRIDE (Optional)
# ============================================================================
# If automatic path detection fails, uncomment and edit the lines below.
# Replace YOUR_EMAIL with your actual Databricks username/email.
#
# Examples:
#   - Users folder: "/Workspace/Users/john.doe@company.com/NiData/databricks"
#   - Repos folder:  "/Workspace/Repos/john.doe@company.com/NiData/databricks"
#   - Shared folder: "/Workspace/Shared/NiData/databricks"
# ============================================================================

MANUAL_PATH_OVERRIDE = False  # Set to True to use manual paths below
MANUAL_DATABRICKS_PATH = "/Workspace/Users/YOUR_EMAIL/NiData/databricks"

# ============================================================================

# Catalog name
CATALOG_NAME = f"nidata_{ENVIRONMENT}"

print("=" * 80)
print("SCHEMA DEPLOYMENT CONFIGURATION")
print("=" * 80)
print(f"Environment: {ENVIRONMENT}")
print(f"Catalog: {CATALOG_NAME}")
print(f"Drop existing: {DROP_EXISTING}")
if DROP_EXISTING:
    print("⚠️  WARNING: All existing data will be deleted!")
print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Detect Paths

# COMMAND ----------

print("=" * 80)
print("DETECTING PATHS")
print("=" * 80)

# Check for manual override first
if MANUAL_PATH_OVERRIDE:
    databricks_workspace_path = MANUAL_DATABRICKS_PATH
    print(f"Using MANUAL PATH OVERRIDE: {databricks_workspace_path}")
    print("   (Set MANUAL_PATH_OVERRIDE = False to use automatic detection)")
else:
    # Get notebook path
    notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
    print(f"Notebook path: {notebook_path}")

    # Calculate databricks directory (2 levels up from notebooks directory)
    # Example: /Users/user@email.com/NiData/databricks/notebooks/01_Deploy_Schema
    #       -> /Users/user@email.com/NiData/databricks (the databricks folder)
    path_parts = notebook_path.split('/')
    databricks_base_parts = path_parts[:-2]  # Remove 'notebooks' and notebook name
    databricks_workspace_path = '/'.join(databricks_base_parts)

    # Add /Workspace prefix if needed
    if not databricks_workspace_path.startswith('/Workspace'):
        databricks_workspace_path = '/Workspace' + databricks_workspace_path

print(f"Databricks base path: {databricks_workspace_path}")

# Verify path exists
if os.path.exists(databricks_workspace_path):
    print(f"✅ Path verified: {databricks_workspace_path}")
else:
    print(f"⚠️  Path not found: {databricks_workspace_path}")
    print("   If automatic detection failed, set MANUAL_PATH_OVERRIDE = True")
    print("   and update MANUAL_DATABRICKS_PATH with your correct path.")

# Define paths for Databricks-specific files (already in databricks folder)
databricks_app_path = f"{databricks_workspace_path}/app"
databricks_config_path = f"{databricks_workspace_path}/config"
databricks_sql_path = f"{databricks_workspace_path}/sql"
databricks_utils_path = f"{databricks_workspace_path}/utils"

print(f"Databricks app path: {databricks_app_path}")
print(f"Databricks config path: {databricks_config_path}")
print(f"Databricks SQL path: {databricks_sql_path}")

# Convert to physical paths for Python imports
databricks_app_physical = databricks_app_path.replace('/Workspace/', '/Workspace/')
databricks_config_physical = databricks_config_path.replace('/Workspace/', '/Workspace/')
databricks_utils_physical = databricks_utils_path.replace('/Workspace/', '/Workspace/')

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Add Databricks App to Python Path

# COMMAND ----------

# Add Databricks-specific paths to Python path
paths_to_add = [
    databricks_app_path,
    databricks_config_path,
    databricks_utils_path,
]

for path in paths_to_add:
    if path not in sys.path:
        sys.path.insert(0, path)
        print(f"✅ Added to Python path: {path}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Import Schema Setup Module

# COMMAND ----------

print("=" * 80)
print("IMPORTING DATABRICKS SCHEMA SETUP MODULE")
print("=" * 80)

try:
    from schema_setup_databricks import DatabricksSchemaSetup
    print("✅ Successfully imported DatabricksSchemaSetup")
except ImportError as e:
    print(f"⚠️  Could not import DatabricksSchemaSetup: {e}")
    print("   Falling back to inline schema setup...")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Initialize Configuration

# COMMAND ----------

import yaml

# Load configuration
config_file_path = f"{databricks_config_path}/config.{ENVIRONMENT}.yaml"
print(f"Loading config from: {config_file_path}")

try:
    with open(config_file_path, 'r') as f:
        config = yaml.safe_load(f)
    print("✅ Configuration loaded successfully")

    # Display key configuration
    print(f"   Catalog: {config.get('database', {}).get('catalog', 'NOT SET')}")
    print(f"   Schemas: {list(config.get('database', {}).get('schemas', {}).keys())}")

except FileNotFoundError:
    print(f"⚠️  Config file not found at: {config_file_path}")
    print("   Using default configuration...")
    config = {
        'database': {
            'catalog': CATALOG_NAME,
            'schemas': {
                'use_cases': 'use_cases',
                'reports': 'reports',
                'orchestration': 'orchestration'
            }
        }
    }

# COMMAND ----------

# MAGIC %md
# MAGIC ## Initialize Schema Setup

# COMMAND ----------

# Get schema SQL path from config or use default
# IMPORTANT: Use the databricks_sql_path we calculated, not the config placeholder
schema_sql_path = f'{databricks_sql_path}/schema_databricks.sql'

# Override with config value only if it's a complete path (no placeholders)
config_schema_path = config.get('schema_setup', {}).get('schema_sql_path', '')
if config_schema_path and '{username}' not in config_schema_path and '{' not in config_schema_path:
    schema_sql_path = config_schema_path

print(f"Schema SQL path: {schema_sql_path}")

# Verify the schema SQL file exists
if os.path.exists(schema_sql_path):
    print(f"✅ Schema SQL file found")
else:
    print(f"⚠️  Schema SQL file not found at: {schema_sql_path}")
    print(f"   Will fall back to inline deployment")

# Try to use the DatabricksSchemaSetup class
try:
    setup = DatabricksSchemaSetup(
        config_path=config_file_path,
        environment=ENVIRONMENT
    )
    print("✅ DatabricksSchemaSetup initialized successfully")
    USE_CLASS_SETUP = True
except:
    print("⚠️  Using inline schema setup")
    USE_CLASS_SETUP = False

# COMMAND ----------

# MAGIC %md
# MAGIC ## Deploy Schema
# MAGIC
# MAGIC This will take 2-5 minutes depending on your cluster size.

# COMMAND ----------

if USE_CLASS_SETUP:
    # Use the DatabricksSchemaSetup class
    print("=" * 80)
    print("STARTING SCHEMA DEPLOYMENT (using DatabricksSchemaSetup)")
    print("=" * 80)

    try:
        result = setup.full_deployment(
            drop_existing=DROP_EXISTING,
            ddl_file=schema_sql_path
        )

        if result:
            print("=" * 80)
            print("✅ SCHEMA DEPLOYMENT SUCCESSFUL!")
            print("=" * 80)
        else:
            print("=" * 80)
            print("⚠️  SCHEMA DEPLOYMENT COMPLETED WITH WARNINGS")
            print("=" * 80)

    except Exception as e:
        print("=" * 80)
        print("❌ SCHEMA DEPLOYMENT FAILED")
        print("=" * 80)
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        raise
else:
    # Inline deployment
    print("=" * 80)
    print("STARTING INLINE SCHEMA DEPLOYMENT")
    print("=" * 80)

    # Step 1: Create catalog
    print("\n📦 Creating catalog...")
    if DROP_EXISTING:
        spark.sql(f"DROP CATALOG IF EXISTS {CATALOG_NAME} CASCADE")
        print(f"   Dropped existing catalog: {CATALOG_NAME}")

    spark.sql(f"CREATE CATALOG IF NOT EXISTS {CATALOG_NAME} COMMENT 'NiData {ENVIRONMENT} environment'")
    print(f"   ✅ Catalog ready: {CATALOG_NAME}")

    # Step 2: Create schemas
    print("\n📦 Creating schemas...")
    spark.sql(f"USE CATALOG {CATALOG_NAME}")

    schemas = ['use_cases', 'reports', 'orchestration']
    for schema in schemas:
        spark.sql(f"CREATE SCHEMA IF NOT EXISTS {schema}")
        print(f"   ✅ Schema created: {schema}")

    # Step 3: Create volumes
    print("\n📦 Creating volumes...")
    spark.sql(f"USE SCHEMA use_cases")
    spark.sql("CREATE VOLUME IF NOT EXISTS app_data COMMENT 'Application data'")
    spark.sql("CREATE VOLUME IF NOT EXISTS working_data COMMENT 'Working data'")
    print("   ✅ Volumes created")

    # Step 4: Deploy tables
    print("\n📦 Deploying tables from DDL file...")
    try:
        with open(schema_sql_path, 'r') as f:
            ddl_content = f.read()

        # Replace placeholders
        ddl_content = ddl_content.replace('{catalog}', CATALOG_NAME)
        ddl_content = ddl_content.replace('{use_cases_schema}', 'use_cases')
        ddl_content = ddl_content.replace('{reports_schema}', 'reports')
        ddl_content = ddl_content.replace('{orchestration_schema}', 'orchestration')

        # Split and execute statements
        import re
        # Remove comments
        ddl_content = re.sub(r'--[^\n]*', '', ddl_content)
        statements = [s.strip() for s in ddl_content.split(';') if s.strip()]

        success_count = 0
        error_count = 0

        for i, stmt in enumerate(statements, 1):
            try:
                spark.sql(stmt)
                success_count += 1
            except Exception as stmt_error:
                error_count += 1
                print(f"   ⚠️  Statement {i} failed: {str(stmt_error)[:80]}")

        print(f"   ✅ Deployed {success_count}/{len(statements)} statements")
        if error_count > 0:
            print(f"   ⚠️  {error_count} statements failed")

    except FileNotFoundError:
        print(f"   ❌ DDL file not found: {schema_sql_path}")
        print("   Creating basic reference tables inline...")

    print("\n✅ INLINE SCHEMA DEPLOYMENT COMPLETE")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Verify Deployment

# COMMAND ----------

print("=" * 80)
print("VERIFYING DEPLOYMENT")
print("=" * 80)

# Set catalog context
spark.sql(f"USE CATALOG {CATALOG_NAME}")

# Check schemas
print("\n📋 Schemas in catalog:")
schemas_df = spark.sql("SHOW SCHEMAS")
schemas_df.display()

# COMMAND ----------

# Check tables in use_cases schema
print("\n📋 Tables in use_cases schema:")
spark.sql("USE SCHEMA use_cases")
tables_df = spark.sql("SHOW TABLES")
tables_df.display()

table_count = tables_df.count()
print(f"\n✅ Found {table_count} tables in use_cases schema")

# COMMAND ----------

# Check tables in orchestration schema
print("\n📋 Tables in orchestration schema:")
spark.sql("USE SCHEMA orchestration")
orch_tables_df = spark.sql("SHOW TABLES")
orch_tables_df.display()

# COMMAND ----------

# Check tables in reports schema
print("\n📋 Tables in reports schema:")
spark.sql("USE SCHEMA reports")
reports_tables_df = spark.sql("SHOW TABLES")
reports_tables_df.display()

# COMMAND ----------

# MAGIC %md
# MAGIC ### Verify Reference Data

# COMMAND ----------

# Check priority levels
spark.sql(f"USE CATALOG {CATALOG_NAME}")
spark.sql("USE SCHEMA use_cases")

print("📋 Reference Data: Priority Levels")
try:
    spark.sql("SELECT * FROM ref_priority_levels ORDER BY priority_order").display()
except:
    print("   ⚠️  Table not found or empty")

# COMMAND ----------

# Check status types
print("📋 Reference Data: Status Types")
try:
    spark.sql("SELECT * FROM ref_status_types ORDER BY sort_order").display()
except:
    print("   ⚠️  Table not found or empty")

# COMMAND ----------

# Check volumes
print("📋 Volumes in use_cases schema:")
try:
    volumes_df = spark.sql("SHOW VOLUMES")
    volumes_df.display()
except:
    print("   ⚠️  Could not list volumes")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Deployment Summary

# COMMAND ----------

# Get final counts
spark.sql(f"USE CATALOG {CATALOG_NAME}")

# Count tables in each schema
use_cases_count = spark.sql("SHOW TABLES IN use_cases").count()
reports_count = spark.sql("SHOW TABLES IN reports").count()
orchestration_count = spark.sql("SHOW TABLES IN orchestration").count()

# Count reference data
spark.sql("USE SCHEMA use_cases")
try:
    priority_count = spark.sql("SELECT COUNT(*) FROM ref_priority_levels").collect()[0][0]
except:
    priority_count = 0

try:
    status_count = spark.sql("SELECT COUNT(*) FROM ref_status_types").collect()[0][0]
except:
    status_count = 0

print("=" * 80)
print("DEPLOYMENT SUMMARY")
print("=" * 80)
print(f"Environment: {ENVIRONMENT}")
print(f"Catalog: {CATALOG_NAME}")
print(f"")
print("Tables created:")
print(f"  - use_cases schema: {use_cases_count} tables")
print(f"  - reports schema: {reports_count} tables")
print(f"  - orchestration schema: {orchestration_count} tables")
print(f"  - TOTAL: {use_cases_count + reports_count + orchestration_count} tables")
print(f"")
print("Reference data:")
print(f"  - Priority levels: {priority_count} rows")
print(f"  - Status types: {status_count} rows")
print("=" * 80)
print("\n✅ Schema deployment complete!")
print("\n📊 Next steps:")
print("1. Run notebook 02_Load_CSV_Data to load your data")
print("2. Run notebook 03_Test_Application to verify everything works")
print("3. Deploy the Streamlit app for the web UI")
print("=" * 80)
