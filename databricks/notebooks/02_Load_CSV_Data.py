# Databricks notebook source
# MAGIC %md
# MAGIC # NiData - CSV Data Loading
# MAGIC
# MAGIC This notebook provides a user-friendly interface for loading CSV data into NiData tables.
# MAGIC
# MAGIC ## What This Notebook Does
# MAGIC
# MAGIC 1. Lists all available tables for data loading
# MAGIC 2. Allows you to upload CSV files to Databricks Volumes
# MAGIC 3. Validates CSV data against table schemas
# MAGIC 4. Loads data with error handling and logging
# MAGIC 5. Provides detailed error reports for failed rows
# MAGIC
# MAGIC ## Supported Upload Methods
# MAGIC
# MAGIC - **File Upload Widget**: Upload CSV files directly from this notebook
# MAGIC - **DBFS**: Place CSV files in `/Volumes/{catalog}/use_cases/app_data/csv_uploads/`
# MAGIC - **Databricks UI**: Use Data → Upload Data
# MAGIC
# MAGIC ## CSV File Naming Convention
# MAGIC
# MAGIC Files should be named after the target table:
# MAGIC - `use_case_master.csv` → loads to use_case_master table
# MAGIC - `functional_requirements.csv` → loads to functional_requirements table
# MAGIC - etc.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Install Dependencies

# COMMAND ----------

# MAGIC %pip install pyyaml==6.0.1 --quiet

# COMMAND ----------

# Restart Python after pip install
dbutils.library.restartPython()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Configuration

# COMMAND ----------

import sys
import os
from pyspark.sql import functions as F

# ============================================================================
# CONFIGURATION - Edit these values as needed
# ============================================================================

# Environment: 'dev' or 'prod'
ENVIRONMENT = "dev"

# ============================================================================
# MANUAL PATH OVERRIDE (Optional)
# ============================================================================
MANUAL_PATH_OVERRIDE = False  # Set to True to use manual paths below
MANUAL_DATABRICKS_PATH = "/Workspace/Users/YOUR_EMAIL/NiData/databricks"
# ============================================================================

# Catalog name (for Unity Catalog)
CATALOG_NAME = f"nidata_{ENVIRONMENT}"

# Detect paths
notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()

if MANUAL_PATH_OVERRIDE:
    databricks_base_path = MANUAL_DATABRICKS_PATH
else:
    # Go up 2 levels from notebooks to databricks folder
    path_parts = notebook_path.split('/')
    base_path = '/'.join(path_parts[:-2])
    if not base_path.startswith('/Workspace'):
        databricks_base_path = '/Workspace' + base_path
    else:
        databricks_base_path = base_path

# CSV upload path
unity_catalog_enabled = True
try:
    catalogs = spark.sql("SHOW CATALOGS").collect()
    # Set catalog context
    spark.sql(f"USE CATALOG {CATALOG_NAME}")
except:
    unity_catalog_enabled = False

# Define schema paths (catalog.schema format for Unity Catalog)
if unity_catalog_enabled:
    use_cases_schema = f"{CATALOG_NAME}.use_cases"
    CSV_UPLOAD_PATH = f"/Volumes/{CATALOG_NAME}/use_cases/app_data/csv_uploads"
    ERROR_LOG_PATH = f"/Volumes/{CATALOG_NAME}/use_cases/working_data/csv_load_errors"
else:
    use_cases_schema = "hive_metastore.default"
    CSV_UPLOAD_PATH = "/tmp/nidata/csv_uploads"
    ERROR_LOG_PATH = "/tmp/nidata/csv_load_errors"

# Calculate paths for app modules
repo_root_path = '/'.join(databricks_base_path.rstrip('/').split('/')[:-1])
databricks_app_path = f"{databricks_base_path}/app"
databricks_config_path = f"{databricks_base_path}/config"

print("=" * 80)
print("CSV LOADER CONFIGURATION")
print("=" * 80)
print(f"Environment: {ENVIRONMENT}")
print(f"Catalog: {CATALOG_NAME if unity_catalog_enabled else 'hive_metastore'}")
print(f"Databricks base path: {databricks_base_path}")
print(f"CSV upload path: {CSV_UPLOAD_PATH}")
print(f"Error log path: {ERROR_LOG_PATH}")
print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Add Databricks App to Python Path

