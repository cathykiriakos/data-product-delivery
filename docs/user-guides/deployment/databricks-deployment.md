# NiData Databricks Solution

This directory contains the Databricks-native deployment of NiData, optimized for the Databricks Lakehouse Platform with Unity Catalog.

## 📁 Directory Structure

```
databricks/
├── notebooks/             # Databricks notebooks (START HERE!)
│   ├── 00_Getting_Started.py      # Setup and verification
│   ├── 01_Deploy_Schema.py        # Schema deployment
│   ├── 02_Load_CSV_Data.py        # CSV data loading
│   └── 03_Test_Application.py     # Deployment testing
├── workflows/            # Databricks Jobs definitions
│   └── nidata_etl_workflow.json   # Complete ETL workflow
├── sql/                  # Unity Catalog DDL scripts
│   └── 01_create_catalog.sql      # Catalog setup
├── config/               # Databricks-specific configurations
│   └── config.databricks.yaml     # Databricks settings
└── README.md             # This file
```

## 🎯 Overview

The Databricks solution leverages:

- **Unity Catalog** - Centralized data governance
- **Delta Lake** - ACID transactions and time travel
- **Foundation Models** - Built-in LLM access for AI agents
- **Databricks Jobs** - Automated workflow orchestration
- **Streamlit Apps** - Native app hosting on Databricks
- **Change Data Feed** - Audit trail and compliance

## ✨ Key Advantages

### vs. Docker Solution

| Feature | Databricks | Docker |
|---------|------------|--------|
| **Compute** | Auto-scaling serverless | Fixed containers |
| **Storage** | Unity Catalog + Delta | PostgreSQL |
| **AI/ML** | Built-in Foundation Models | External API keys required |
| **Governance** | Unity Catalog lineage | Manual tracking |
| **Cost Model** | Pay-per-use | Fixed infrastructure |
| **Scalability** | Unlimited | Hardware constrained |
| **Maintenance** | Managed service | Self-managed |

## 🚀 Quick Start (5 Minutes)

### Step 1: Add Repository to Databricks Repos

**This is the most important step!** You need to clone this Git repository into your Databricks workspace.

1. **In Databricks UI**, click on **Repos** in the left sidebar (or go to **Workspace** → **Repos**)

2. **Click "Add Repo"** button

3. **Fill in the details**:
   - **Git repository URL**: `https://github.com/cathykiriakos/NiData`
   - **Git provider**: GitHub
   - **Repository name**: NiData (auto-filled)
   - **Branch**: `claude/fix-databricks-git-folder-A5kVz` (or `main` for stable release)

4. **Click "Create Repo"**

5. **Your repository will be cloned to**: `/Repos/<your-username>/NiData`

**✅ Verification**: You should now see the NiData folder in your Repos with all files.

### Step 2: Open the Getting Started Notebook

1. **Navigate to**: `/Repos/<your-username>/NiData/databricks/notebooks/`

2. **Open**: `00_Getting_Started.py`

3. **Follow the instructions** in the notebook

That's it! The notebook will guide you through the rest of the setup.

## 📝 Alternative: Manual Setup

If you prefer manual setup, follow these steps:

### 1. Create Unity Catalog (Optional)

Unity Catalog is not available on Community Edition. If you have Unity Catalog, run:

**SQL Script**: `/databricks/sql/01_create_catalog.sql`

Or create manually:
```sql
CREATE CATALOG IF NOT EXISTS nidata_dev;
CREATE SCHEMA IF NOT EXISTS nidata_dev.use_cases;
CREATE VOLUME IF NOT EXISTS nidata_dev.use_cases.app_data;
```

### 2. Deploy Schema

**Open notebook**: `/databricks/notebooks/01_Deploy_Schema.py`

This will:
- Create all tables in Unity Catalog (or Hive metastore for Community Edition)
- Load reference data
- Create volumes for file storage
- Verify deployment

### 3. Load Your Data

**Open notebook**: `/databricks/notebooks/02_Load_CSV_Data.py`

