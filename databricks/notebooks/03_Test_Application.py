# Databricks notebook source
# MAGIC %md
# MAGIC # NiData - Application Testing & Verification
# MAGIC
# MAGIC This notebook runs comprehensive tests to verify your NiData deployment.
# MAGIC
# MAGIC ## What This Notebook Tests
# MAGIC
# MAGIC 1. ✅ Database schema and tables
# MAGIC 2. ✅ Reference data integrity
# MAGIC 3. ✅ Foreign key relationships
# MAGIC 4. ✅ Volume accessibility (Unity Catalog)
# MAGIC 5. ✅ Sample data operations
# MAGIC 6. ✅ Application modules import correctly
# MAGIC
# MAGIC ## Test Results
# MAGIC
# MAGIC Each test section will show:
# MAGIC - ✅ PASS - Test succeeded
# MAGIC - ❌ FAIL - Test failed (see details)
# MAGIC - ⚠️  SKIP - Test skipped (not applicable)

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
# MAGIC ## Setup

# COMMAND ----------

import sys
import os
from datetime import datetime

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
    path_parts = notebook_path.split('/')
    base_path = '/'.join(path_parts[:-2])
    if not base_path.startswith('/Workspace'):
        databricks_base_path = '/Workspace' + base_path
    else:
        databricks_base_path = base_path

# Calculate repo root (parent of databricks folder)
repo_root_path = '/'.join(databricks_base_path.rstrip('/').split('/')[:-1])

# Paths for app modules and config
databricks_app_path = f"{databricks_base_path}/app"
docker_app_path = f"{repo_root_path}/docker/app"
docker_config_path = f"{repo_root_path}/docker/config"

# Detect Unity Catalog
unity_catalog_enabled = True
try:
    catalogs = spark.sql("SHOW CATALOGS").collect()
    # Set catalog context
    spark.sql(f"USE CATALOG {CATALOG_NAME}")
except:
    unity_catalog_enabled = False

# Schema prefix for queries - use full catalog.schema path
if unity_catalog_enabled:
    use_cases_schema = f"{CATALOG_NAME}.use_cases"
    reports_schema = f"{CATALOG_NAME}.reports"
    orchestration_schema = f"{CATALOG_NAME}.orchestration"
else:
    use_cases_schema = "hive_metastore.default"
    reports_schema = "hive_metastore.default"
    orchestration_schema = "hive_metastore.default"

print("=" * 80)
print("TEST CONFIGURATION")
print("=" * 80)
print(f"Test started: {datetime.now()}")
print(f"Environment: {ENVIRONMENT}")
print(f"Catalog: {CATALOG_NAME}")
print(f"Use cases schema: {use_cases_schema}")
print(f"Reports schema: {reports_schema}")
print(f"Orchestration schema: {orchestration_schema}")
print(f"Unity Catalog: {'Yes' if unity_catalog_enabled else 'No'}")
print(f"Databricks base path: {databricks_base_path}")
print(f"Repo root path: {repo_root_path}")
print("=" * 80)

# Test results tracker
test_results = []

