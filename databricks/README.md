# NiData - Databricks Solution

This directory contains the **Databricks-native** implementation of NiData, optimized for Unity Catalog and Delta Lake. It is **one concrete instantiation** of the abstract platform model described in the root `README.md`. Here, the Compute Engine is Databricks Runtime / Spark, the Storage Layer is Unity Catalog (Delta Lake), the Governance Control Plane uses Unity Catalog `TBLPROPERTIES`, and the Orchestration Engine is Databricks Workflows. All agent logic, governance policies, and RACI rules are platform-agnostic and shared across deployments. To extend to a new platform, add a YAML config block and implement the `_init_databricks()` pattern for the new target — no agent or governance code changes are required.

> **Note**: This is a separate deployment from the Docker/PostgreSQL version. They share the same business logic but use platform-optimized implementations with different SQL syntax and configuration. See `SOLUTION_ARCHITECTURE.md` for differences.

## Directory Structure

```
databricks/
├── app/                          # Databricks-specific Python modules
│   ├── schema_setup_databricks.py  # Schema deployment for Unity Catalog
│   ├── multi_agent_delivery.py     # 7-agent delivery pipeline (NEW)
│   ├── artifact_formatter.py       # SQL/Markdown/Python formatters (NEW)
│   ├── feedback_loop.py            # Miss Analysis mechanism (NEW)
│   └── streamlit_artifact_viewer.py # Artifact viewer (NEW)
│
├── config/                       # Databricks configuration files
│   ├── config.dev.yaml           # Development environment config
│   ├── config.databricks.yaml    # Base config (includes delivery_agents)
│   └── config.prod.yaml          # Production environment config (create as needed)
│
├── prompts/                      # AI agent system prompts (NEW)
│   ├── assessment_discovery.txt    # Assessment & Discovery Agent
│   ├── data_architect.txt          # Data Architect Agent
│   ├── data_modeling.txt           # Data Modeling Agent
│   ├── senior_data_engineering.txt # Senior Data Engineering Agent
│   ├── quality_engineering.txt     # Quality Engineering Agent
│   ├── bsa_agent.txt               # BSA Agent
│   └── review_summary.txt          # Review & Summary Agent
│
├── notebooks/                    # Databricks notebooks
│   ├── 00_Getting_Started.py     # Environment setup and verification
│   ├── 01_Deploy_Schema.py       # Schema and table deployment
│   ├── 02_Load_CSV_Data.py       # CSV data loading
│   └── 03_Test_Application.py    # Deployment verification
│
├── sql/                          # SQL definitions
│   ├── 01_create_catalog.sql     # Unity Catalog setup
│   ├── 02_seed_reference_data.sql # Reference data (MERGE statements)
│   └── schema_databricks.sql     # Table definitions (Delta Lake)
│
├── utils/                        # Utility modules
│   └── path_helper.py            # Path handling for Git folders
│
└── workflows/                    # Job definitions
    └── nidata_etl_workflow.json  # Scheduled ETL workflow
```

## Key Features

### Databricks-Native Design

- **Unity Catalog Integration**: Full support for catalog, schema, and volume management
- **Delta Lake Tables**: All tables created as Delta format with proper properties
- **Change Data Feed (CDF)**: Enabled on all tables for audit trails
- **Auto-Optimize**: Automatic write optimization and file compaction
- **Deletion Vectors**: Faster delete operations
- **Column Comments**: Full metadata documentation on all columns
- **Table Comments**: Descriptive comments on all tables

### Table Properties

All tables are created with these Delta Lake properties:

```sql
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.deletionVectors.enabled' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.feature.allowColumnDefaults' = 'supported'
)
```

## Quick Start

### Prerequisites

1. Databricks workspace with Unity Catalog enabled
2. Permission to create catalogs, schemas, and tables
3. Git integration configured in Databricks

### Step 1: Clone Repository

Clone the NiData repository to your Databricks workspace:

1. Go to **Repos** in your Databricks workspace
2. Click **Add Repo**
3. Enter the repository URL
4. Click **Create Repo**

### Step 2: Configure Environment

Edit `databricks/config/config.dev.yaml`:

```yaml
# Update the schema_sql_path with your username
schema_setup:
  schema_sql_path: "/Workspace/Users/YOUR_EMAIL/NiData/databricks/sql/schema_databricks.sql"
```