Upload CSV files and load them into tables.

### 4. Test Everything

**Open notebook**: `/databricks/notebooks/03_Test_Application.py`

Runs comprehensive tests to verify your deployment.

### 5. Deploy Streamlit App (Optional)

1. Go to **Workspace** → **Apps** → **Create App**
2. Select file: `/Repos/<your-username>/NiData/docker/app/streamlit_app.py`
3. Click **Deploy**

### 6. Schedule Workflows (Optional)

Create a Databricks Job using the workflow definition:

**File**: `/databricks/workflows/nidata_etl_workflow.json`

Or create manually:
1. Go to **Workflows** → **Create Job**
2. Add tasks pointing to the notebooks above
3. Configure schedule

## 📊 Unity Catalog Structure

```
Catalog: nidata_prod (or nidata_dev)
│
├── use_cases (schema)
│   ├── use_case_master (Delta table)
│   ├── functional_requirements
│   ├── nonfunctional_requirements
│   ├── data_quality_rules
│   ├── transformation_rules
│   ├── source_systems
│   ├── source_tables
│   ├── stakeholders
│   ├── app_data (volume)
│   │   └── csv_uploads/
│   └── working_data (volume)
│       └── csv_load_errors/
│
├── reports (schema)
│   ├── report_catalog
│   └── report_lineage
│
└── orchestration (schema)
    ├── agent_executions
    ├── agent_artifacts
    └── workflow_state
```

## 💰 Cost Optimization Strategies

### Zero-Cost Development

1. **Community Edition**:
   - Limited to single-node clusters
   - Good for testing basic workflows
   - **Cost: FREE**

2. **Serverless SQL Warehouses**:
   - First 10 DBUs free per month
   - Auto-suspend after 10 minutes
   - **Cost: ~$0.22/DBU after free tier**

3. **Job Clusters**:
   - Spin up only when needed
   - Terminate after completion
   - Use spot instances
   - **Cost: 50-70% cheaper than all-purpose**

### Low-Cost Testing (< $5/month)

```python
# Use smallest cluster configuration
cluster_config = {
    "spark_version": "14.3.x-scala2.12",
    "node_type_id": "i3.xlarge",  # Smallest instance
    "num_workers": 0,              # Single-node mode
    "autotermination_minutes": 10,
    "spark_conf": {
        "spark.databricks.delta.preview.enabled": "true"
    }
}
```

### Best Practices

1. **Notebook Development**:
   - Use Databricks Community Edition
   - Develop on small sample data
   - Test locally with Docker first

2. **Job Execution**:
   - Use spot instances (50% savings)
   - Auto-terminate after 10 min idle
   - Schedule jobs during off-peak hours

3. **Storage Optimization**:
   - Enable auto-optimize
   - Use appropriate partitioning
   - Set retention periods on tables

4. **Compute Selection**:
   ```
   Development:  Serverless SQL (free tier)
   Testing:      Job cluster - Single node
   Production:   Job cluster - Multi-node with autoscaling
   ```

### Cost Monitoring

```sql
-- Check compute costs
SELECT * FROM system.billing.usage
WHERE usage_date >= current_date() - 7
ORDER BY usage_date DESC;

-- Monitor storage
SELECT
    catalog_name,
    schema_name,
    table_name,
    num_files,
    size_in_bytes / 1024 / 1024 / 1024 AS size_gb
FROM system.information_schema.tables
WHERE catalog_name = 'nidata_prod';
```

## 🧪 Testing on Databricks

### Development Workflow

1. **Local Development** (Docker - FREE):
   ```bash
   cd ../docker
   docker-compose --profile development up
   ```

2. **Test with Sample Data** (Community Edition - FREE):
   - Upload sample CSVs (< 10 rows)
   - Run transformations
   - Validate outputs

3. **Integration Testing** (Job Cluster - $0.50/hour):
   - Run on small data subset
   - Terminate immediately after
   - Use spot instances

