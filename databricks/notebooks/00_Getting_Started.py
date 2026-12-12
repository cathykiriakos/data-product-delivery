# Databricks notebook source
# MAGIC %md
# MAGIC # NiData - Getting Started with Databricks Deployment
# MAGIC
# MAGIC Welcome to NiData! This notebook will guide you through deploying NiData to your Databricks workspace.
# MAGIC
# MAGIC ## 📋 Prerequisites
# MAGIC
# MAGIC Before running this notebook, ensure you have:
# MAGIC
# MAGIC 1. ✅ Cloned this repository to Databricks Repos
# MAGIC 2. ✅ Unity Catalog enabled (or use Hive metastore for Community Edition)
# MAGIC 3. ✅ Appropriate permissions to create catalogs/schemas
# MAGIC 4. ✅ Created a secret scope called `nidata-secrets` (optional, for external integrations)
# MAGIC
# MAGIC ## 🚀 Quick Start
# MAGIC
# MAGIC Run the cells in order to:
# MAGIC 1. Verify your environment
# MAGIC 2. Configure your deployment
# MAGIC 3. Deploy the schema
# MAGIC 4. Load sample data
# MAGIC 5. Launch the Streamlit app
# MAGIC
# MAGIC ## 📂 Repository Structure
# MAGIC
# MAGIC ```
# MAGIC /Repos/<your-username>/NiData/
# MAGIC ├── databricks/
# MAGIC │   ├── notebooks/          # Databricks notebooks (you are here!)
# MAGIC │   ├── workflows/          # Job definitions
# MAGIC │   ├── sql/               # Unity Catalog setup scripts
# MAGIC │   └── config/            # Databricks configurations
# MAGIC ├── docker/
# MAGIC │   ├── app/               # Core application code
# MAGIC │   └── config/            # Configuration files
# MAGIC └── shared/                # Shared utilities
# MAGIC ```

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
# MAGIC ## Step 1: Verify Environment

# COMMAND ----------

import sys
import os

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

print("=" * 80)
print("ENVIRONMENT VERIFICATION")
print("=" * 80)

# Check Spark version
print(f"✅ Spark version: {spark.version}")

# Check Python version
print(f"✅ Python version: {sys.version.split()[0]}")

# Detect deployment mode
is_databricks = "DATABRICKS_RUNTIME_VERSION" in os.environ
print(f"✅ Running on Databricks: {is_databricks}")

if is_databricks:
    runtime_version = os.environ.get("DATABRICKS_RUNTIME_VERSION", "Unknown")
    print(f"   Runtime version: {runtime_version}")

# Check Unity Catalog support
try:
    catalogs = spark.sql("SHOW CATALOGS").collect()
    print(f"✅ Unity Catalog available: {len(catalogs)} catalogs found")
    unity_catalog_enabled = True
except Exception as e:
    print(f"⚠️  Unity Catalog not available (using Hive metastore)")
    print(f"   This is normal for Community Edition")
    unity_catalog_enabled = False

# Get current user
try:
    current_user = spark.sql("SELECT current_user() as user").collect()[0]['user']
    print(f"✅ Current user: {current_user}")
except:
    current_user = "unknown"
    print(f"⚠️  Could not determine current user")

# Get workspace URL
workspace_url = spark.conf.get("spark.databricks.workspaceUrl", "unknown")
print(f"✅ Workspace URL: {workspace_url}")

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 2: Initialize Path Helper (Git Folders Support!)
# MAGIC
# MAGIC This notebook uses the new Path Helper utility to automatically detect
# MAGIC and handle Databricks Git folders format (both old and new).

# COMMAND ----------

# Import Path Helper from utils
# Bootstrap: Detect the correct path to the utils directory

print("=" * 80)
print("DETECTING PATHS")
print("=" * 80)

# Check for manual override first
if MANUAL_PATH_OVERRIDE:
    databricks_base_path = MANUAL_DATABRICKS_PATH
    utils_workspace_path = f"{databricks_base_path}/utils"
    print(f"Using MANUAL PATH OVERRIDE: {databricks_base_path}")
    print("   (Set MANUAL_PATH_OVERRIDE = False to use automatic detection)")
else:
    notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
    print(f"Notebook path: {notebook_path}")

    # Calculate utils directory path (2 levels up from notebooks, then into utils)
    # Example: /Users/user@email.com/NiData/databricks/notebooks/00_Getting_Started
    #       -> /Workspace/Users/user@email.com/NiData/databricks/utils
    path_parts = notebook_path.split('/')
    base_path = '/'.join(path_parts[:-2])  # Remove notebooks/filename

    # Build Workspace path for file access
    # Notebook paths don't include /Workspace prefix, so add it
    if not base_path.startswith('/Workspace'):
        databricks_base_path = '/Workspace' + base_path
    else:
        databricks_base_path = base_path

    utils_workspace_path = f"{databricks_base_path}/utils"

print(f"Databricks base path: {databricks_base_path}")
print(f"Utils Workspace path: {utils_workspace_path}")

# For Python imports in Databricks, use the /Workspace path directly
# (not /dbfs/Workspace - that's only for DBFS access)
utils_physical_path = utils_workspace_path
print(f"Utils Physical path: {utils_physical_path}")

# Check if the path exists using Python os module (for Workspace files)
try:
    if os.path.exists(utils_workspace_path):
        files_in_utils = os.listdir(utils_workspace_path)
        print(f"✅ Found {len(files_in_utils)} files in utils directory")
        for f in files_in_utils:
            print(f"   - {f}")
    else:
        raise FileNotFoundError(f"Directory not found: {utils_workspace_path}")