### Step 3: Deploy Schema

1. Open notebook `databricks/notebooks/01_Deploy_Schema.py`
2. Attach to a cluster with Unity Catalog access
3. Run all cells

The notebook will:
- Create the `nidata_dev` catalog
- Create three schemas: `use_cases`, `reports`, `orchestration`
- Create all 26+ tables with Delta Lake properties
- Seed reference data
- Create volumes for file storage

### Step 4: Verify Deployment

Run `databricks/notebooks/03_Test_Application.py` to verify:
- All tables exist
- Reference data is populated
- Volumes are accessible

## Configuration

### config.dev.yaml Structure

```yaml
# Platform settings
platform:
  type: "databricks"
  version: "14.3"

# Database/Unity Catalog
database:
  catalog: "nidata_dev"
  schemas:
    use_cases: "use_cases"      # Main schema
    reports: "reports"          # Report catalog
    orchestration: "orchestration"  # Agent tracking

# Schema setup - IMPORTANT: Update with your path!
schema_setup:
  schema_sql_path: "/Workspace/Users/your.email@company.com/NiData/databricks/sql/schema_databricks.sql"
  seed_data_path: "/Workspace/Users/your.email@company.com/NiData/databricks/sql/02_seed_reference_data.sql"
```

### Key Configuration Options

| Setting | Description | Default |
|---------|-------------|---------|
| `database.catalog` | Unity Catalog name | `nidata_dev` |
| `database.schemas.use_cases` | Use case tables schema | `use_cases` |
| `database.schemas.reports` | Report tables schema | `reports` |
| `database.schemas.orchestration` | Agent tables schema | `orchestration` |
| `schema_setup.schema_sql_path` | Path to DDL file | Required |

## Database Schema

### Schema Overview

| Schema | Purpose | Tables |
|--------|---------|--------|
| `use_cases` | Core business tables | 20+ tables |
| `reports` | Report catalog and lineage | 2 tables |
| `orchestration` | Agent execution tracking | 5 tables |

### Core Tables

**Use Case Management:**
- `use_case_master` - Central use case entity
- `use_case_details` - Extended metadata
- `functional_requirements` - Functional requirements
- `nonfunctional_requirements` - NFRs (performance, security)

**Data Lineage:**
- `source_systems` - Source system registry
- `source_tables` - Source table metadata
- `source_columns` - Column-level documentation
- `target_tables` - Target table definitions
- `target_columns` - Target column definitions
- `transformation_rules` - Source-to-target mappings

**Data Quality:**
- `data_quality_rules` - DQ rule definitions
- `dq_execution_log` - DQ execution history

**Reference Data:**
- `ref_priority_levels` - Priority levels (Critical, High, etc.)
- `ref_status_types` - Workflow statuses
- `ref_use_case_types` - Use case types
- `ref_complexity_levels` - Complexity ratings
- `ref_dq_rule_types` - DQ rule categories
- `ref_business_domains` - Business domains

## Differences from Docker Solution

| Feature | Databricks Solution | Docker Solution |
|---------|---------------------|-----------------|
| Database | Unity Catalog (Delta Lake) | PostgreSQL |
| SQL Syntax | Databricks SQL | PostgreSQL |
| Table Format | Delta Lake | PostgreSQL tables |
| Indexes | Not supported | Supported |
| Foreign Keys | Enforced in application | Enforced in database |
| CDF/Audit | Delta CDF | Trigger-based |
| Comments | Table/column COMMENT | PostgreSQL comments |

### SQL Syntax Differences

**Databricks (this solution):**
```sql
CREATE TABLE my_table (
    id STRING NOT NULL COMMENT 'Primary key',
    name STRING COMMENT 'Display name',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
)
USING DELTA
TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true');
```

**PostgreSQL (Docker solution):**
```sql
CREATE TABLE my_table (
    id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_my_table_name ON my_table(name);
```

## Troubleshooting

### Path Configuration Guide

Databricks workspaces can have different path structures depending on how you access files. This section helps you understand and configure paths correctly.

#### Understanding Databricks Paths