4. **Production Deployment** (Scheduled):
   - Configure autoscaling
   - Set cost alerts
   - Monitor usage

### Sample Test Data

Create minimal test data:

```python
# Generate 10-row test CSV
import pandas as pd

test_data = pd.DataFrame({
    'use_case_id': [f'UC_TEST_{i:03d}' for i in range(10)],
    'use_case_name': [f'Test Use Case {i}' for i in range(10)],
    'priority_code': ['HIGH', 'MEDIUM'] * 5,
    # ... other columns
})

test_data.to_csv('/Volumes/nidata_dev/use_cases/app_data/csv_uploads/test_use_case_master.csv')
```

## 🔄 CI/CD Pipeline

### Databricks Asset Bundles

```yaml
# databricks.yml
bundle:
  name: nidata

resources:
  jobs:
    nidata_etl:
      name: "NiData ETL Pipeline"
      tasks:
        - task_key: schema_setup
          notebook_task:
            notebook_path: /Repos/nidata/schema_setup
        - task_key: csv_load
          notebook_task:
            notebook_path: /Repos/nidata/csv_bulk_loader
          depends_on:
            - task_key: schema_setup
```

Deploy:
```bash
databricks bundle deploy --target dev
databricks bundle deploy --target prod
```

## 📈 Monitoring & Observability

### Built-in Monitoring

1. **Job Runs**:
   - Workflows UI shows execution history
   - Email notifications on failure
   - Slack integration available

2. **Query Performance**:
   - SQL Warehouse query history
   - Execution plans
   - Performance insights

3. **Data Quality**:
   - Delta Live Tables expectations
   - Custom quality checks in orchestration schema

### Custom Monitoring

```sql
-- Monitor AI agent costs
SELECT
    DATE_TRUNC('day', execution_start_time) AS date,
    agent_name,
    COUNT(*) AS executions,
    SUM(tokens_used) AS total_tokens,
    SUM(cost_usd) AS total_cost
FROM nidata_prod.orchestration.agent_executions
WHERE execution_start_time >= CURRENT_DATE - 30
GROUP BY 1, 2
ORDER BY 1 DESC, 3 DESC;
```

## 🔐 Security & Governance

### Unity Catalog Permissions

```sql
-- Grant read access to use case viewers
GRANT USE CATALOG ON CATALOG nidata_prod TO `use_case_viewers`;
GRANT USE SCHEMA ON SCHEMA nidata_prod.use_cases TO `use_case_viewers`;
GRANT SELECT ON SCHEMA nidata_prod.use_cases TO `use_case_viewers`;

-- Grant write access to ETL users
GRANT MODIFY ON SCHEMA nidata_prod.use_cases TO `etl_users`;
```

### Row-Level Security

```sql
-- Create secure view with row filtering
CREATE VIEW nidata_prod.use_cases.my_use_cases AS
SELECT * FROM nidata_prod.use_cases.use_case_master
WHERE created_by = current_user();
```

## 📚 Additional Resources

- [Databricks Documentation](https://docs.databricks.com/)
- [Unity Catalog Guide](https://docs.databricks.com/data-governance/unity-catalog/index.html)
- [Delta Lake Documentation](https://docs.delta.io/)
- [Databricks SQL Reference](https://docs.databricks.com/sql/language-manual/index.html)

## 🆚 When to Use Databricks vs. Docker

### Choose Databricks if:
- ✅ You need enterprise-scale data processing
- ✅ You want managed infrastructure
- ✅ You need built-in governance (Unity Catalog)
- ✅ You have variable/unpredictable workloads
- ✅ You want integrated ML/AI capabilities

### Choose Docker if:
- ✅ You need full infrastructure control
- ✅ You want fixed, predictable costs
- ✅ You have on-premises requirements
- ✅ Your data volumes are small-medium
- ✅ You prefer self-managed solutions

## 🤝 Support

For Databricks-specific issues:
1. Check Databricks workspace logs
2. Review Unity Catalog permissions
3. Consult Databricks documentation
4. Contact Databricks support (if enterprise)