# COMMAND ----------

# Add Databricks-specific application code to Python path
databricks_app_path = f"{databricks_base_path}/app"
databricks_config_path = f"{databricks_base_path}/config"

if databricks_app_path not in sys.path:
    sys.path.insert(0, databricks_app_path)
if databricks_config_path not in sys.path:
    sys.path.insert(0, databricks_config_path)

print(f"✅ Added to Python path: {databricks_app_path}")
print(f"✅ Added to Python path: {databricks_config_path}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Import CSV Loader Module

# COMMAND ----------

try:
    from csv_bulk_loader_databricks import DatabricksCSVBulkLoader
    print("✅ Successfully imported DatabricksCSVBulkLoader")
    USE_DATABRICKS_LOADER = True
except ImportError as e:
    print(f"⚠️  Could not import DatabricksCSVBulkLoader: {e}")
    print("   Will use basic Spark CSV loading instead")
    USE_DATABRICKS_LOADER = False

# COMMAND ----------

# MAGIC %md
# MAGIC ## Create Upload Directory

# COMMAND ----------

# Create upload directories if they don't exist
try:
    dbutils.fs.mkdirs(CSV_UPLOAD_PATH)
    print(f"✅ Created/verified upload path: {CSV_UPLOAD_PATH}")
except Exception as e:
    print(f"⚠️  Could not create upload path: {e}")
    print("   You may need to create volumes first")

try:
    dbutils.fs.mkdirs(ERROR_LOG_PATH)
    print(f"✅ Created/verified error log path: {ERROR_LOG_PATH}")
except Exception as e:
    print(f"⚠️  Could not create error log path: {e}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## List Available Tables

# COMMAND ----------

print("=" * 80)
print("AVAILABLE TABLES FOR DATA LOADING")
print("=" * 80)
print(f"Schema: {use_cases_schema}")

tables_df = spark.sql(f"SHOW TABLES IN {use_cases_schema}")
tables_list = [row['tableName'] for row in tables_df.collect()]

# Filter out reference tables (they're pre-populated)
data_tables = [t for t in tables_list if not t.startswith('ref_')]

print(f"\nFound {len(data_tables)} data tables:")
for i, table in enumerate(sorted(data_tables), 1):
    print(f"{i:2d}. {table}")

print("\n💡 Tip: Name your CSV files to match the table names above")
print("   Example: use_case_master.csv, functional_requirements.csv")
print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Method 1: Upload CSV Files via Widget
# MAGIC
# MAGIC Use the file upload widget below to upload CSV files directly.

# COMMAND ----------

# File upload widget
dbutils.widgets.text("csv_file_path", "", "CSV File Path (on DBFS)")

# Instructions
print("=" * 80)
print("UPLOAD CSV FILES")
print("=" * 80)
print("\nOption A: Upload via Databricks UI")
print(f"1. Go to: Data → Upload Data")
print(f"2. Upload to: {CSV_UPLOAD_PATH}")
print(f"3. Name files to match table names (e.g., use_case_master.csv)")
print("")
print("Option B: Use DBFS CLI")
print(f"   databricks fs cp local_file.csv dbfs:{CSV_UPLOAD_PATH}/")
print("")
print("Option C: Enter path in widget above")
print(f"   Example: {CSV_UPLOAD_PATH}/use_case_master.csv")
print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Method 2: List and Load Uploaded Files

# COMMAND ----------

# List files in upload directory
try:
    uploaded_files = dbutils.fs.ls(CSV_UPLOAD_PATH)
    csv_files = [f for f in uploaded_files if f.name.endswith('.csv')]

    if csv_files:
        print("=" * 80)
        print("UPLOADED CSV FILES")
        print("=" * 80)
        for i, file in enumerate(csv_files, 1):
            print(f"{i}. {file.name} ({file.size / 1024:.2f} KB)")
        print("=" * 80)
    else:
        print("⚠️  No CSV files found in upload directory")
        print(f"   Upload files to: {CSV_UPLOAD_PATH}")

except Exception as e:
    print(f"⚠️  Could not list files: {e}")
    print(f"   Make sure the upload path exists: {CSV_UPLOAD_PATH}")
    csv_files = []

# COMMAND ----------

# MAGIC %md
# MAGIC ## Load CSV Files
# MAGIC
# MAGIC This will process all CSV files in the upload directory.

# COMMAND ----------

if csv_files:
    print("=" * 80)
    print("LOADING CSV FILES")
    print("=" * 80)

    # Initialize CSV loader
    CONFIG_FILE = f"{databricks_config_path}/config.{ENVIRONMENT}.yaml"
    loader = CSVBulkLoader(
        config_path=CONFIG_FILE,
        environment=ENVIRONMENT,
        deployment_mode="databricks"
    )

    # Load each file
    results = []
    for file in csv_files:
        file_path = file.path
        file_name = file.name

        print(f"\n📄 Processing: {file_name}")
        print("-" * 80)

        try:
            result = loader.load_csv_file(file_path)
            results.append({
                'file': file_name,
                'status': 'SUCCESS' if result else 'FAILED',
                'result': result
            })

            if result:
                print(f"✅ Successfully loaded: {file_name}")
            else:
                print(f"❌ Failed to load: {file_name}")

        except Exception as e:
            print(f"❌ Error loading {file_name}: {e}")
            results.append({
                'file': file_name,
                'status': 'ERROR',
                'result': str(e)
            })

    # Summary
    print("\n" + "=" * 80)
    print("LOAD SUMMARY")
    print("=" * 80)
    success_count = sum(1 for r in results if r['status'] == 'SUCCESS')
    failed_count = len(results) - success_count

    print(f"Total files: {len(results)}")
    print(f"✅ Successful: {success_count}")
    print(f"❌ Failed: {failed_count}")
    print("=" * 80)

else:
    print("⚠️  No CSV files to load")
    print(f"   Upload CSV files to: {CSV_UPLOAD_PATH}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Verify Loaded Data

# COMMAND ----------

# Check row counts in loaded tables
print("=" * 80)
print("TABLE ROW COUNTS")
print("=" * 80)

for table in sorted(data_tables):
    try:
        count = spark.sql(f"SELECT COUNT(*) as cnt FROM {use_cases_schema}.{table}").collect()[0]['cnt']
        if count > 0:
            print(f"✅ {table:40s} {count:10,d} rows")
    except Exception as e:
        print(f"⚠️  {table:40s} Error: {e}")

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## View Sample Data

# COMMAND ----------

# Display sample data from use_case_master (if loaded)
try:
    print("=" * 80)
    print("SAMPLE DATA: use_case_master")
    print("=" * 80)
    spark.sql(f"SELECT * FROM {use_cases_schema}.use_case_master LIMIT 10").display()
except Exception as e:
    print(f"⚠️  No data in use_case_master yet: {e}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Error Logs
# MAGIC
# MAGIC If any errors occurred during loading, check the error logs.

# COMMAND ----------

# List error log files
try:
    error_files = dbutils.fs.ls(ERROR_LOG_PATH)
    if error_files:
        print("=" * 80)
        print("ERROR LOG FILES")
        print("=" * 80)
        for file in error_files:
            print(f"📋 {file.name}")
        print("=" * 80)
        print(f"\nView error logs at: {ERROR_LOG_PATH}")
    else:
        print("✅ No error logs found - all loads were successful!")
except Exception as e:
    print(f"⚠️  Could not check error logs: {e}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Next Steps
# MAGIC
# MAGIC ✅ Data loaded successfully!
# MAGIC
# MAGIC Now you can:
# MAGIC 1. Run notebook **03_Test_Application** to verify the deployment
# MAGIC 2. Deploy the Streamlit app for the web UI
# MAGIC 3. Set up scheduled workflows for automated data loading
# MAGIC
# MAGIC ## Troubleshooting
# MAGIC
# MAGIC ### Issue: File upload fails
# MAGIC **Solution:** Ensure volumes are created. Re-run notebook 01_Deploy_Schema.
# MAGIC
# MAGIC ### Issue: CSV validation fails
# MAGIC **Solution:** Check error logs in {ERROR_LOG_PATH} for details on which rows failed validation.
# MAGIC
# MAGIC ### Issue: Permission denied
# MAGIC **Solution:** Ensure you have MODIFY permissions on the schema.