def log_test(test_name, passed, message=""):
    """Log test result"""
    status = "✅ PASS" if passed else "❌ FAIL"
    test_results.append({
        'test': test_name,
        'passed': passed,
        'message': message
    })
    print(f"{status}: {test_name}")
    if message:
        print(f"   {message}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Test 1: Module Imports

# COMMAND ----------

print("=" * 80)
print("TEST 1: MODULE IMPORTS")
print("=" * 80)

# Add Databricks app path (primary for Databricks deployments)
if databricks_app_path not in sys.path:
    sys.path.insert(0, databricks_app_path)

# Also add Docker app path as fallback
if docker_app_path not in sys.path:
    sys.path.insert(0, docker_app_path)

print(f"Added to sys.path: {databricks_app_path}")
print(f"Added to sys.path: {docker_app_path}")

# Test imports - Databricks-specific modules
modules_to_test = [
    ('schema_setup_databricks', 'Databricks schema setup'),
    ('csv_bulk_loader_databricks', 'Databricks CSV loader'),
]

for module, description in modules_to_test:
    try:
        exec(f"import {module}")
        log_test(f"Import {description}", True)
    except ImportError as e:
        log_test(f"Import {description}", False, str(e))

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Test 2: Database Schema

# COMMAND ----------

print("\n" + "=" * 80)
print("TEST 2: DATABASE SCHEMA")
print("=" * 80)

# Expected tables
expected_tables = [
    'use_case_master',
    'functional_requirements',
    'nonfunctional_requirements',
    'source_systems',
    'source_tables',
    'target_tables',
    'data_quality_rules',
    'transformation_rules'
]

# Get actual tables
try:
    tables_df = spark.sql(f"SHOW TABLES IN {use_cases_schema}")
    actual_tables = [row['tableName'] for row in tables_df.collect()]

    # Check each expected table
    for table in expected_tables:
        exists = table in actual_tables
        log_test(f"Table exists: {table}", exists)

    log_test("Schema deployment", len(actual_tables) > 0, f"{len(actual_tables)} tables found")

except Exception as e:
    log_test("Schema deployment", False, str(e))

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Test 3: Reference Data

# COMMAND ----------

print("\n" + "=" * 80)
print("TEST 3: REFERENCE DATA")
print("=" * 80)

reference_tables = {
    'ref_priority_levels': 5,      # Expected at least 5 priorities
    'ref_status_types': 5,         # Expected at least 5 statuses
    'ref_data_types': 10,          # Expected at least 10 data types
    'ref_requirement_types': 3,    # Expected at least 3 requirement types
}

for table, min_rows in reference_tables.items():
    try:
        count = spark.sql(f"SELECT COUNT(*) as cnt FROM {use_cases_schema}.{table}").collect()[0]['cnt']
        passed = count >= min_rows
        log_test(
            f"Reference data: {table}",
            passed,
            f"{count} rows (expected >= {min_rows})"
        )
    except Exception as e:
        log_test(f"Reference data: {table}", False, str(e))

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Test 4: Foreign Key Relationships

# COMMAND ----------

print("\n" + "=" * 80)
print("TEST 4: FOREIGN KEY RELATIONSHIPS")
print("=" * 80)

# Test that reference data can be joined
try:
    # This query should work if foreign keys are properly set up
    test_query = f"""
    SELECT
        ucm.use_case_id,
        ucm.use_case_name,
        p.priority_name,
        s.status_name
    FROM {use_cases_schema}.use_case_master ucm
    LEFT JOIN {use_cases_schema}.ref_priority_levels p ON ucm.priority_code = p.priority_code
    LEFT JOIN {use_cases_schema}.ref_status_types s ON ucm.status_code = s.status_code
    LIMIT 1
    """
    result = spark.sql(test_query).collect()
    log_test("Foreign key joins", True, "Reference joins work correctly")

except Exception as e:
    log_test("Foreign key joins", False, str(e))

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Test 5: Volumes (Unity Catalog Only)

# COMMAND ----------

print("\n" + "=" * 80)
print("TEST 5: VOLUMES")
print("=" * 80)

if unity_catalog_enabled:
    # Check for volumes
    expected_volumes = ['app_data', 'working_data']

    try:
        volumes_df = spark.sql(f"SHOW VOLUMES IN {CATALOG_NAME}.use_cases")
        actual_volumes = [row['volume_name'] for row in volumes_df.collect()]

        for volume in expected_volumes:
            exists = volume in actual_volumes
            log_test(f"Volume exists: {volume}", exists)

    except Exception as e:
        log_test("Volumes", False, str(e))

    # Test volume write access
    try:
        test_path = f"/Volumes/{CATALOG_NAME}/use_cases/app_data/test_file.txt"
        dbutils.fs.put(test_path, "test content", overwrite=True)
        dbutils.fs.rm(test_path)
        log_test("Volume write access", True, "Can write to volumes")
    except Exception as e:
        log_test("Volume write access", False, str(e))

else:
    log_test("Volumes", None, "⚠️  SKIP - Unity Catalog not enabled")

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Test 6: Insert Sample Data

# COMMAND ----------

print("\n" + "=" * 80)
print("TEST 6: DATA OPERATIONS")
print("=" * 80)

# Test insert
try:
    test_id = f"TEST_UC_{datetime.now().strftime('%Y%m%d%H%M%S')}"

    insert_sql = f"""
    INSERT INTO {use_cases_schema}.use_case_master
    (use_case_id, use_case_name, priority_code, status_code, business_domain, created_date, created_by)
    VALUES (
        '{test_id}',
        'Test Use Case - Automated Test',
        'HIGH',
        'DRAFT',
        'Testing',
        current_timestamp(),
        current_user()
    )
    """
    spark.sql(insert_sql)
    log_test("Insert data", True, f"Inserted test record: {test_id}")

except Exception as e:
    log_test("Insert data", False, str(e))

# Test select
try:
    select_sql = f"SELECT * FROM {use_cases_schema}.use_case_master WHERE use_case_id = '{test_id}'"
    result = spark.sql(select_sql).collect()

    if len(result) > 0:
        log_test("Select data", True, "Can read inserted data")
    else:
        log_test("Select data", False, "Inserted record not found")

except Exception as e:
    log_test("Select data", False, str(e))

# Test update
try:
    update_sql = f"""
    UPDATE {use_cases_schema}.use_case_master
    SET status_code = 'ACTIVE'
    WHERE use_case_id = '{test_id}'
    """
    spark.sql(update_sql)
    log_test("Update data", True, "Can update data")

except Exception as e:
    log_test("Update data", False, str(e))

# Test delete
try:
    delete_sql = f"DELETE FROM {use_cases_schema}.use_case_master WHERE use_case_id = '{test_id}'"
    spark.sql(delete_sql)
    log_test("Delete data", True, "Can delete data")

except Exception as e:
    log_test("Delete data", False, str(e))

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Test 7: Application Configuration

# COMMAND ----------

print("\n" + "=" * 80)
print("TEST 7: APPLICATION CONFIGURATION")
print("=" * 80)

# Test Databricks config file first (preferred)
databricks_config_path = f"{databricks_base_path}/config/config.{ENVIRONMENT}.yaml"

try:
    import yaml

    # Try Databricks config path first
    try:
        with open(databricks_config_path, 'r') as f:
            config = yaml.safe_load(f)
            log_test("Databricks config file", True, f"Found at {databricks_config_path}")
    except FileNotFoundError:
        # Fall back to Docker config path
        docker_config_file = f"{docker_config_path}/config.{ENVIRONMENT}.yaml"
        with open(docker_config_file, 'r') as f:
            config = yaml.safe_load(f)
            log_test("Docker config file", True, f"Found at {docker_config_file}")

except Exception as e:
    log_test("Config files", False, str(e))

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Test Summary

# COMMAND ----------

print("\n" + "=" * 80)
print("TEST SUMMARY")
print("=" * 80)
print(f"Test completed: {datetime.now()}\n")

# Calculate statistics
total_tests = len(test_results)
passed_tests = sum(1 for t in test_results if t['passed'])
failed_tests = sum(1 for t in test_results if t['passed'] == False)
skipped_tests = sum(1 for t in test_results if t['passed'] is None)

print(f"Total tests: {total_tests}")
print(f"✅ Passed: {passed_tests}")
print(f"❌ Failed: {failed_tests}")
print(f"⚠️  Skipped: {skipped_tests}")

if failed_tests == 0:
    print("\n🎉 ALL TESTS PASSED! Your NiData deployment is working correctly.")
else:
    print(f"\n⚠️  {failed_tests} test(s) failed. Review the failures above.")

print("=" * 80)

# Display detailed results
print("\nDETAILED RESULTS:\n")
for result in test_results:
    status = "✅ PASS" if result['passed'] else ("⚠️  SKIP" if result['passed'] is None else "❌ FAIL")
    print(f"{status:10s} {result['test']}")
    if result['message']:
        print(f"           {result['message']}")

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Next Steps
# MAGIC
# MAGIC ### If all tests passed ✅
# MAGIC
# MAGIC Your NiData deployment is ready! You can now:
# MAGIC
# MAGIC 1. **Deploy Streamlit App**
# MAGIC    - Go to: Workspace → Apps → Create App
# MAGIC    - Select: `/Repos/<username>/NiData/docker/app/streamlit_app.py`
# MAGIC
# MAGIC 2. **Load Your Data**
# MAGIC    - Use notebook: `02_Load_CSV_Data`
# MAGIC    - Upload your CSV files
# MAGIC
# MAGIC 3. **Set Up Workflows**
# MAGIC    - Create scheduled jobs for automated ETL
# MAGIC    - See: `/databricks/workflows/`
# MAGIC
# MAGIC ### If tests failed ❌
# MAGIC
# MAGIC 1. Review the failure messages above
# MAGIC 2. Re-run notebook `01_Deploy_Schema` if schema tests failed
# MAGIC 3. Check permissions if volume/write tests failed
# MAGIC 4. Contact support if issues persist