except Exception as e:
    print(f"❌ Cannot access utils directory: {e}")
    print("\n🔍 Troubleshooting:")
    print(f"   1. Verify utils directory exists at: {utils_workspace_path}")
    print(f"   2. Check you pulled the latest code from Git")
    print(f"   3. Verify path_helper.py exists in databricks/utils/")
    print(f"   4. Try setting MANUAL_PATH_OVERRIDE = True in the Configuration cell")
    print(f"      and update MANUAL_DATABRICKS_PATH with your correct path")
    raise

# Add Workspace path to sys.path for imports
if utils_workspace_path not in sys.path:
    sys.path.insert(0, utils_workspace_path)
    print(f"✅ Added to Python path: {utils_workspace_path}")

print("=" * 80)

# Now import the path helper
from path_helper import create_path_helper

# Create path helper instance
path_helper = create_path_helper(dbutils)

# Print diagnostic information
path_helper.print_path_info()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 3: Configure Deployment Settings
# MAGIC
# MAGIC Customize these settings for your environment:

# COMMAND ----------

# CONFIGURATION - Modify these values for your deployment

# Environment: 'dev' or 'prod'
ENVIRONMENT = "dev"

# Catalog name (for Unity Catalog)
# For Community Edition, this will be ignored and use 'hive_metastore'
CATALOG_NAME = f"nidata_{ENVIRONMENT}"

# Get paths from helper
REPO_PATH = path_helper.get_workspace_path()
CONFIG_FILE = path_helper.get_physical_path(f'docker/config/config.{ENVIRONMENT}.yaml')

print("=" * 80)
print("DEPLOYMENT CONFIGURATION")
print("=" * 80)
print(f"Environment: {ENVIRONMENT}")
print(f"Catalog: {CATALOG_NAME if unity_catalog_enabled else 'hive_metastore (default)'}")
print(f"Repository path: {REPO_PATH}")
print(f"Config file: {CONFIG_FILE}")
print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 4: Add Application Code to Python Path

# COMMAND ----------

# Add the application code directory to Python path using path helper
app_path = path_helper.get_workspace_path('docker/app')
config_path = path_helper.get_workspace_path('docker/config')

print("=" * 80)
print("PYTHON PATH CONFIGURATION")
print("=" * 80)
print(f"Repository path: {REPO_PATH}")
print(f"App path: {app_path}")
print(f"Config path: {config_path}")
print("=" * 80)

if app_path not in sys.path:
    sys.path.insert(0, app_path)
    print(f"✅ Added to Python path: {app_path}")

if config_path not in sys.path:
    sys.path.insert(0, config_path)
    print(f"✅ Added to Python path: {config_path}")

# Verify the files exist using Workspace path (use os module for Workspace files)
try:
    app_path_check = path_helper.get_workspace_path('docker/app')
    if os.path.exists(app_path_check):
        files_exist = os.listdir(app_path_check)
        print(f"✅ Found {len(files_exist)} files in {app_path_check}")
    else:
        raise FileNotFoundError(f"Directory not found: {app_path_check}")
except Exception as e:
    print(f"❌ Cannot access {app_path_check}: {e}")
    print(f"   Make sure the repository was cloned to Databricks Repos")

# Verify imports work
print("\nTesting module import...")
try:
    from schema_setup import SchemaSetup
    print("✅ Successfully imported SchemaSetup")
except ImportError as e:
    print(f"❌ Failed to import SchemaSetup: {e}")
    print(f"\n🔍 Troubleshooting:")
    print(f"   1. Verify repo is in: /Workspace/Repos/<username>/NiData")
    print(f"   2. Check detected path: {REPO_PATH}")
    print(f"   3. Verify schema_setup.py exists at: {app_path}/schema_setup.py")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 5: Review Next Steps
# MAGIC
# MAGIC Now that your environment is configured, you have two options:
# MAGIC
# MAGIC ### Option A: Quick Deployment (Recommended for first-time users)
# MAGIC Run the **01_Deploy_Schema** notebook to automatically:
# MAGIC - Create Unity Catalog/schemas
# MAGIC - Deploy all tables
# MAGIC - Load reference data
# MAGIC
# MAGIC ### Option B: Manual Step-by-Step Deployment
# MAGIC Run each notebook in sequence:
# MAGIC 1. **01_Deploy_Schema** - Database schema setup
# MAGIC 2. **02_Load_CSV_Data** - Bulk CSV loading
# MAGIC 3. **03_Test_Application** - Verify deployment
# MAGIC
# MAGIC ### Next: Open the Deploy Schema Notebook
# MAGIC
# MAGIC Click here: [01_Deploy_Schema]($.notebooks/01_Deploy_Schema)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Troubleshooting
# MAGIC
# MAGIC ### Issue: Import errors
# MAGIC **Solution:** Verify REPO_PATH is correct. It should point to the root of your cloned repository.
# MAGIC
# MAGIC ### Issue: Unity Catalog permissions denied
# MAGIC **Solution:** Contact your workspace admin to grant CREATE CATALOG permissions.
# MAGIC
# MAGIC ### Issue: Can't find repository
# MAGIC **Solution:** Make sure you've cloned the repository via:
# MAGIC ```
# MAGIC Workspace → Repos → Add Repo
# MAGIC URL: https://github.com/cathykiriakos/NiData
# MAGIC ```
# MAGIC
# MAGIC ### Issue: Community Edition limitations
# MAGIC **Solution:** Community Edition doesn't support Unity Catalog. The notebooks will automatically fall back to using the default Hive metastore (`hive_metastore.default` schema).
