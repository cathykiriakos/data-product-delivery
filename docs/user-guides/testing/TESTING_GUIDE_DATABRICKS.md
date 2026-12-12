# NiData Testing Guide - Databricks Personal Workspace

## Overview
This guide walks you through testing NiData in your personal Databricks workspace.

---

## Prerequisites

### Required Access
- ✅ Databricks workspace with Unity Catalog enabled
- ✅ CREATE CATALOG privilege (or existing catalog)
- ✅ Ability to create notebooks
- ✅ Ability to create secrets (optional but recommended)

### Files Needed from GitHub
You can access your GitHub repo directly from Databricks:
- Option 1: Use Databricks Repos (recommended)
- Option 2: Upload files manually
- Option 3: Clone using Git in Databricks

---

## Option 1: Using Databricks Repos (RECOMMENDED)

### Step 1: Connect Your GitHub Repository

1. **In Databricks workspace, go to:**
   - Workspace → Repos → Add Repo

2. **Configure the repo:**
   ```
   Git repository URL: https://github.com/cathykiriakos/NiData
   Git provider: GitHub
   Repository name: NiData
   ```

3. **Authenticate:**
   - Use GitHub personal access token
   - Or use SSH key (if configured)

4. **Click "Create Repo"**
   - Your entire NiData project will now be in Databricks!

### Step 2: Navigate to Your Repo
```
Workspace → Repos → NiData
```

You should see all your files:
```
NiData/
├── schema_setup.py
├── csv_bulk_loader.py
├── agent_orchestration.py
├── tableau_integration.py
├── streamlit_app.py
├── config.yaml
├── config.dev.yaml
├── config.prod.yaml
├── agent_prompts/
└── requirements.txt
```

---

## Step 3: Set Up Configuration

### Create Your Personal Config

1. **In your NiData repo, create a new file:**
   ```
   Right-click on repo → Create → File
   Name: config.personal.yaml
   ```

2. **Add your personal settings:**
   ```yaml
   # NiData Personal Configuration
   # For testing in personal Databricks workspace
   
   # Platform Configuration
   platform:
     type: "databricks"
     version: "2.0"
   
   # Database Configuration
   database:
     catalog: "nidata_personal"  # Your personal catalog
     schemas:
       use_cases: "use_cases"
       reports: "reports"
       orchestration: "orchestration"
     
     # Table properties
     table_properties:
       enable_cdf: false  # Disable for faster testing
       auto_optimize_write: false
       auto_compact: false
       allow_column_defaults: true
   
   # Application Settings
   application:
     name: "NiData"
     page_title: "NiData - Use Case Capture"
     total_steps: 9
   
   # Logging
   logging:
     level: "DEBUG"
     format: "text"
     output:
       - console
   
   # Feature Flags
   features:
     enable_streamlit_app: true
     enable_csv_upload: true
     enable_agent_framework: false  # Start with false
     enable_tableau_integration: false  # Start with false
   ```