| Path Type | Format | Used For |
|-----------|--------|----------|
| **Notebook Path** | `/Users/email@company.com/NiData/...` | Notebook context (no `/Workspace` prefix) |
| **Workspace Path** | `/Workspace/Users/email@company.com/NiData/...` | Python file operations (`os.path`, `open()`) |
| **DBFS Path** | `/dbfs/...` or `dbfs:/...` | DBFS storage (NOT for Workspace files) |
| **Volume Path** | `/Volumes/catalog/schema/volume/...` | Unity Catalog Volumes |

#### How to Find Your Paths

**Step 1: Get your notebook path**
Run this in any Databricks notebook:
```python
notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
print(f"Notebook path: {notebook_path}")
# Example output: /Users/cathy.a.kiriakos@gmail.com/NiData/databricks/notebooks/01_Deploy_Schema
```

**Step 2: Calculate your base paths**
```python
import os

# Your notebook path (from Step 1)
notebook_path = "/Users/cathy.a.kiriakos@gmail.com/NiData/databricks/notebooks/01_Deploy_Schema"

# Split and go up 2 levels (removes notebooks/filename)
path_parts = notebook_path.split('/')
databricks_folder = '/'.join(path_parts[:-2])  # /Users/.../NiData/databricks

# Add /Workspace prefix for file operations
workspace_base = '/Workspace' + databricks_folder
print(f"Workspace base: {workspace_base}")
# Output: /Workspace/Users/cathy.a.kiriakos@gmail.com/NiData/databricks

# Your paths are then:
print(f"App path: {workspace_base}/app")
print(f"Config path: {workspace_base}/config")
print(f"SQL path: {workspace_base}/sql")
```

#### Common Path Structures

**Users Folder (most common):**
```
Notebook: /Users/your.email@company.com/NiData/databricks/notebooks/01_Deploy_Schema
Workspace: /Workspace/Users/your.email@company.com/NiData/databricks/
```

**Repos Folder (legacy):**
```
Notebook: /Repos/your.email@company.com/NiData/databricks/notebooks/01_Deploy_Schema
Workspace: /Workspace/Repos/your.email@company.com/NiData/databricks/
```

**Shared Folder:**
```
Notebook: /Shared/NiData/databricks/notebooks/01_Deploy_Schema
Workspace: /Workspace/Shared/NiData/databricks/
```

#### Manual Path Override

If automatic path detection fails, you can override paths manually in the notebook. Add this cell **before** the path detection cell:

```python
# ============================================================================
# MANUAL PATH OVERRIDE (uncomment and edit if automatic detection fails)
# ============================================================================
# MANUAL_OVERRIDE = True
# DATABRICKS_BASE = "/Workspace/Users/your.email@company.com/NiData/databricks"
# ============================================================================
```

Then modify the path detection to check for the override:
```python
if 'MANUAL_OVERRIDE' in dir() and MANUAL_OVERRIDE:
    databricks_workspace_path = DATABRICKS_BASE
    print(f"Using manual override: {databricks_workspace_path}")
else:
    # ... automatic detection code ...
```

### Common Issues

