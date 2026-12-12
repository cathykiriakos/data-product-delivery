# Databricks notebook source
# MAGIC %md
# MAGIC # NiData - Auto Loader for CSV Files
# MAGIC
# MAGIC This notebook automatically processes new CSV files when they are placed in the Volume.
# MAGIC Uses Databricks Auto Loader (cloudFiles) for incremental file processing.
# MAGIC
# MAGIC ## How It Works
# MAGIC 1. Monitors the `csv_uploads` folder in the Volume
# MAGIC 2. Automatically detects new files
# MAGIC 3. Loads files into appropriate Delta tables
# MAGIC 4. Tracks processed files to avoid duplicates
# MAGIC
# MAGIC ## Usage
# MAGIC - Run this notebook as a **continuous job** or **scheduled workflow**
# MAGIC - Place CSV files in `/Volumes/{catalog}/use_cases/app_data/csv_uploads/`
# MAGIC - Files are automatically processed within seconds

# COMMAND ----------

# MAGIC %md
# MAGIC ## Configuration

# COMMAND ----------

# Environment configuration
ENVIRONMENT = "dev"
CATALOG_NAME = f"nidata_{ENVIRONMENT}"
SCHEMA_NAME = "use_cases"

# Paths
CSV_UPLOAD_PATH = f"/Volumes/{CATALOG_NAME}/{SCHEMA_NAME}/app_data/csv_uploads"
CHECKPOINT_PATH = f"/Volumes/{CATALOG_NAME}/{SCHEMA_NAME}/working_data/autoloader_checkpoints"
ERROR_PATH = f"/Volumes/{CATALOG_NAME}/{SCHEMA_NAME}/working_data/csv_load_errors"

# Set catalog context
spark.sql(f"USE CATALOG {CATALOG_NAME}")
spark.sql(f"USE SCHEMA {SCHEMA_NAME}")

print("=" * 80)
print("AUTO LOADER CONFIGURATION")
print("=" * 80)
print(f"Monitoring path: {CSV_UPLOAD_PATH}")
print(f"Checkpoint path: {CHECKPOINT_PATH}")
print(f"Error path: {ERROR_PATH}")
print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Table Mapping Configuration

# COMMAND ----------

# Map filenames to target tables
# The loader will match CSV filenames to table names
TABLE_LOAD_ORDER = [
    'ref_priority_levels',
    'ref_status_types',
    'ref_use_case_types',
    'ref_complexity_levels',
    'ref_dq_rule_types',
    'ref_business_domains',
    'ref_business_units',
    'ref_implementation_types',
    'ref_validation_rule_types',
    'source_systems',
    'use_case_master',
    'data_implementation',
    'use_case_implementation',
    'use_case_details',
    'functional_requirements',
    'nonfunctional_requirements',
    'stakeholders',
    'source_tables',
    'source_columns',
    'target_tables',
    'target_columns',
    'data_quality_rules',
    'transformation_rules',
    'dq_execution_log',
]

def get_table_for_file(filename: str) -> str:
    """Determine target table from filename"""
    base_name = filename.replace('.csv', '').lower()

    for table in TABLE_LOAD_ORDER:
        if table in base_name or base_name in table:
            return table

    return None

# COMMAND ----------

# MAGIC %md
# MAGIC ## Create Checkpoint Directory

# COMMAND ----------