3. **Add to .gitignore** (so personal config doesn't get committed):
   ```
   # In .gitignore, add:
   config.personal.yaml
   *.personal.yaml
   ```

---

## Step 4: Test Schema Setup

### Create a Test Notebook

1. **Create new notebook in your repo:**
   ```
   Right-click → Create → Notebook
   Name: test_schema_setup
   ```

2. **Notebook Code:**

```python
# COMMAND ----------
# MAGIC %md
# MAGIC # Test 1: Schema Setup
# MAGIC Testing NiData schema deployment in personal workspace

# COMMAND ----------
# Install dependencies if needed
%pip install pyyaml

# COMMAND ----------
# Import the schema setup
import sys
sys.path.insert(0, '/Workspace/Repos/{your_username}/NiData')

from schema_setup import SchemaSetup

# COMMAND ----------
# MAGIC %md
# MAGIC ## Step 1: Initialize Schema Setup

# COMMAND ----------
# Initialize with personal config
setup = SchemaSetup(
    config_path='/Workspace/Repos/{your_username}/NiData/config.yaml',
    environment='personal'  # Will look for config.personal.yaml
)

# COMMAND ----------
# MAGIC %md
# MAGIC ## Step 2: Create Catalog (or verify it exists)

# COMMAND ----------
# Test catalog creation (won't drop existing)
success = setup.create_catalog(drop_existing=False)
print(f"Catalog creation: {'✅ Success' if success else '❌ Failed'}")

# COMMAND ----------
# MAGIC %md
# MAGIC ## Step 3: Create Schemas

# COMMAND ----------
success = setup.create_schemas()
print(f"Schema creation: {'✅ Success' if success else '❌ Failed'}")

# COMMAND ----------
# MAGIC %md
# MAGIC ## Step 4: Create Volumes

# COMMAND ----------
success = setup.create_volumes()
print(f"Volume creation: {'✅ Success' if success else '❌ Failed'}")

# COMMAND ----------
# MAGIC %md
# MAGIC ## Step 5: Verify Deployment

# COMMAND ----------
results = setup.verify_deployment()

print("Verification Results:")
for check, status in results.items():
    status_icon = "✅" if status else "❌"
    print(f"{status_icon} {check}: {status}")

# COMMAND ----------
# MAGIC %md
# MAGIC ## Step 6: Check What Was Created

# COMMAND ----------
# MAGIC %sql
# MAGIC -- Show all catalogs
# MAGIC SHOW CATALOGS

# COMMAND ----------
# MAGIC %sql
# MAGIC -- Use your catalog
# MAGIC USE CATALOG nidata_personal;
# MAGIC SHOW SCHEMAS;

# COMMAND ----------
# MAGIC %sql
# MAGIC -- Check volumes
# MAGIC USE SCHEMA use_cases;
# MAGIC SHOW VOLUMES;

# COMMAND ----------
# MAGIC %md
# MAGIC ## ✅ If all checks pass, schema setup is working!
```

### Run the Notebook

1. **Attach to cluster:**
   - Use your personal cluster
   - Runtime: DBR 13.3 LTS or higher

2. **Run all cells** (Ctrl+Shift+Enter or Run All)

3. **Expected Output:**
   ```
   ✅ Catalog creation: Success
   ✅ Schema creation: Success
   ✅ Volume creation: Success
   
   Verification Results:
   ✅ catalog_exists: True
   ✅ schemas_exist: True
   ✅ volumes_exist: True
   ```

---

## Step 5: Test CSV Bulk Loader

### Create CSV Test Data

1. **Create a test CSV file:**
   - In Databricks, go to: Data → Create Table → Upload File
   - Or use notebook to create test data

2. **Notebook for CSV Testing:**

```python
# COMMAND ----------
# MAGIC %md
# MAGIC # Test 2: CSV Bulk Loader

# COMMAND ----------
# Create test CSV data
import pandas as pd
from datetime import date

# Sample use case data
test_data = pd.DataFrame({
    'use_case_name': ['Test Data Ingestion Pipeline'],
    'business_domain': ['IT'],
    'priority': ['MEDIUM'],
    'use_case_type': ['NEW_INGESTION'],
    'business_owner': ['Cathy Kiriakos'],
    'technical_owner': ['Data Engineering Team'],
    'expected_go_live_date': [date.today().isoformat()],
    'description': ['Test use case for validating the NiData platform functionality and CSV upload capabilities.'],
    'business_justification': ['Required for testing the NiData system before production deployment. Validates end-to-end workflow.']
})

print("Test data created:")
display(test_data)

# COMMAND ----------
# Save to volume
csv_path = '/Volumes/nidata_personal/use_cases/app_data/csv_uploads/use_case_master.csv'

# Create directory if doesn't exist
dbutils.fs.mkdirs('/Volumes/nidata_personal/use_cases/app_data/csv_uploads/')

# Save CSV
test_data.to_csv(f'/dbfs{csv_path}', index=False)
print(f"✅ Saved test CSV to: {csv_path}")

# COMMAND ----------
# Verify file exists
files = dbutils.fs.ls('/Volumes/nidata_personal/use_cases/app_data/csv_uploads/')
for file in files:
    print(f"📄 {file.name} - {file.size} bytes")

# COMMAND ----------
# Import CSV loader
from csv_bulk_loader import CSVBulkLoader

# Initialize
loader = CSVBulkLoader(
    config_path='/Workspace/Repos/{your_username}/NiData/config.yaml',
    environment='personal'
)

# COMMAND ----------
# Execute load
results = loader.bulk_load()

print("\nLoad Results:")
print(f"✅ Successful files: {len(results['successful_files'])}")
print(f"❌ Failed files: {len(results['failed_files'])}")
print(f"📊 Rows loaded: {results['rows_loaded']}")
```

---

## Step 6: Test Streamlit App (Optional)

### Deploy Streamlit in Databricks

1. **Create new app.py in your repo:**

```python
# app.py
import sys
sys.path.insert(0, '/Workspace/Repos/{your_username}/NiData')

from streamlit_app import NiDataApp

if __name__ == "__main__":
    app = NiDataApp()
    app.run()
```

2. **Create Databricks App:**
   - Go to: Apps → Create App
   - Source: app.py from your repo
   - Cluster: Your personal cluster
   - Click "Create"

3. **Access the app:**
   - Databricks will provide a URL
   - Test the 9-step wizard

---

## Common Issues & Solutions

### Issue 1: Permission Denied for CREATE CATALOG

**Error:**
```
Permission denied: CREATE CATALOG
```

**Solution:**
```sql
-- Option 1: Use existing catalog
-- Update config.personal.yaml:
database:
  catalog: "main"  # Use main catalog instead

-- Option 2: Request permission from admin
-- Contact your Databricks admin for CREATE CATALOG privilege

-- Option 3: Use your user catalog
database:
  catalog: "your_email_prefix"  # e.g., "ckiriakos"
```

### Issue 2: Module Not Found

**Error:**
```
ModuleNotFoundError: No module named 'yaml'
```

**Solution:**
```python
# In first cell of notebook:
%pip install pyyaml pandas
dbutils.library.restartPython()
```

### Issue 3: File Not Found

**Error:**
```
FileNotFoundError: config.personal.yaml
```

**Solution:**
```python
# Use absolute path
setup = SchemaSetup(
    config_path='/Workspace/Repos/cathy.kiriakos@company.com/NiData/config.yaml',
    environment='personal'
)
```

### Issue 4: Volumes Not Available

**Error:**
```
Volumes are not enabled in this workspace
```

**Solution:**
```yaml
# In config.personal.yaml, disable volumes:
features:
  use_volumes: false

# Use DBFS instead:
csv_loader:
  upload_path: "dbfs:/nidata/uploads"
  error_log_path: "dbfs:/nidata/errors"
```

---

## Testing Checklist

Use this checklist to track your testing:

### Schema Setup
- [ ] Repository cloned/connected to Databricks
- [ ] config.personal.yaml created
- [ ] Catalog created (or using existing)
- [ ] Schemas created (use_cases, reports, orchestration)
- [ ] Volumes created (or DBFS alternative)
- [ ] Verification passed

### CSV Loading
- [ ] Test CSV file created
- [ ] File uploaded to correct location
- [ ] CSV loader initialized
- [ ] Data loaded successfully
- [ ] Can query loaded data

### Optional: Streamlit
- [ ] app.py created
- [ ] Databricks App deployed
- [ ] Can access UI
- [ ] Form submission works

---

## Viewing Your Data

### Check loaded data:

```sql
-- Use your catalog
USE CATALOG nidata_personal;
USE SCHEMA use_cases;

-- View tables
SHOW TABLES;

-- Query data
SELECT * FROM use_case_master LIMIT 10;

-- Check reference data
SELECT * FROM ref_priority_levels;
SELECT * FROM ref_status_types;
```

---

## Next Steps After Testing

Once everything works in your personal workspace:

1. **Document any issues** you encountered
2. **Note any config changes** needed
3. **Test with real data** (small sample)
4. **Prepare for deployment** to shared workspace

---

## Getting Help

### If you get stuck:

1. **Check the logs:**
   ```python
   # In notebook
   import logging
   logging.basicConfig(level=logging.DEBUG)
   ```

2. **Verify your paths:**
   ```python
   import os
   print("Current directory:", os.getcwd())
   print("Files available:", os.listdir('.'))
   ```

3. **Check Databricks documentation:**
   - Unity Catalog: https://docs.databricks.com/unity-catalog/
   - Repos: https://docs.databricks.com/repos/
   - Apps: https://docs.databricks.com/apps/

---

## Quick Reference Commands

```python
# View config
import yaml
with open('config.personal.yaml') as f:
    config = yaml.safe_load(f)
print(config)

# Test connection
from pyspark.sql import SparkSession
spark = SparkSession.builder.getOrCreate()
print(spark.sql("SELECT current_user()").collect())

# List catalogs
spark.sql("SHOW CATALOGS").show()

# List schemas
spark.sql("USE CATALOG nidata_personal")
spark.sql("SHOW SCHEMAS").show()
```

---

**Ready to test in Databricks! Start with the schema setup notebook and work through each step.** 🚀