**1. "Public DBFS root is disabled" Error**
```
java.lang.UnsupportedOperationException: Public DBFS root is disabled
```
**Cause**: Using `dbutils.fs.ls()` on Workspace paths (it's meant for DBFS only).

**Solution**: Use Python's `os` module for Workspace file operations:
```python
# WRONG - dbutils.fs is for DBFS, not Workspace
dbutils.fs.ls("/Users/...")  # ❌ Will fail

# CORRECT - Use os module with /Workspace prefix
import os
os.path.exists("/Workspace/Users/...")  # ✅ Works
os.listdir("/Workspace/Users/...")      # ✅ Works
```

**2. Double Path Error (`/databricks/databricks/`)**
```
Config file not found at: /Workspace/.../NiData/databricks/databricks/config/config.dev.yaml
```
**Cause**: Path calculation went to the wrong level.

**Solution**: Verify your path calculation. From the notebooks folder:
- Go up 2 levels to reach `databricks/` folder
- Paths are then: `{databricks}/app`, `{databricks}/config`, etc.
- NOT: `{databricks}/databricks/app`

**3. Schema SQL file not found**
```
Error: [Errno 2] No such file or directory: 'schema.sql'
```
**Solution**: The notebook auto-detects the schema SQL path. If it fails, verify:
```python
import os
schema_sql_path = "/Workspace/Users/YOUR_EMAIL/NiData/databricks/sql/schema_databricks.sql"
print(f"File exists: {os.path.exists(schema_sql_path)}")
```

**4. Module Import Errors**
```
ModuleNotFoundError: No module named 'schema_setup_databricks'
```
**Cause**: Python path not correctly set or file doesn't exist.

**Solution**: Verify the app directory:
```python
import os
import sys

app_path = "/Workspace/Users/YOUR_EMAIL/NiData/databricks/app"
print(f"Directory exists: {os.path.exists(app_path)}")
print(f"Files: {os.listdir(app_path)}")

# Add to Python path
if app_path not in sys.path:
    sys.path.insert(0, app_path)
```

**5. Missing schemas in config**
```
Error: KeyError: 'reports'
```
**Solution**: Ensure all three schemas are defined in `config.dev.yaml`:
```yaml
database:
  schemas:
    use_cases: "use_cases"
    reports: "reports"
    orchestration: "orchestration"
```

**6. UNSUPPORTED_DATATYPE errors**
```
Error: [UNSUPPORTED_DATATYPE] Unsupported data type "TEXT"
```
**Solution**: Use `schema_databricks.sql` (uses STRING), not `schema.sql` (PostgreSQL syntax).

**7. Column defaults feature not enabled**
```
Error: WRONG_COLUMN_DEFAULTS_FOR_DELTA_FEATURE_NOT_ENABLED
```
**Solution**: The `schema_databricks.sql` includes the required table property:
```sql
TBLPROPERTIES ('delta.feature.allowColumnDefaults' = 'supported')
```

**8. CREATE INDEX not supported**
```
Error: [PARSE_SYNTAX_ERROR] at 'INDEX'
```
**Solution**: Unity Catalog doesn't support indexes. Use `schema_databricks.sql` which omits index statements.

### Diagnostic Script

Run this in a notebook cell to diagnose path issues:

```python
import os
import sys

print("=" * 80)
print("DATABRICKS PATH DIAGNOSTICS")
print("=" * 80)

# Get notebook path
notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
print(f"\n1. Notebook path: {notebook_path}")

# Calculate paths
path_parts = notebook_path.split('/')
databricks_folder = '/'.join(path_parts[:-2])
workspace_base = '/Workspace' + databricks_folder if not databricks_folder.startswith('/Workspace') else databricks_folder

print(f"2. Databricks folder: {databricks_folder}")
print(f"3. Workspace base: {workspace_base}")

# Check directories
paths_to_check = [
    ('App', f"{workspace_base}/app"),
    ('Config', f"{workspace_base}/config"),
    ('SQL', f"{workspace_base}/sql"),
    ('Utils', f"{workspace_base}/utils"),
]

print(f"\n4. Directory check:")
for name, path in paths_to_check:
    exists = os.path.exists(path)
    status = "✅" if exists else "❌"
    print(f"   {status} {name}: {path}")
    if exists:
        files = os.listdir(path)
        for f in files[:5]:  # Show first 5 files
            print(f"      - {f}")

# Check specific files
print(f"\n5. Key file check:")
key_files = [
    ('Schema SQL', f"{workspace_base}/sql/schema_databricks.sql"),
    ('Config', f"{workspace_base}/config/config.dev.yaml"),
    ('Schema Setup', f"{workspace_base}/app/schema_setup_databricks.py"),
]

for name, path in key_files:
    exists = os.path.exists(path)
    status = "✅" if exists else "❌"
    print(f"   {status} {name}: {path}")

print("=" * 80)
```

## Path Helper Utility

The notebooks use `path_helper.py` to handle Databricks' Git folders format:

```python
from databricks.utils import create_path_helper

# Create helper
path_helper = create_path_helper(dbutils)

# Get paths
workspace_path = path_helper.get_workspace_path('docker/app')
dbfs_path = path_helper.get_dbfs_path('docker/app')
physical_path = path_helper.get_physical_path('config/config.dev.yaml')
```

### Path Format Changes

- **Old format**: `/Repos/<username>/NiData`
- **New format**: `/Workspace/Repos/<username>/NiData` or `/Workspace/Users/<email>/...`

The path helper automatically handles both formats.

## Multi-Agent Delivery Pipeline

The Databricks solution includes the 7-agent delivery pipeline that produces production-ready artifacts:

1. **Assessment & Discovery** - Ingests BI requirements, scores completeness
2. **Data Architect** - Medallion architecture, security, RBAC, PII strategy, NFRs
3. **Data Modeling** - Dimensions (SCD), Facts, grain definitions
4. **Senior Data Engineering** - PII masking SQL, pipeline configs, lineage
5. **Quality Engineering** - DQ tests, DDL validation, reconciliation tests
6. **BSA Agent** - Epics, Features, User Stories, Spikes
7. **Review & Summary** - Audit, alignment scoring, Path to 100%

**Output artifacts** (written to Unity Catalog Volumes):
- `sql/ddl_complete.sql` - Executable DDL for Bronze/Silver/Gold/Semantic layers
- `tests/test_suite.py` - Pytest test suite
- `delivery_summary.md` - Executive summary (Markdown)
- `sdlc_artifacts.md` - User Stories and Spikes
- `metadata/lineage_metadata.json` - Lineage chains

**Configuration:** See `config/config.databricks.yaml` under `agents.delivery_agents`.

**[Full Delivery Pipeline Guide](../docs/user-guides/MULTI_AGENT_DELIVERY_GUIDE.md)**

## AI Agent Integration

The Databricks solution supports Databricks Foundation Models for AI agents:

```yaml
agents:
  model:
    name: "databricks-meta-llama-3-3-70b-instruct"
    endpoint: "databricks-meta-llama-3-3-70b-instruct"
    temperature: 0.3
    max_tokens: 2000
```

Available models:
- `databricks-meta-llama-3-3-70b-instruct` (default)
- `databricks-meta-llama-3-1-405b-instruct` (more powerful)
- `databricks-dbrx-instruct` (enterprise optimized)
- `databricks-mixtral-8x7b-instruct` (cost-effective)

## Cost Optimization

Development environment settings to minimize costs:

```yaml
cost_optimization:
  auto_terminate_minutes: 30
  cluster:
    use_spot_instances: true
    min_workers: 0
    max_workers: 2
  query:
    enable_photon: false
    enable_serverless: true
```

## 🧠 AI Context Layer (CodeGraphContext)

The repo root includes a code-structure knowledge graph via [CodeGraphContext](../README.md#-ai-context-layer--codegraphcontext). This is **separate from** the business-domain knowledge graph used for data lineage — it indexes Python module dependencies, function calls, and class hierarchies so domain agents can trace impact before modifying shared code (e.g., `BaseAgent`, `multi_agent_delivery.py`, `_init_databricks()`).

```bash
# Install dev dependencies (from repo root — not part of Databricks runtime)
pip install -r ../requirements-dev.txt

# Rebuild index after significant code changes (run from repo root)
cgc index ..
```

The MCP server (`../mcp.json`) auto-starts when Claude Code opens the project. See the [root README](../README.md#-ai-context-layer--codegraphcontext) for full query examples.

> **Databricks note**: `codegraphcontext` and `kuzu` are local dev tools — they run on your workstation, not on a cluster. Do not install them into a Databricks cluster init script or notebook `%pip install`.

## Related Documentation

- **[Multi-Agent Delivery Guide](../docs/user-guides/MULTI_AGENT_DELIVERY_GUIDE.md)** - Full 7-agent pipeline documentation
- **[Running the Agentic Solution](../docs/user-guides/RUNNING_THE_AGENTIC_SOLUTION.md)** - All execution options
- **[Databricks Quick Start](../docs/user-guides/deployment/databricks-quickstart.md)** - Get started in 5 minutes
- **[Databricks Deployment Guide](../docs/user-guides/deployment/databricks-deployment.md)** - Comprehensive deployment
- **[Testing Guide](../docs/user-guides/testing/TESTING_GUIDE_DATABRICKS.md)** - Testing your deployment
- **[Troubleshooting](../docs/user-guides/operations/TROUBLESHOOTING.md)** - Common issues and solutions
- **[Documentation Index](../docs/README.md)** - Complete documentation

## Support

For issues specific to the Databricks solution:
- Check the troubleshooting section above
- Review the notebook output for detailed error messages
- Ensure Unity Catalog permissions are correctly configured

For general NiData issues:
- File an issue at https://github.com/cathykiriakos/NiData/issues
