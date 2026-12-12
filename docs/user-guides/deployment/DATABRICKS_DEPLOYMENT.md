# Databricks Deployment Guide for NiData

Complete step-by-step guide for deploying NiData on Databricks with cost optimization strategies.

---

## 📋 Table of Contents

1. [Prerequisites](#prerequisites)
2. [Cost-Free Development Setup](#cost-free-development-setup)
3. [Unity Catalog Setup](#unity-catalog-setup)
4. [Code Deployment](#code-deployment)
5. [Configuration](#configuration)
6. [Schema Deployment](#schema-deployment)
7. [BI Metadata Intelligence Setup](#bi-metadata-intelligence-setup) ⭐ NEW
8. [Streamlit App Deployment](#streamlit-app-deployment)
9. [Job Scheduling](#job-scheduling)
10. [Cost Optimization](#cost-optimization)
11. [Monitoring & Maintenance](#monitoring--maintenance)

---

## Prerequisites

### Option 1: Community Edition (FREE)
- **Cost:** $0
- **Best for:** Learning, testing, small datasets
- **Limitations:** Single-node clusters only, no Unity Catalog
- **Sign up:** https://community.cloud.databricks.com

### Option 2: Trial Account (14 days FREE)
- **Cost:** $0 for 14 days, then pay-as-you-go
- **Best for:** Full feature testing, production evaluation
- **Features:** Unity Catalog, multi-node clusters, all features
- **Sign up:** https://databricks.com/try-databricks

### Option 3: Enterprise Account
- **Cost:** Variable based on usage
- **Best for:** Production deployments
- **Features:** Full enterprise features, SLA, support

### Required Permissions
- Workspace access
- Create catalog permissions (Unity Catalog)
- Create cluster permissions
- Create jobs permissions
- Repos access

---

## Cost-Free Development Setup

### Step 1: Use Databricks Community Edition

**Advantages:**
- ✅ Completely FREE
- ✅ Perfect for development and testing
- ✅ 15 GB cluster memory
- ✅ Unlimited notebooks

**Limitations:**
- ⚠️ Single-node clusters only (no distributed processing)
- ⚠️ No Unity Catalog (use standard Hive metastore)
- ⚠️ Limited to 1 cluster at a time
- ⚠️ Auto-terminates after 2 hours of inactivity

**When to use:**
- Initial development and testing
- Learning Databricks features
- Validating code before production deployment
- Small dataset testing (< 10GB)

### Step 2: Develop Locally First (Recommended)

**Cost:** $0

1. **Use Docker for development:**
   ```bash
   cd docker
   docker-compose --profile development up -d
   ```

2. **Test everything locally:**
   - Schema setup
   - CSV loading
   - Streamlit app
   - AI agents

3. **Only deploy to Databricks when ready:**
   - Reduces compute costs
   - Faster iteration
   - No waiting for clusters to start

**Expected savings:** 90% reduction in Databricks costs during development

---

## Unity Catalog Setup

### Understanding Unity Catalog

Unity Catalog is Databricks' unified governance solution for data and AI assets. It provides:
- Centralized access control
- Data lineage tracking
- Fine-grained permissions
- Audit logging

**Note:** Not available in Community Edition. Use Hive metastore instead.

### Step 1: Create Catalog

```sql
-- Create catalog for NiData
CREATE CATALOG IF NOT EXISTS nidata_dev
COMMENT 'NiData development environment';

-- For production
CREATE CATALOG IF NOT EXISTS nidata_prod
COMMENT 'NiData production environment';
```

### Step 2: Create Schemas

```sql
USE CATALOG nidata_dev;

-- Use cases schema
CREATE SCHEMA IF NOT EXISTS use_cases
COMMENT 'Use case management and requirements';

-- Reports schema
CREATE SCHEMA IF NOT EXISTS reports
COMMENT 'Report metadata and lineage';

-- Orchestration schema
CREATE SCHEMA IF NOT EXISTS orchestration
COMMENT 'Workflow and agent execution tracking';
```

### Step 3: Create Volumes (for file storage)

```sql
USE CATALOG nidata_dev;
USE SCHEMA use_cases;

-- Volume for CSV uploads
CREATE VOLUME IF NOT EXISTS app_data
COMMENT 'Application data and CSV uploads';

-- Volume for working data
CREATE VOLUME IF NOT EXISTS working_data
COMMENT 'Working data and temporary files';
```

### Step 4: Set Permissions

```sql
-- Grant usage to developers
GRANT USE CATALOG ON CATALOG nidata_dev TO `developers`;
GRANT USE SCHEMA ON SCHEMA nidata_dev.use_cases TO `developers`;
GRANT SELECT ON SCHEMA nidata_dev.use_cases TO `developers`;

-- Grant modify to ETL service account
GRANT MODIFY ON SCHEMA nidata_dev.use_cases TO `etl_service_account`;

-- View current permissions
SHOW GRANTS ON CATALOG nidata_dev;
```

---

## Code Deployment

### Method 1: Databricks Repos (Recommended)

**Advantages:**
- Git integration
- Version control
- Easy updates
- Collaboration

**Steps:**

1. **Add Repository:**
   ```
   Workspace → Repos → Add Repo
   ```

2. **Configure:**
   - Git URL: `https://github.com/cathykiriakos/NiData`
   - Branch: `claude/organize-repo-structure-EF3L5`
   - Path: `/Repos/<your-username>/nidata`

3. **Pull latest changes:**
   ```
   Right-click repo → Pull
   ```

### Method 2: File Upload

**For Community Edition:**

1. **Create directory structure:**
   ```
   Workspace → Create → Folder → nidata
   ```

2. **Upload files:**
   - Upload each `.py` file from `docker/app/`
   - Upload configuration files from `docker/config/`

### Method 3: Databricks CLI

```bash
# Install Databricks CLI
pip install databricks-cli

# Configure authentication
databricks configure --token

# Upload files
databricks fs cp -r docker/app/ dbfs:/FileStore/nidata/app/
databricks fs cp -r docker/config/ dbfs:/FileStore/nidata/config/
```

---

## Configuration

### Step 1: Update config.yaml for Databricks

Create a Databricks-specific configuration:

```yaml
# databricks/config/config.databricks.yaml
platform:
  type: "databricks"
  version: "14.3"

database:
  catalog: "nidata_dev"  # or nidata_prod
  schemas:
    use_cases: "use_cases"
    reports: "reports"
    orchestration: "orchestration"
  table_properties:
    enable_cdf: true  # Change Data Feed for audit
    auto_optimize_write: true
    auto_compact: true
    delta_optimizer_enabled: true

application:
  name: "NiData"
  page_title: "NiData - Data Ingestion Use Case Capture"
  page_icon: "🎯"

agents:
  model:
    name: "databricks-meta-llama-3-3-70b-instruct"
    endpoint: "databricks-meta-llama-3-3-70b-instruct"
    temperature: 0.3
    max_tokens: 2000
  costs:
    # Foundation Model pricing
    input_tokens: 0.80   # per million tokens
    output_tokens: 0.80
  logging:
    log_to_unity_catalog: true
    log_table: "orchestration.agent_execution_log"
  retry:
    max_attempts: 5
    exponential_backoff: true

csv_loader:
  upload_path: "/Volumes/{catalog}/{schema}/app_data/csv_uploads"
  error_log_path: "/Volumes/{catalog}/{schema}/working_data/csv_load_errors"
  validation:
    check_foreign_keys: true
    check_required_columns: true
    max_error_rows: 100

tableau:
  connection_method: "hybrid"
  rest_api:
    api_version: "3.19"
    rate_limit_per_hour: 100

features:
  enable_streamlit_app: true
  enable_csv_upload: true
  enable_agent_framework: true
  enable_tableau_integration: true
  enable_auto_lineage: true
  enable_impact_analysis: true

logging:
  level: "INFO"
  format: "json"
  output: ["console", "unity_catalog"]
  audit_retention_days: 2555  # 7 years for compliance
```

### Step 2: Create Databricks Secrets

```bash
# Create secret scope
databricks secrets create-scope --scope nidata-secrets

# Add secrets
databricks secrets put --scope nidata-secrets --key postgres-password
databricks secrets put --scope nidata-secrets --key openai-api-key
databricks secrets put --scope nidata-secrets --key tableau-password

# List secrets
databricks secrets list --scope nidata-secrets
```

**In notebooks, access secrets:**
```python
from pyspark.dbutils import DBUtils
dbutils = DBUtils(spark)

postgres_password = dbutils.secrets.get(scope="nidata-secrets", key="postgres-password")
```

---

## Schema Deployment

### Step 1: Create Notebook for Schema Setup

Create a new notebook: `deploy_schema.py`

```python
# Databricks notebook source
# MAGIC %md
# MAGIC # NiData Schema Deployment
# MAGIC Deploy database schema to Unity Catalog

# COMMAND ----------
# Import schema setup module
import sys
sys.path.append('/Workspace/Repos/<your-username>/nidata/docker/app')

from schema_setup import SchemaSetup

# COMMAND ----------
# Initialize schema setup
setup = SchemaSetup(
    config_path='/Workspace/Repos/<your-username>/nidata/docker/config/config.yaml',
    environment='dev'
)

# COMMAND ----------
# Deploy schema (⚠️ Set drop_existing=True carefully!)
result = setup.full_deployment(drop_existing=False)

if result:
    print("✅ Schema deployment successful!")
else:
    print("❌ Schema deployment failed. Check logs.")

# COMMAND ----------
# Verify deployment
spark.sql("SHOW TABLES IN nidata_dev.use_cases").display()

# COMMAND ----------
# Check reference data
spark.sql("SELECT * FROM nidata_dev.use_cases.ref_priority_levels").display()
spark.sql("SELECT * FROM nidata_dev.use_cases.ref_status_types").display()
```

### Step 2: Create Cluster Configuration

**For Development (Minimal Cost):**
```json
{
  "cluster_name": "nidata-dev",
  "spark_version": "14.3.x-scala2.12",
  "node_type_id": "i3.xlarge",
  "num_workers": 0,
  "autotermination_minutes": 10,
  "spark_conf": {
    "spark.databricks.delta.preview.enabled": "true",
    "spark.sql.adaptive.enabled": "true"
  },
  "cluster_source": "UI"
}
```

**Cost:** ~$0.15/hour with auto-termination

### Step 3: Run Schema Deployment

1. Attach notebook to cluster
2. Run all cells
3. Verify tables are created

---

## BI Metadata Intelligence Setup

### Overview

NiData now supports direct metadata extraction from Tableau and Power BI platforms, enabling:

- Automated extraction of calculated fields, DAX measures, and LOD expressions
- Knowledge graph integration for lineage and impact analysis
- PII detection with configurable masking strategies
- Gold Layer reconciliation testing

### Step 1: Create BI Metadata Secrets

```bash
# Tableau PostgreSQL credentials
databricks secrets put --scope nidata-secrets --key tableau-pg-host
databricks secrets put --scope nidata-secrets --key tableau-pg-password

# Power BI credentials
databricks secrets put --scope nidata-secrets --key powerbi-workspace-connection
databricks secrets put --scope nidata-secrets --key powerbi-client-secret
```

### Step 2: Configure BI Database Connections

Add to your configuration file:

```yaml
# config.databricks.yaml
bi_metadata:
  enabled: true

  tableau:
    connection_method: "postgres"  # Options: postgres, rest_api, hybrid
    postgres:
      host_secret: "tableau-pg-host"
      port: 8060
      database: "workgroup"
      username: "readonly"
      password_secret: "tableau-pg-password"
    extraction:
      extract_calculated_fields: true
      extract_datasources: true
      extract_workbooks: true
      extract_visualizations: true

  powerbi:
    connection_method: "xmla"  # Options: xmla, azure_sql, rest_api
    xmla:
      workspace_connection_secret: "powerbi-workspace-connection"
      datasets:
        - "Sales Analytics"
        - "Finance Dashboard"
    extraction:
      extract_dax_measures: true
      extract_tables: true
      extract_relationships: true

  pii_detection:
    enabled: true
    auto_mask: true
    default_strategy: "HASH"
    field_overrides:
      email: "TOKENIZE"
      ssn: "REDACT"
      credit_card: "TOKENIZE"
```

### Step 3: Deploy BI Metadata Schema

Create a notebook to deploy BI metadata tables:

```python
# Databricks notebook source
# MAGIC %md
# MAGIC # Deploy BI Metadata Schema

# COMMAND ----------
# Read and execute BI schema
with open('/Workspace/Repos/username/nidata/docker/docker/bi_metadata_schema.sql', 'r') as f:
    schema_sql = f.read()

# Replace placeholders
catalog = "nidata_dev"
schema = "bi_metadata"

# Execute statements
for statement in schema_sql.split(';'):
    if statement.strip():
        formatted = statement.format(catalog=catalog, schema=schema)
        spark.sql(formatted)

print("✅ BI Metadata schema deployed")

# COMMAND ----------
# Verify tables
spark.sql(f"SHOW TABLES IN {catalog}.{schema}").display()
```

### Step 4: Run BI Metadata Extraction

Create a notebook for BI metadata extraction:

```python
# Databricks notebook source
# MAGIC %md
# MAGIC # BI Metadata Extraction

# COMMAND ----------
import sys
sys.path.append('/Workspace/Repos/username/nidata/docker/app')

from bi_database_connectors import BIMetadataDiscoveryService
from pyspark.dbutils import DBUtils
dbutils = DBUtils(spark)

# COMMAND ----------
# Initialize discovery service
discovery = BIMetadataDiscoveryService()

# COMMAND ----------
# Tableau PostgreSQL extraction
tableau_config = {
    "host": dbutils.secrets.get("nidata-secrets", "tableau-pg-host"),
    "port": 8060,
    "database": "workgroup",
    "username": "readonly",
    "password": dbutils.secrets.get("nidata-secrets", "tableau-pg-password")
}

tableau_metadata = discovery.discover_from_tableau_postgres(**tableau_config)
print(f"✅ Extracted {len(tableau_metadata.calculated_fields)} calculated fields")
print(f"✅ Extracted {len(tableau_metadata.datasources)} datasources")

# COMMAND ----------
# Power BI XMLA extraction
powerbi_config = {
    "workspace_connection_string": dbutils.secrets.get("nidata-secrets", "powerbi-workspace-connection"),
    "dataset_name": "Sales Analytics"
}

powerbi_metadata = discovery.discover_from_powerbi_xmla(**powerbi_config)
print(f"✅ Extracted {len(powerbi_metadata.calculated_fields)} DAX measures")

# COMMAND ----------
# Load to Unity Catalog
catalog = "nidata_dev"
schema = "bi_metadata"

# Convert to DataFrame and save
calc_fields_df = spark.createDataFrame([f.__dict__ for f in tableau_metadata.calculated_fields])
calc_fields_df.write.mode("overwrite").saveAsTable(f"{catalog}.{schema}.bi_calculated_fields")

print("✅ BI metadata loaded to Unity Catalog")
```

### Step 5: Initialize Knowledge Graph

```python
# Databricks notebook source
# MAGIC %md
# MAGIC # Initialize Knowledge Graph

# COMMAND ----------
from graph_query_layer import GraphQueryLayer, NodeType, EdgeType

# Initialize graph
graph = GraphQueryLayer(
    connection_string=f"databricks://{catalog}.graph"
)

# COMMAND ----------
# Load BI metadata into graph
def load_bi_to_graph(metadata, graph):
    """Load BI metadata into knowledge graph"""

    # Add datasource nodes
    for ds in metadata.datasources:
        graph.add_node(
            node_id=f"DS_{ds.datasource_id}",
            node_type=NodeType.DATA_SOURCE,
            properties={
                "name": ds.name,
                "database": ds.database_name,
                "connection_type": ds.connection_type
            }
        )

    # Add calculated field nodes
    for cf in metadata.calculated_fields:
        graph.add_node(
            node_id=f"CF_{cf.field_id}",
            node_type=NodeType.CALCULATED_FIELD,
            properties={
                "name": cf.name,
                "formula": cf.formula,
                "calculation_type": cf.calculation_type
            }
        )

        # Add edges to source fields
        for ref in cf.referenced_fields:
            graph.add_edge(
                source_id=f"CF_{cf.field_id}",
                target_id=f"COL_{ref}",
                edge_type=EdgeType.DERIVED_FROM
            )

    return graph

graph = load_bi_to_graph(tableau_metadata, graph)
print("✅ Knowledge graph initialized")

# COMMAND ----------
# Test multi-hop impact analysis
from graph_query_layer import ChangeType

impact = graph.assess_impact(
    node_id="TABLE_customers",
    change_type=ChangeType.SCHEMA_CHANGE,
    max_hops=5
)

print(f"Impacted nodes: {len(impact.affected_nodes)}")
print(f"Risk score: {impact.risk_score}")
```

### Step 6: Configure Enhanced Agents

Update agent configuration to use BI context:

```yaml
# config.databricks.yaml (continued)
agents:
  enhanced_mode: true
  bi_context:
    enabled: true
    include_calculated_fields: true
    include_lineage: true
  pii_detection:
    enabled: true
    scan_on_requirements_analysis: true
  graph_context:
    enabled: true
    max_traversal_hops: 5
```

### Step 7: Run Enhanced Workflow

```python
# Databricks notebook source
# MAGIC %md
# MAGIC # Run BI-Enhanced Workflow

# COMMAND ----------
from bi_enhanced_orchestration import BIEnhancedOrchestrator, WorkflowContext

# Initialize orchestrator
orchestrator = BIEnhancedOrchestrator(
    config_path='/Workspace/Repos/username/nidata/docker/config/config.databricks.yaml',
    environment='dev'
)

# COMMAND ----------
# Create workflow context
context = WorkflowContext(
    use_case_id="UC-001",
    use_case_name="Customer Analytics Migration",
    description="Migrate customer analytics from legacy system"
)

# COMMAND ----------
# Execute with BI database connections
result = orchestrator.execute(
    context=context,
    bi_database_connections=[
        {
            "type": "tableau_postgres",
            "host": dbutils.secrets.get("nidata-secrets", "tableau-pg-host"),
            "port": 8060,
            "database": "workgroup",
            "username": "readonly",
            "password": dbutils.secrets.get("nidata-secrets", "tableau-pg-password")
        }
    ]
)

print(f"Workflow completed: {result.status}")
print(f"Extracted BI metadata: {result.bi_metadata_count}")
print(f"PII fields detected: {result.pii_fields_detected}")
```

### Troubleshooting BI Integration

#### Issue: Cannot connect to Tableau PostgreSQL

**Problem:** Connection refused or timeout

**Solution:**
1. Verify Tableau Server allows external PostgreSQL connections
2. Check firewall rules (port 8060)
3. Verify readonly user has been created:
   ```sql
   -- On Tableau Server PostgreSQL
   CREATE USER readonly WITH PASSWORD 'your_password';
   GRANT CONNECT ON DATABASE workgroup TO readonly;
   GRANT SELECT ON ALL TABLES IN SCHEMA public TO readonly;
   ```

#### Issue: Power BI XMLA connection fails

**Problem:** Authentication error or dataset not found

**Solution:**
1. Verify Premium/PPU workspace
2. Enable XMLA endpoint in workspace settings
3. Check service principal permissions:
   ```powershell
   # Grant workspace access
   Add-PowerBIWorkspaceUser -Id <workspace-id> -AccessRight Admin -PrincipalType App -Identifier <app-id>
   ```

#### Issue: PII detection missing patterns

**Problem:** Sensitive fields not detected

**Solution:**
Update configuration with custom patterns:
```yaml
pii_detection:
  custom_patterns:
    employee_id: ['emp_id', 'employee_number', 'staff_id']
    national_id: ['national_id', 'id_number', 'identity']
```

---

## Streamlit App Deployment

### Option 1: Databricks Apps (Serverless - Recommended)

**Advantages:**
- Serverless (no cluster management)
- Auto-scaling
- Built-in authentication
- Easy deployment

**Steps:**

1. **Open App Editor:**
   ```
   Workspace → Apps → Create App
   ```

2. **Select Streamlit app:**
   ```
   File: /Repos/<your-username>/nidata/docker/app/streamlit_app.py
   ```

3. **Configure app:**
   - Name: `nidata-web-ui`
   - Compute: Serverless (recommended) or select cluster
   - Environment variables: Set from secrets

4. **Deploy:**
   ```
   Click "Deploy"
   ```

5. **Access:**
   ```
   Apps → nidata-web-ui → Open
   ```

### Option 2: Community Edition (File Upload)

Since Community Edition doesn't support Databricks Apps:

1. **Create notebook:**
   ```python
   # Run Streamlit in notebook
   %pip install streamlit

   import subprocess
   import sys

   subprocess.run([
       sys.executable, "-m", "streamlit", "run",
       "/Workspace/nidata/streamlit_app.py",
       "--server.port=8501"
   ])
   ```

2. **Access via port forwarding** (if using Databricks Connect)

---

## Job Scheduling

### Create Databricks Workflow

**File:** `databricks/workflows/nidata_etl.json`

```json
{
  "name": "NiData ETL Pipeline",
  "email_notifications": {
    "on_failure": ["your-email@company.com"]
  },
  "timeout_seconds": 3600,
  "max_concurrent_runs": 1,
  "tasks": [
    {
      "task_key": "schema_setup",
      "description": "Ensure schema is up to date",
      "notebook_task": {
        "notebook_path": "/Repos/username/nidata/deploy_schema",
        "source": "WORKSPACE"
      },
      "job_cluster_key": "auto_scaling_cluster",
      "timeout_seconds": 600
    },
    {
      "task_key": "csv_loader",
      "description": "Load CSV files",
      "depends_on": [{"task_key": "schema_setup"}],
      "python_wheel_task": {
        "package_name": "nidata",
        "entry_point": "csv_bulk_loader",
        "parameters": ["--environment", "prod"]
      },
      "job_cluster_key": "auto_scaling_cluster",
      "timeout_seconds": 1800
    },
    {
      "task_key": "tableau_sync",
      "description": "Sync Tableau metadata",
      "depends_on": [{"task_key": "csv_loader"}],
      "python_wheel_task": {
        "package_name": "nidata",
        "entry_point": "tableau_integration",
        "parameters": ["--environment", "prod"]
      },
      "job_cluster_key": "auto_scaling_cluster",
      "timeout_seconds": 1200
    }
  ],
  "job_clusters": [
    {
      "job_cluster_key": "auto_scaling_cluster",
      "new_cluster": {
        "spark_version": "14.3.x-scala2.12",
        "node_type_id": "i3.xlarge",
        "autoscale": {
          "min_workers": 1,
          "max_workers": 4
        },
        "autotermination_minutes": 10
      }
    }
  ],
  "schedule": {
    "quartz_cron_expression": "0 0 2 * * ?",
    "timezone_id": "America/New_York",
    "pause_status": "UNPAUSED"
  }
}
```

**Deploy via CLI:**
```bash
databricks jobs create --json-file databricks/workflows/nidata_etl.json
```

---

## Cost Optimization

### FREE Development Options

#### 1. Community Edition
- **Cost:** $0
- **Use for:** Development, testing, learning
- **Limitations:** Single-node, 2-hour auto-termination

#### 2. Serverless SQL (Free Tier)
- **Cost:** First 10 DBUs free per month
- **Use for:** SQL queries, data exploration
- **Perfect for:** Schema queries, data validation

### Low-Cost Production Strategies

#### 1. Job Clusters vs All-Purpose Clusters

**All-Purpose Cluster:**
- Cost: $0.40-0.80/DBU
- Use: Interactive development

**Job Cluster:**
- Cost: $0.10-0.20/DBU (50-75% cheaper!)
- Use: Scheduled jobs, production ETL

**Savings:** Up to 75%

#### 2. Spot Instances

```json
{
  "aws_attributes": {
    "first_on_demand": 1,
    "availability": "SPOT_WITH_FALLBACK",
    "spot_bid_price_percent": 100
  }
}
```

**Savings:** 50-70%

#### 3. Auto-Termination

```json
{
  "autotermination_minutes": 10
}
```

**Savings:** Prevents idle cluster costs

#### 4. Single-Node Mode (Development)

```json
{
  "num_workers": 0,
  "custom_tags": {
    "ResourceClass": "SingleNode"
  }
}
```

**Savings:** 50% (no worker nodes)

### Cost Monitoring

```sql
-- View compute usage
SELECT
    usage_date,
    sku_name,
    usage_quantity,
    usage_unit,
    list_prices.default AS cost_per_unit
FROM system.billing.usage
WHERE usage_date >= current_date() - 30
    AND sku_name LIKE '%DBU%'
ORDER BY usage_date DESC;

-- Storage costs
SELECT
    catalog_name,
    schema_name,
    SUM(size_in_bytes) / 1024 / 1024 / 1024 AS size_gb,
    COUNT(*) AS table_count
FROM system.information_schema.tables
WHERE catalog_name = 'nidata_prod'
GROUP BY catalog_name, schema_name;
```

### Budget Alerts

Set up budget alerts in Databricks:
```
Account Console → Usage → Budgets → Create Budget
```

Recommended thresholds:
- **Development:** $50/month
- **Testing:** $100/month
- **Production:** Based on workload

---

## Monitoring & Maintenance

### 1. Job Monitoring

**View job runs:**
```
Workflows → Jobs → nidata_etl → Runs
```

**Email alerts:**
```json
{
  "email_notifications": {
    "on_start": [],
    "on_success": ["team@company.com"],
    "on_failure": ["oncall@company.com", "team@company.com"]
  }
}
```

### 2. Data Quality Monitoring

```sql
-- Monitor data quality execution
SELECT
    DATE_TRUNC('day', execution_timestamp) AS date,
    COUNT(*) AS executions,
    AVG(pass_rate) AS avg_pass_rate,
    SUM(records_failed) AS total_failures
FROM nidata_prod.use_cases.dq_execution_log
WHERE execution_timestamp >= CURRENT_DATE - 30
GROUP BY DATE_TRUNC('day', execution_timestamp)
ORDER BY date DESC;
```

### 3. AI Agent Cost Tracking

```sql
-- Track AI agent usage and costs
SELECT
    DATE_TRUNC('day', execution_start_time) AS date,
    agent_name,
    COUNT(*) AS executions,
    SUM(tokens_used) AS total_tokens,
    SUM(cost_usd) AS total_cost,
    AVG(execution_duration_ms) / 1000 AS avg_duration_sec
FROM nidata_prod.orchestration.agent_executions
WHERE execution_start_time >= CURRENT_DATE - 30
    AND execution_status = 'SUCCESS'
GROUP BY DATE_TRUNC('day', execution_start_time), agent_name
ORDER BY date DESC, total_cost DESC;
```

### 4. Storage Optimization

```sql
-- Optimize Delta tables
OPTIMIZE nidata_prod.use_cases.use_case_master;
OPTIMIZE nidata_prod.use_cases.functional_requirements;

-- Vacuum old files (>7 days)
VACUUM nidata_prod.use_cases.use_case_master RETAIN 168 HOURS;
```

---

## Migration Path: Docker → Databricks

### Phase 1: Parallel Development
1. Develop on Docker (FREE)
2. Test locally with sample data
3. Validate all features

### Phase 2: Initial Databricks Setup
1. Use Community Edition (FREE)
2. Deploy schema
3. Test with small datasets
4. Validate Databricks-specific features

### Phase 3: Production Deployment
1. Create Unity Catalog
2. Deploy with job clusters (low cost)
3. Enable monitoring
4. Gradual rollout

### Estimated Costs

**Development (Months 1-3):**
- Docker development: $0
- Community Edition testing: $0
- **Total: $0**

**Testing (Month 4):**
- Serverless SQL: $0 (free tier)
- Job cluster testing: ~$20
- **Total: ~$20**

**Production (Month 5+):**
- Job clusters: $100-500/month (depends on usage)
- Serverless apps: $50-200/month
- Storage: $20-50/month
- **Total: $170-750/month**

---

## Troubleshooting

### Issue: Import Errors

**Problem:** `ModuleNotFoundError`

**Solution:**
```python
import sys
sys.path.append('/Workspace/Repos/username/nidata/docker/app')
```

### Issue: Unity Catalog Permissions

**Problem:** `ACCESS_DENIED`

**Solution:**
```sql
-- Grant necessary permissions
GRANT USE CATALOG ON CATALOG nidata_dev TO `user@company.com`;
GRANT CREATE ON SCHEMA nidata_dev.use_cases TO `user@company.com`;
```

### Issue: High Costs

**Problem:** Unexpected Databricks charges

**Solution:**
1. Check for idle clusters: `Compute → Terminate All`
2. Enable auto-termination: 10 minutes
3. Use job clusters instead of all-purpose
4. Review budget alerts

### Issue: Slow Performance

**Problem:** Queries taking too long

**Solution:**
```sql
-- Enable optimization
ALTER TABLE nidata_prod.use_cases.use_case_master
SET TBLPROPERTIES (
  'delta.autoOptimize.optimizeWrite' = 'true',
  'delta.autoOptimize.autoCompact' = 'true'
);

-- Partition large tables
ALTER TABLE nidata_prod.use_cases.use_case_master
REORGANIZE PARTITION (business_domain);
```

---

## Next Steps

1. ✅ Set up Databricks workspace (Community or Trial)
2. ✅ Deploy code via Repos
3. ✅ Create Unity Catalog structure
4. ✅ Run schema deployment
5. ✅ Deploy Streamlit app
6. ✅ Set up monitoring
7. ✅ Configure cost alerts
8. ✅ Schedule production jobs

---

## Resources

- [Databricks Documentation](https://docs.databricks.com/)
- [Unity Catalog Guide](https://docs.databricks.com/data-governance/unity-catalog/)
- [Delta Lake Best Practices](https://docs.delta.io/latest/best-practices.html)
- [Cost Management](https://docs.databricks.com/administration-guide/account-settings/usage.html)

---

**Questions?** Refer to the main [Databricks README](README.md) or contact your Databricks administrator.