# Create checkpoint directory
dbutils.fs.mkdirs(CHECKPOINT_PATH)
dbutils.fs.mkdirs(ERROR_PATH)
print(f"✅ Checkpoint directory ready: {CHECKPOINT_PATH}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Auto Loader Stream Function

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.types import StringType
import os

def process_csv_batch(batch_df, batch_id):
    """Process a batch of CSV files"""

    if batch_df.isEmpty():
        print(f"Batch {batch_id}: No new files")
        return

    # Get unique file paths in this batch
    file_paths = batch_df.select("_metadata.file_path").distinct().collect()

    print(f"\n{'='*80}")
    print(f"BATCH {batch_id}: Processing {len(file_paths)} files")
    print(f"{'='*80}")

    for row in file_paths:
        file_path = row["file_path"]
        filename = os.path.basename(file_path)

        # Determine target table
        target_table = get_table_for_file(filename)

        if not target_table:
            print(f"⚠️  Unknown file: {filename} - skipping")
            continue

        print(f"\n📄 Processing: {filename} -> {target_table}")

        try:
            # Read the specific file
            df = spark.read.option("header", "true").option("inferSchema", "true").csv(file_path)

            row_count = df.count()
            print(f"   Rows: {row_count}")

            # Add audit columns
            df = df.withColumn("created_at", F.current_timestamp())
            df = df.withColumn("updated_at", F.current_timestamp())
            df = df.withColumn("_source_file", F.lit(filename))
            df = df.withColumn("_load_batch_id", F.lit(batch_id))

            # Write to table
            full_table = f"{CATALOG_NAME}.{SCHEMA_NAME}.{target_table}"
            df.write.mode("append").saveAsTable(full_table)

            print(f"   ✅ Loaded {row_count} rows to {target_table}")

        except Exception as e:
            print(f"   ❌ Error: {str(e)}")

            # Log error
            error_log = f"{ERROR_PATH}/{filename}_{batch_id}.error"
            dbutils.fs.put(error_log, str(e), overwrite=True)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Option A: Manual Trigger (Run Once)
# MAGIC
# MAGIC Process all pending CSV files once.

# COMMAND ----------

def run_batch_load():
    """Process all CSV files in upload folder (batch mode)"""

    print("=" * 80)
    print("BATCH LOAD - Processing all CSV files")
    print("=" * 80)

    # List files
    try:
        files = dbutils.fs.ls(CSV_UPLOAD_PATH)
        csv_files = [f for f in files if f.name.endswith('.csv')]
    except Exception as e:
        print(f"⚠️  Could not list files: {e}")
        return

    if not csv_files:
        print("No CSV files found")
        return

    print(f"Found {len(csv_files)} CSV files")

    # Sort files by table load order for FK dependency handling
    def sort_key(f):
        table = get_table_for_file(f.name)
        if table in TABLE_LOAD_ORDER:
            return TABLE_LOAD_ORDER.index(table)
        return 999

    csv_files.sort(key=sort_key)

    # Process each file
    results = []
    for file in csv_files:
        filename = file.name
        target_table = get_table_for_file(filename)

        if not target_table:
            print(f"⚠️  Skipping unknown file: {filename}")
            continue

        print(f"\n📄 Loading: {filename} -> {target_table}")

        try:
            # Read CSV
            df = spark.read.option("header", "true").option("inferSchema", "true").csv(file.path)
            row_count = df.count()

            # Add audit columns
            df = df.withColumn("created_at", F.current_timestamp())
            df = df.withColumn("updated_at", F.current_timestamp())

            # Write to table
            full_table = f"{CATALOG_NAME}.{SCHEMA_NAME}.{target_table}"
            df.write.mode("append").saveAsTable(full_table)

            print(f"   ✅ {row_count} rows loaded")
            results.append({'file': filename, 'table': target_table, 'rows': row_count, 'status': 'SUCCESS'})

        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            results.append({'file': filename, 'table': target_table, 'rows': 0, 'status': 'FAILED', 'error': str(e)})

    # Summary
    print("\n" + "=" * 80)
    print("LOAD SUMMARY")
    print("=" * 80)
    success = sum(1 for r in results if r['status'] == 'SUCCESS')
    total_rows = sum(r['rows'] for r in results)
    print(f"Files processed: {len(results)}")
    print(f"Successful: {success}")
    print(f"Failed: {len(results) - success}")
    print(f"Total rows loaded: {total_rows}")
    print("=" * 80)

    return results

# Run the batch load
results = run_batch_load()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Option B: Streaming Auto Loader (Continuous)
# MAGIC
# MAGIC Set up a continuous stream that monitors for new files.
# MAGIC **Uncomment and run the cell below for continuous monitoring.**

# COMMAND ----------

# UNCOMMENT TO ENABLE CONTINUOUS FILE MONITORING
# ================================================
# This creates a streaming job that automatically processes new files.
# Run this as a Databricks Job for production use.

# def start_auto_loader_stream():
#     """Start continuous auto-loader stream"""
#
#     print("Starting Auto Loader stream...")
#     print(f"Monitoring: {CSV_UPLOAD_PATH}")
#     print("Press 'Cancel' to stop the stream.")
#
#     # Auto Loader stream
#     stream = (spark.readStream
#         .format("cloudFiles")
#         .option("cloudFiles.format", "csv")
#         .option("cloudFiles.schemaLocation", f"{CHECKPOINT_PATH}/schema")
#         .option("header", "true")
#         .option("inferSchema", "true")
#         .load(CSV_UPLOAD_PATH)
#         .writeStream
#         .foreachBatch(process_csv_batch)
#         .option("checkpointLocation", f"{CHECKPOINT_PATH}/data")
#         .trigger(availableNow=True)  # Change to processingTime="10 seconds" for continuous
#         .start()
#     )
#
#     return stream
#
# # Start the stream
# stream = start_auto_loader_stream()
# stream.awaitTermination()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Option C: Create Scheduled Job
# MAGIC
# MAGIC To automatically run this notebook when files are uploaded:
# MAGIC
# MAGIC 1. Go to **Workflows** in the Databricks sidebar
# MAGIC 2. Click **Create Job**
# MAGIC 3. Configure:
# MAGIC    - **Name**: NiData CSV Auto Loader
# MAGIC    - **Task**: This notebook (`04_Auto_Load_CSV.py`)
# MAGIC    - **Trigger**: File arrival OR Schedule (e.g., every 5 minutes)
# MAGIC    - **Cluster**: Select your cluster
# MAGIC 4. Click **Create**
# MAGIC
# MAGIC ### File Arrival Trigger (Recommended)
# MAGIC
# MAGIC In the job configuration:
# MAGIC - Trigger type: **File arrival**
# MAGIC - Path: `/Volumes/nidata_dev/use_cases/app_data/csv_uploads`
# MAGIC
# MAGIC This will automatically run the notebook whenever new files appear!

# COMMAND ----------

# MAGIC %md
# MAGIC ## Verify Loaded Data

# COMMAND ----------

# Check row counts
print("=" * 80)
print("TABLE ROW COUNTS")
print("=" * 80)

tables = spark.sql(f"SHOW TABLES IN {CATALOG_NAME}.{SCHEMA_NAME}").collect()

for table_row in tables:
    table_name = table_row['tableName']
    try:
        count = spark.sql(f"SELECT COUNT(*) as cnt FROM {CATALOG_NAME}.{SCHEMA_NAME}.{table_name}").collect()[0]['cnt']
        if count > 0:
            status = "✅"
        else:
            status = "⚪"
        print(f"{status} {table_name:45s} {count:10,d} rows")
    except Exception as e:
        print(f"⚠️  {table_name:45s} Error: {str(e)[:30]}")

print("=" * 80)
