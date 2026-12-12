# Streamlit Deployment on Databricks - Cost-Optimized Guide

Complete guide for deploying the NiData Streamlit UI on Databricks with aggressive cost optimization strategies.

---

## Table of Contents

1. [Deployment Options](#deployment-options)
2. [Option 1: Databricks Apps (Recommended)](#option-1-databricks-apps-recommended)
3. [Option 2: Lakehouse Apps](#option-2-lakehouse-apps)
4. [Option 3: Cluster-Based Deployment](#option-3-cluster-based-deployment)
5. [Cost Optimization Strategies](#cost-optimization-strategies)
6. [Configuration for Minimal Compute](#configuration-for-minimal-compute)
7. [Caching Strategies](#caching-strategies)
8. [Monitoring & Cost Tracking](#monitoring--cost-tracking)

---

## Deployment Options

| Option | Cost | Best For | Limitations |
|--------|------|----------|-------------|
| **Databricks Apps** | $$$ | Production, Always-on | Premium/Enterprise required |
| **Lakehouse Apps** | $$ | Moderate traffic | Preview feature |
| **Cluster-Based** | $ | Development, Low traffic | Manual management |
| **Serverless SQL** | $ | Query-heavy apps | Limited compute |

---

## Option 1: Databricks Apps (Recommended)

### Step 1: Prepare Application Code

Create a dedicated app directory structure:

```
databricks/streamlit_app/
├── app.py                 # Main Streamlit entry point
├── requirements.txt       # Python dependencies
├── databricks.yaml        # App configuration
└── .streamlit/
    └── config.toml        # Streamlit configuration
```

### Step 2: Create databricks.yaml

```yaml
# databricks/streamlit_app/databricks.yaml
command:
  - streamlit
  - run
  - app.py
  - --server.port
  - "8080"
  - --server.address
  - "0.0.0.0"
  - --server.headless
  - "true"

env:
  - name: DATABRICKS_HOST
    valueFrom:
      secretKeyRef:
        name: databricks-credentials
        key: host
  - name: DATABRICKS_TOKEN
    valueFrom:
      secretKeyRef:
        name: databricks-credentials
        key: token
  - name: NIDATA_CONFIG
    value: "/app/config/config.databricks.yaml"
  - name: STREAMLIT_BROWSER_GATHER_USAGE_STATS
    value: "false"

resources:
  # COST OPTIMIZATION: Use minimal resources
  requests:
    cpu: "0.5"
    memory: "1Gi"
  limits:
    cpu: "2"
    memory: "4Gi"

# Auto-scaling configuration
scaling:
  minReplicas: 0  # Scale to zero when idle
  maxReplicas: 3
  targetCPUUtilization: 70
  scaleDownDelay: "5m"  # Wait 5 min before scaling down

# Health checks
livenessProbe:
  httpGet:
    path: /_stcore/health
    port: 8080
  initialDelaySeconds: 30
  periodSeconds: 10

readinessProbe:
  httpGet:
    path: /_stcore/health
    port: 8080
  initialDelaySeconds: 5
  periodSeconds: 5
```

### Step 3: Create Streamlit Config

```toml
# databricks/streamlit_app/.streamlit/config.toml
[server]
headless = true
port = 8080
enableCORS = false
enableXsrfProtection = true
maxUploadSize = 50

[browser]
gatherUsageStats = false
serverAddress = "0.0.0.0"

[theme]
primaryColor = "#FF4B4B"
backgroundColor = "#0E1117"
secondaryBackgroundColor = "#262730"
textColor = "#FAFAFA"

[client]
showErrorDetails = false
toolbarMode = "minimal"
```

### Step 4: Deploy Using Databricks CLI

```bash
# Install Databricks CLI
pip install databricks-cli

# Configure authentication
databricks configure --token

# Deploy the app
databricks apps deploy nidata-web-ui \
  --source-code-path ./databricks/streamlit_app \
  --name "NiData Web UI"

# Verify deployment
databricks apps get nidata-web-ui
```

### Step 5: Configure Auto-Termination

```python
# In Databricks notebook or API call
from databricks.sdk import WorkspaceClient

w = WorkspaceClient()

# Update app to use auto-termination
w.apps.update(
    name="nidata-web-ui",
    resources={
        "scaling": {
            "min_replicas": 0,  # Scale to zero
            "max_replicas": 2,
            "scale_down_delay": "300s"  # 5 minutes
        }
    }
)
```

---

## Option 2: Lakehouse Apps

For workspaces with Lakehouse Apps preview:

### Step 1: Create Lakehouse App

```python
# Deploy via Databricks SDK
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.apps import CreateAppRequest

w = WorkspaceClient()

app = w.apps.create(
    name="nidata-ui",
    description="NiData Data Ingestion Use Case Capture",
    app_type="STREAMLIT",
    source_code_path="/Repos/username/nidata/databricks/streamlit_app",
    resources={
        "num_cpus": 0.5,  # Minimal CPU
        "memory_mb": 1024,  # 1GB RAM
    }
)

print(f"App URL: {app.url}")
```

### Step 2: Configure Serverless Compute

```yaml
# Lakehouse App config
compute:
  type: "serverless"
  auto_terminate_minutes: 10

resources:
  cpu_millicores: 500  # 0.5 CPU
  memory_mb: 1024      # 1GB

scaling:
  min_instances: 0     # Scale to zero
  max_instances: 2
  cooldown_seconds: 300
```

---

## Option 3: Cluster-Based Deployment

Most cost-effective for development/testing:

### Step 1: Create Minimal Cluster

```json
{
  "cluster_name": "nidata-streamlit-dev",
  "spark_version": "14.3.x-scala2.12",
  "node_type_id": "i3.xlarge",
  "num_workers": 0,
  "autotermination_minutes": 10,
  "spark_conf": {
    "spark.databricks.cluster.profile": "singleNode",
    "spark.master": "local[*]"
  },
  "custom_tags": {
    "ResourceClass": "SingleNode",
    "Purpose": "StreamlitUI"
  },
  "aws_attributes": {
    "availability": "SPOT_WITH_FALLBACK",
    "first_on_demand": 0,
    "spot_bid_price_percent": 100
  }
}
```

**Estimated Cost:** ~$0.10-0.15/hour with auto-termination

### Step 2: Create Driver Notebook

```python
# Databricks notebook source
# MAGIC %md
# MAGIC # NiData Streamlit App Launcher
# MAGIC This notebook runs the Streamlit UI on the cluster driver.

# COMMAND ----------
# MAGIC %pip install streamlit>=1.29.0 watchdog

# COMMAND ----------
import subprocess
import sys
import os

# Set environment
os.environ['NIDATA_CONFIG'] = '/Workspace/Repos/username/nidata/databricks/config/config.databricks.yaml'

# COMMAND ----------
# Get cluster driver proxy URL
driver_proxy_api = spark.conf.get("spark.databricks.driver.webui.url")
print(f"Streamlit will be available at: {driver_proxy_api}/proxy/8501/")

# COMMAND ----------
# Run Streamlit (blocking)
subprocess.run([
    sys.executable, "-m", "streamlit", "run",
    "/Workspace/Repos/username/nidata/docker/app/streamlit_app.py",
    "--server.port=8501",
    "--server.address=0.0.0.0",
    "--server.headless=true",
    "--server.enableCORS=false",
    "--server.enableXsrfProtection=false"
], check=True)
```

### Step 3: Create Job for Scheduled Access

```json
{
  "name": "NiData UI Server",
  "tasks": [
    {
      "task_key": "streamlit_server",
      "notebook_task": {
        "notebook_path": "/Repos/username/nidata/notebooks/streamlit_launcher"
      },
      "new_cluster": {
        "num_workers": 0,
        "spark_version": "14.3.x-scala2.12",
        "node_type_id": "i3.xlarge",
        "autotermination_minutes": 30
      },
      "timeout_seconds": 10800
    }
  ],
  "max_concurrent_runs": 1
}
```

---

## Cost Optimization Strategies

### 1. SQL Warehouse Sizing

Use Serverless SQL for queries instead of clusters:

```python
# In streamlit_app.py - use SQL warehouse
import os
from databricks import sql

def get_sql_connection():
    """Get connection to Serverless SQL warehouse."""
    return sql.connect(
        server_hostname=os.environ.get("DATABRICKS_HOST"),
        http_path="/sql/1.0/warehouses/auto",  # Serverless
        access_token=os.environ.get("DATABRICKS_TOKEN")
    )

# Configure smallest warehouse
WAREHOUSE_CONFIG = {
    "type": "serverless",
    "size": "2X-Small",  # Minimum size
    "auto_stop_mins": 5,  # Aggressive auto-stop
    "max_num_clusters": 1
}
```

### 2. Query Result Caching

```python
# streamlit_caching.py
import streamlit as st
from functools import lru_cache
import hashlib
import json

# Streamlit session-level cache
@st.cache_data(ttl=3600)  # Cache for 1 hour
def cached_query(query: str, params: dict = None):
    """Execute query with caching."""
    conn = get_sql_connection()
    cursor = conn.cursor()
    cursor.execute(query, params)
    result = cursor.fetchall()
    cursor.close()
    conn.close()
    return result

# Delta Lake result caching
@st.cache_data(ttl=1800)  # 30 min cache
def get_use_cases_cached(catalog: str, schema: str):
    """Get use cases with Delta caching."""
    query = f"""
    SELECT * FROM {catalog}.{schema}.use_case_master
    WHERE is_active = true
    ORDER BY modified_date DESC
    LIMIT 100
    """
    return cached_query(query)

# Expensive computation caching
@st.cache_resource  # Cache until app restart
def get_knowledge_graph():
    """Initialize graph once per session."""
    from graph_query_layer import GraphQueryLayer
    return GraphQueryLayer(config_path=os.environ['NIDATA_CONFIG'])
```

### 3. Lazy Loading Components

```python
# lazy_components.py
import streamlit as st

def lazy_load_bi_metadata():
    """Only load BI metadata when tab is clicked."""
    if 'bi_metadata_loaded' not in st.session_state:
        st.session_state.bi_metadata_loaded = False

    if st.button("Load BI Metadata"):
        with st.spinner("Loading BI metadata..."):
            # Only connect when needed
            from bi_database_connectors import BIMetadataDiscoveryService
            discovery = BIMetadataDiscoveryService()
            st.session_state.bi_metadata = discovery.get_summary()
            st.session_state.bi_metadata_loaded = True

def lazy_load_impact_analysis(node_id: str):
    """Defer expensive graph traversal."""
    cache_key = f"impact_{node_id}"
    if cache_key not in st.session_state:
        return None
    return st.session_state[cache_key]
```

### 4. Connection Pooling

```python
# db_pool.py
from contextlib import contextmanager
from queue import Queue
import threading

class ConnectionPool:
    """Lightweight connection pool for SQL warehouse."""

    def __init__(self, max_size: int = 3):
        self._pool = Queue(maxsize=max_size)
        self._lock = threading.Lock()
        self._size = 0
        self._max_size = max_size

    @contextmanager
    def get_connection(self):
        conn = None
        try:
            if not self._pool.empty():
                conn = self._pool.get_nowait()
            elif self._size < self._max_size:
                conn = self._create_connection()
                with self._lock:
                    self._size += 1
            else:
                conn = self._pool.get(timeout=30)

            yield conn
        finally:
            if conn:
                self._pool.put(conn)

    def _create_connection(self):
        from databricks import sql
        return sql.connect(
            server_hostname=os.environ.get("DATABRICKS_HOST"),
            http_path="/sql/1.0/warehouses/auto",
            access_token=os.environ.get("DATABRICKS_TOKEN")
        )

# Singleton pool
_pool = None

def get_pool():
    global _pool
    if _pool is None:
        _pool = ConnectionPool(max_size=3)
    return _pool
```

---

## Configuration for Minimal Compute

### Databricks Config (config.databricks.yaml)

```yaml
# Cost-optimized configuration
platform:
  type: "databricks"
  version: "14.3"

compute:
  # Use smallest SQL warehouse
  sql_warehouse:
    type: "serverless"
    size: "2X-Small"
    auto_stop_mins: 5
    enable_photon: false  # Disable for simple queries

  # Cluster settings (if needed)
  cluster:
    node_type: "i3.xlarge"
    num_workers: 0  # Single-node
    spot_instances: true
    auto_terminate_mins: 10

database:
  catalog: "nidata_dev"
  schemas:
    use_cases: "use_cases"
    bi_metadata: "bi_metadata"
    orchestration: "orchestration"

# Query optimization
queries:
  default_limit: 100
  max_limit: 1000
  enable_caching: true
  cache_ttl_seconds: 1800

# Application settings
application:
  name: "NiData"
  page_title: "NiData - Use Case Capture"

  # Disable expensive features in UI
  features:
    enable_real_time_preview: false
    enable_auto_refresh: false
    auto_refresh_interval: 0
    enable_full_graph_viz: false  # Use simplified viz
    max_graph_nodes_display: 50

# BI Integration - use on-demand only
bi_metadata:
  enabled: true
  lazy_load: true  # Don't load until requested
  cache_duration_hours: 24

# Reduce agent costs
agents:
  model:
    name: "databricks-meta-llama-3-3-70b-instruct"
    temperature: 0.2  # Lower = more deterministic, fewer retries
    max_tokens: 1500  # Limit output
  retry:
    max_attempts: 2  # Reduce retries
```

### Environment Variables

```bash
# .env for cost optimization
DATABRICKS_WAREHOUSE_SIZE=2X-Small
DATABRICKS_AUTO_STOP_MINS=5
STREAMLIT_CACHE_TTL=3600
DISABLE_AGENT_STREAMING=true
MAX_CONCURRENT_QUERIES=2
```

---

## Caching Strategies

### Multi-Level Caching Architecture

```
┌──────────────────────────────────────────────────────┐
│                    Streamlit UI                       │
├──────────────────────────────────────────────────────┤
│  Level 1: Session State (per user)                   │
│  └── Temporary selections, form data                 │
├──────────────────────────────────────────────────────┤
│  Level 2: @st.cache_data (shared, TTL-based)        │
│  └── Query results, computed aggregations            │
├──────────────────────────────────────────────────────┤
│  Level 3: @st.cache_resource (app lifetime)          │
│  └── DB connections, model instances                 │
├──────────────────────────────────────────────────────┤
│  Level 4: Delta Lake Caching                         │
│  └── Materialized views, pre-computed tables         │
└──────────────────────────────────────────────────────┘
```

### Implementation Example

```python
# caching_strategy.py
import streamlit as st
from datetime import datetime, timedelta

# Level 1: Session State
def init_session_state():
    defaults = {
        'current_use_case': None,
        'selected_filters': {},
        'last_query_time': None
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

# Level 2: Query Cache with Smart Invalidation
@st.cache_data(ttl=1800, show_spinner=False)
def get_dashboard_metrics(catalog: str, date_filter: str):
    """Cache dashboard metrics for 30 minutes."""
    query = f"""
    SELECT
        COUNT(*) as total_use_cases,
        SUM(CASE WHEN status_code = 'APPROVED' THEN 1 ELSE 0 END) as approved,
        SUM(CASE WHEN status_code = 'IN_PROGRESS' THEN 1 ELSE 0 END) as in_progress
    FROM {catalog}.use_cases.use_case_master
    WHERE modified_date >= '{date_filter}'
    """
    return execute_cached_query(query)

# Level 3: Resource Cache
@st.cache_resource
def get_bi_discovery_service():
    """Single instance of BI discovery service."""
    from bi_database_connectors import BIMetadataDiscoveryService
    return BIMetadataDiscoveryService()

# Level 4: Delta Lake Pre-computation
def ensure_materialized_views(catalog: str):
    """Create/refresh materialized views for common queries."""
    views = [
        f"""
        CREATE OR REPLACE VIEW {catalog}.use_cases.v_active_use_cases AS
        SELECT * FROM {catalog}.use_cases.use_case_master
        WHERE is_active = true
        """,
        f"""
        CREATE OR REPLACE VIEW {catalog}.bi_metadata.v_calc_field_summary AS
        SELECT
            source_platform,
            calculation_type,
            COUNT(*) as field_count
        FROM {catalog}.bi_metadata.bi_calculated_fields
        GROUP BY source_platform, calculation_type
        """
    ]
    # Execute during off-hours job
    return views
```

---

## Monitoring & Cost Tracking

### Cost Monitoring Dashboard Query

```sql
-- Track Streamlit app costs
SELECT
    DATE_TRUNC('day', usage_date) AS date,
    sku_name,
    SUM(usage_quantity) AS total_dbus,
    SUM(usage_quantity * 0.22) AS estimated_cost_usd  -- Adjust rate
FROM system.billing.usage
WHERE
    usage_date >= CURRENT_DATE - 30
    AND (
        custom_tags['Purpose'] = 'StreamlitUI'
        OR sku_name LIKE '%Serverless%'
    )
GROUP BY 1, 2
ORDER BY date DESC, estimated_cost_usd DESC;
```

### Set Up Budget Alerts

```python
# budget_alerts.py
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.billing import BudgetConfiguration

w = WorkspaceClient()

# Create budget for Streamlit resources
budget = w.budgets.create(
    budget_configuration=BudgetConfiguration(
        name="NiData Streamlit Budget",
        filter_type="TAG",
        filter_value="Purpose:StreamlitUI",
        period="MONTH",
        target_amount=100.00,  # $100/month limit
        alert_configurations=[
            {
                "time_period": "MONTH",
                "trigger_type": "PERCENTAGE",
                "threshold": 75,  # Alert at 75%
                "recipients": ["data-team@company.com"]
            },
            {
                "time_period": "MONTH",
                "trigger_type": "PERCENTAGE",
                "threshold": 100,  # Alert at 100%
                "recipients": ["data-team@company.com", "finance@company.com"]
            }
        ]
    )
)
```

### Expected Monthly Costs

| Component | Configuration | Est. Monthly Cost |
|-----------|---------------|-------------------|
| Databricks Apps (minimal) | 0.5 CPU, 1GB RAM, scale-to-zero | $20-50 |
| Serverless SQL (2X-Small) | 5 min auto-stop, light queries | $30-80 |
| Cluster-based (dev) | Single-node spot, 10 min auto-term | $10-30 |
| **Total (Development)** | | **$30-80** |
| **Total (Production)** | | **$100-300** |

---

## Quick Start Checklist

- [ ] Choose deployment option based on requirements
- [ ] Configure auto-termination/scale-to-zero
- [ ] Set up SQL warehouse with 2X-Small + 5 min auto-stop
- [ ] Implement caching strategy
- [ ] Create budget alerts
- [ ] Test with minimal load before scaling

---

**Last Updated:** January 2026
