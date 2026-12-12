# NiData - Automated Data Ingestion Requirements Platform

Enterprise AI platform that transforms data ingestion requirements gathering from 2-3 weeks to 2 hours.

> **📢 What's New (March 2026)**
> - 🕸️ **Graph Explorer**: Interactive three-tab knowledge graph visualisation — node/edge explorer (streamlit-agraph), lineage DAG (Graphviz), and impact ripple network (Plotly) — accessible from the Artifact Viewer
>
> **February 2026**
> - 🚀 **[Multi-Agent Delivery Pipeline](docs/user-guides/MULTI_AGENT_DELIVERY_GUIDE.md)**: 7-agent sequential chain producing SQL DDL, pytest suites, and Markdown deliverables
> - 📋 **SDLC Artifact Generation**: Automated Epics, Features, User Stories, and Spikes from use case data
> - 🔄 **Feedback Loop / Miss Analysis**: Continuous improvement mechanism across pipeline runs
> - 📊 **Streamlit Artifact Viewer**: Tabbed visualization for delivery artifacts with download support
> - 🧠 **BI Metadata Intelligence**: Automated extraction from Tableau and Power BI with direct database connections
> - 🔗 **Graph-Based Context**: Knowledge graph integration for lineage tracking and impact analysis
> - 🛡️ **PII Detection**: Automated PII identification with configurable masking strategies
> - 📊 **Gold Layer Reconciliation**: Automated testing between BI reports and source data
> - 📖 **[Migration Guide](MIGRATION_GUIDE.md)** available for existing users

## Important: Dual Solution Architecture

NiData provides **two independent solutions** for different deployment scenarios:

| Solution | Directory | Database | Best For |
|----------|-----------|----------|----------|
| **Databricks** | `databricks/` | Unity Catalog (Delta Lake) | Enterprise cloud, managed infrastructure |
| **Docker** | `docker/` | PostgreSQL | Local dev, on-premises, platform-agnostic |

**Each solution has its own:**
- Schema definitions (different SQL syntax)
- Configuration files
- Deployment scripts
- Documentation

Choose the solution that matches your deployment target. They share the same business logic but use platform-optimized implementations.

## 🏛️ Platform-Agnostic Architecture

All AI agents and governance rules are expressed in **abstract layer** terms. Concrete platform implementations are derived at runtime from `config['platform']['type']` or the `DEPLOYMENT_MODE` env var — never hardcoded.

| Abstract Layer | Databricks (current) | Dockerized PostgreSQL (current) |
|---|---|---|
| **Compute Engine** | Databricks Runtime / Spark | PostgreSQL via psycopg2 |
| **Storage Layer** | Unity Catalog (Delta Lake) | PostgreSQL schema + local filesystem |
| **Governance Control Plane** | Unity Catalog `TBLPROPERTIES` + policy YAML | PostgreSQL comments + policy YAML |
| **Semantic Layer** | Unity Catalog certified views / semantic tables | PostgreSQL Gold-schema views |
| **Orchestration Engine** | Databricks Workflows / Airflow | `multi_agent_delivery.py` / Airflow |
| **Model Registry** | MLflow on Databricks | MLflow standalone |
| **Feature Store** | Databricks Feature Store | PostgreSQL feature tables (custom) |
| **BI Visualization Layer** | Tableau + Power BI | Tableau + Power BI |

### Extensibility

New platforms are integrated by:
1. Adding a YAML config block (`docker/config/config.yaml` → `platform.type: <new-platform>`)
2. Implementing a concrete class following the `_init_databricks()` / `_init_generic()` pattern in `BaseAgent`, `SchemaSetup`, and `CSVBulkLoader`

No agent logic, governance policies, or RACI rules change when a new platform is added. The Data Engineering Agent owns platform routing and dialect translation (see `CLAUDE.md` RACI).

## 🧠 AI Context Layer — CodeGraphContext

The NiData codebase is indexed as a **code-structure knowledge graph** using [CodeGraphContext](https://github.com/ryancroke/code-graph-context) (cgc v0.3.0) and exposed to all domain agents via an MCP server.

> **Important distinction**: NiData already has `agent_knowledge_graph.py` and `graph_query_layer.py` — those are the *business-domain* graph (data lineage, BI relationships, impact analysis on data assets). CodeGraphContext is the *code-structure* graph (function calls, class hierarchies, module dependencies). The two are complementary, not duplicative.

### What It Enables

| Capability | How |
|---|---|
| **Impact analysis before cross-domain changes** | `analyze_code_relationships` — find all callers of any function before modifying it |
| **Platform routing tracing** | `find_code` + `analyze_code_relationships` — trace `_init_databricks()` / `_init_generic()` through `BaseAgent` → `SchemaSetup` → `CSVBulkLoader` |
| **Dead code / complexity audits** | `find_dead_code`, `find_most_complex_functions`, `calculate_cyclomatic_complexity` |
| **Dependency discovery** | `execute_cypher_query` — arbitrary graph queries over the module dependency graph |

### Setup

```bash
# Install (dev dependency — not in docker/requirements.txt)
pip install -r requirements-dev.txt

# Build the initial index from repo root
cgc index .

# Verify
cgc list
cgc --version
```

The MCP server config is at `mcp.json` (repo root). Claude Code auto-discovers it for project-scoped MCP servers. The `.cgcignore` file excludes venv, build artifacts, runtime data dirs, and Docker infrastructure from the index.

### Example Agent Queries

```
# Before modifying multi_agent_delivery.py:
"What modules import DeliveryContext?"

# Debugging platform routing:
"What other functions call _init_databricks()?"

# Pre-release audit:
"Find the most complex functions in bi_enhanced_orchestration.py"
```

---

## 🎯 Overview

NiData transforms manual data ingestion requirements capture from a **2-3 week process into 2 hours**, delivering **98% efficiency gains** through AI-powered automation.

### Key Features

- **Multi-Agent Delivery Pipeline**: 7-agent sequential chain that produces production-ready SQL DDL, pytest test suites, and Markdown summaries
- **Actionable Artifact Output**: DDL scripts, executable tests, SDLC user stories -- not raw JSON
- **Feedback Loop / Miss Analysis**: Logs validation failures and user feedback to improve future pipeline runs
- **Automated Requirements Capture**: AI agents extract and structure requirements from documents
- **BI Metadata Intelligence**: Direct database extraction from Tableau PostgreSQL and Power BI XMLA endpoints
- **Graph-Based Context**: Knowledge graph for long-term memory, lineage tracking, and multi-hop impact analysis
- **Graph Explorer**: Three-tab interactive visualisation of the knowledge graph — browse nodes/edges, trace lineage as a Graphviz DAG, and run impact analysis with a severity ripple network
- **Enhanced PII Detection**: Automated PII identification with masking strategies (HASH, TOKENIZE, REDACT, ENCRYPT)
- **Gold Layer Reconciliation**: Automated testing between BI report calculations and source data
- **Schema Management**: Configuration-driven database deployment (Unity Catalog or PostgreSQL)
- **Bulk Data Loading**: Validated CSV upload with comprehensive error handling
- **AI Agent Framework**: 8 BI-enhanced agents + 7-agent delivery pipeline with sequential context passing
- **Tableau & Power BI Integration**: Parse TWB/TWBX files, DAX measures, LOD expressions, and source-to-viz mappings
- **Dual Deployment**: Choose Databricks (cloud-native) or Docker (platform-agnostic)
- **Streamlit Artifact Viewer**: Tabbed UI for reviewing DDL, tests, summaries, SDLC artifacts, and the interactive Graph Explorer with download support

### Business Value

- ⏱️ **98% time savings** on requirements documentation
- 💰 **Significant cost reduction** through automation
- 🔍 **End-to-end data lineage** from source to BI visualization
- 📊 **Multi-hop impact analysis** via knowledge graph traversal
- 🛡️ **Automated PII compliance** with configurable masking
- 🧮 **BI logic preservation** - calculated fields, DAX, LOD expressions
- 🤖 **AI-powered** architecture and code generation

---

## 📁 Repository Structure

```
NiData/
├── databricks/          # Databricks-native solution
│   ├── app/            # Databricks Python modules
│   │   ├── multi_agent_delivery.py    # 7-agent delivery orchestrator
│   │   ├── artifact_formatter.py      # SQL/Markdown/Python formatters
│   │   ├── feedback_loop.py           # Miss Analysis mechanism
│   │   └── streamlit_artifact_viewer.py # Artifact viewer UI
│   ├── notebooks/       # Databricks notebooks
│   ├── prompts/         # Agent system prompts (7 delivery agents)
│   ├── workflows/       # Job definitions
│   ├── sql/            # Unity Catalog DDL
│   ├── config/         # Databricks configs
│   ├── utils/          # Databricks utilities (path handling)
│   └── README.md       # Databricks guide
│
├── docker/             # Platform-agnostic Docker solution
│   ├── app/            # Python application code
│   │   ├── multi_agent_delivery.py    # 7-agent delivery orchestrator (NEW)
│   │   ├── artifact_formatter.py      # SQL/Markdown/Python formatters (NEW)
│   │   ├── feedback_loop.py           # Miss Analysis mechanism (NEW)
│   │   ├── streamlit_artifact_viewer.py # Artifact viewer UI (8-tab, incl. Graph Explorer)
│   │   ├── graph_explorer.py          # Three-tab knowledge graph visualisation (NEW)
│   │   ├── bi_parser_utility.py       # BI metadata parsing (TWB, DAX, LOD)
│   │   ├── bi_database_connectors.py  # Tableau PostgreSQL & Power BI XMLA
│   │   ├── bi_enhanced_orchestration.py # BI-enhanced workflow
│   │   ├── bi_enhanced_agents.py      # Enhanced AI agents with PII/Graph
│   │   └── graph_query_layer.py       # Knowledge graph traversal
│   ├── config/         # Configuration files
│   ├── docker/         # Docker infrastructure
│   │   ├── schema.sql              # PostgreSQL DDL
│   │   └── bi_metadata_schema.sql  # BI metadata tables
│   ├── prompts/        # AI agent prompts (8 legacy + 7 delivery agents)
│   ├── tests/          # Docker-specific tests
│   └── README.md       # Docker guide
│
├── docs/               # Centralized documentation
│   ├── user-guides/    # Deployment, operations, testing, delivery pipeline
│   ├── developer-guides/ # Development documentation
│   ├── archive/        # Historical documentation
│   └── README.md       # Documentation index
│
├── tests/              # Integration tests
├── MIGRATION_GUIDE.md  # Migration guide for updates
└── README.md           # This file
```

---

## 🚀 Quick Start

### Choose Your Deployment

**Two deployment options available:**

#### Option 1: Docker (Platform-Agnostic) 🐳

**Best for:**
- Development and testing
- On-premises deployments
- Fixed infrastructure costs
- Full control over infrastructure

**Quick start:**
```bash
cd docker
cp config/.env.example config/.env
# Edit .env with your settings
docker-compose -f docker/docker-compose.yml up -d
```

**Access**: http://localhost:8501

**[Full Docker Guide →](docs/user-guides/deployment/docker-deployment.md)**

---

#### Option 2: Databricks (Cloud-Native) ☁️

**Best for:**
- Enterprise-scale deployments
- Managed infrastructure
- Built-in governance (Unity Catalog)
- Auto-scaling compute resources
- Integrated ML/AI capabilities

**Quick start:**
1. In Databricks: **Repos** → **Add Repo**
2. Enter URL: `https://github.com/cathykiriakos/NiData`
3. Navigate to: `/Repos/<your-username>/NiData/databricks/notebooks/`
4. Open and run: `00_Getting_Started.py`

**[Full Databricks Guide →](docs/user-guides/deployment/databricks-quickstart.md)**

---

## 🏗️ Architecture

### System Components

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Streamlit Web UI                              │
│               (Use Case Capture & Management)                        │
└─────────────────────────────┬───────────────────────────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        │                     │                     │
┌───────▼──────────┐  ┌───────▼────────┐  ┌────────▼────────┐
│  Schema Setup     │  │ CSV Bulk Loader │  │ BI Metadata     │
│  (DDL Deployment) │  │ (Data Validation)│  │ Discovery       │
└───────┬──────────┘  └───────┬────────┘  └────────┬────────┘
        │                     │                     │
        └──────────┬──────────┴──────────┬─────────┘
                   │                     │
        ┌──────────▼────────────┐ ┌──────▼─────────────────┐
        │   Database Layer      │ │  BI Database Connectors │
        │ (Unity Catalog / PG)  │ │ (Tableau PG / Power BI) │
        └──────────┬────────────┘ └──────┬─────────────────┘
                   │                     │
                   └──────────┬──────────┘
                              │
        ┌─────────────────────▼─────────────────────┐
        │           Knowledge Graph Layer            │
        │    (Entity Relationships & Lineage)        │
        └─────────────────────┬─────────────────────┘
                              │
        ┌─────────────────────▼─────────────────────┐
        │      Enhanced AI Agent Framework           │
        │  (8 Agents + BI Blending + PII Detection)  │
        └─────────────────────┬─────────────────────┘
                              │
        ┌─────────────────────▼─────────────────────┐
        │     BI Platform Integration                │
        │  (Tableau/Power BI Metadata & Lineage)     │
        └───────────────────────────────────────────┘
```

### 7-Agent Multi-Agent Delivery Pipeline (NEW)

The delivery pipeline produces **actionable artifacts** (SQL, pytest, Markdown) instead of raw JSON:

1. **Assessment & Discovery** - Ingests BI requirements, scores completeness, identifies gaps
2. **Data Architect** - Medallion architecture design with networking, security, RBAC, PII strategy, NFRs
3. **Data Modeling** - Conceptual/physical models with dimensions (SCD), facts, grain definitions
4. **Senior Data Engineering** - PII masking SQL, transformation logic (Bronze/Silver/Gold), pipeline configs, lineage
5. **Quality Engineering** - DQ test suite, DDL validation, BI reconciliation tests, PII masking tests
6. **BSA Agent** - SDLC artifacts: Epics, Features, User Stories, Spikes
7. **Review & Summary** - Final audit, alignment scoring, Path to 100% Alignment

**[Full Delivery Pipeline Guide](docs/user-guides/MULTI_AGENT_DELIVERY_GUIDE.md)**

### 8 BI-Enhanced AI Agents

1. **Requirements Analyzer** - Extract requirements with BI metadata blending (DAX, LOD expressions)
2. **Architecture Designer** - Design system architecture with graph-informed context
3. **Code Generator** - Generate ETL and transformation code with BI logic preservation
4. **Test Case Generator** - Create tests including Gold Layer reconciliation against BI reports
5. **Documentation Generator** - Generate technical documentation with lineage visualizations
6. **Quality Validator** - Validate data quality with automated PII detection and masking
7. **Lineage Mapper** - Map end-to-end lineage from source to BI visualization
8. **Impact Analyzer** - Multi-hop graph traversal for comprehensive change impact analysis

---

## 🔧 Core Workflow Files

### 1. schema_setup.py
Database schema deployment and initialization

**Features:**
- Unity Catalog / PostgreSQL deployment
- Table structure creation (26 tables)
- Reference data seeding
- Volume creation
- Configuration-driven

**Usage:**
```python
setup = SchemaSetup(config_path="config.yaml", environment="prod")
setup.full_deployment(drop_existing=False)
```

### 2. csv_bulk_loader.py
Bulk data loading and validation from CSV files

**Features:**
- CSV validation (columns, foreign keys)
- Batch processing
- Error logging
- Load statistics

**Supported Files:**
- use_case_master.csv
- functional_requirements.csv
- nonfunctional_requirements.csv
- data_quality_rules.csv
- transformation_rules.csv
- source_systems.csv
- source_tables.csv
- stakeholders.csv

### 3. agent_orchestration.py
AI agent framework for automated analysis

**Features:**
- 8-agent orchestration
- LLM integration (Databricks, OpenAI, Anthropic)
- Cost tracking
- Retry logic
- Artifact storage

**Models Supported:**
- Databricks Foundation Models
- OpenAI GPT-4
- Anthropic Claude

### 4. tableau_integration.py
Tableau Server metadata extraction

**Features:**
- REST API extraction
- PostgreSQL direct access
- Metadata transformation
- Usage analytics
- Lineage mapping

### 5. bi_parser_utility.py (NEW)
BI metadata parsing and extraction

**Features:**
- Parse Tableau TWB/TWBX files
- Extract LOD expressions (FIXED, INCLUDE, EXCLUDE)
- Parse Power BI DAX measures
- Source-to-visualization mapping
- Database discovery functions

### 6. bi_database_connectors.py (NEW)
Direct database connections for BI platforms

**Features:**
- **Tableau PostgreSQL Connector**: Direct access to Tableau repository (port 8060)
- **Power BI XMLA Connector**: DMV queries for measure extraction
- **Power BI Azure SQL Connector**: Azure SQL metadata access
- Unified BIMetadataDiscoveryService interface

**Supported Extractions:**
```python
# Tableau PostgreSQL
- Calculated fields from _customizable_fields table
- Datasources from _datasources table
- Workbook metadata from _workbooks table

# Power BI XMLA
- DAX measures via MDSCHEMA_MEASURES
- Tables and columns via MDSCHEMA_DIMENSIONS
```

### 7. graph_query_layer.py (NEW)
Knowledge graph traversal and impact analysis

**Features:**
- Multi-hop graph traversal (up to 5 hops)
- Bidirectional relationship tracking
- Impact assessment scoring
- Lineage chain construction
- Context window aggregation

**Usage:**
```python
from graph_query_layer import GraphQueryLayer, TraversalDirection

query_layer = GraphQueryLayer(graph)
result = query_layer.traverse_multi_hop("NODE_ID", max_hops=5, direction=TraversalDirection.DOWNSTREAM)
impact = query_layer.analyze_impact("NODE_ID", change_type="MODIFY", change_description="...")
```

### 8. graph_explorer.py (NEW — March 2026)
Three-tab interactive visualisation of the agent knowledge graph, embedded in the Artifact Viewer.

**Tabs:**

| Tab | Library | What it shows |
|-----|---------|---------------|
| **🕸️ Interactive Explorer** | streamlit-agraph (→ pyvis → plotly fallback) | All nodes and edges; filter by type, focus on a node and expand neighbours, click any node for detail card |
| **🔀 Lineage View** | Graphviz (`st.graphviz_chart`) | Directed lineage DAG from any node; upstream / downstream / bidirectional; path listing |
| **💥 Impact Analysis** | Plotly | Severity bar chart + radial impact ripple network; impacted-node table with hop distance; mitigation recommendations |

**Installation:**
```bash
pip install streamlit-agraph pyvis networkx  # optional — each has a graceful fallback
```

**Usage** (called automatically from the Artifact Viewer):
```python
from graph_explorer import render_graph_explorer

render_graph_explorer(use_case_id="UC-CR-2026-001", config=config)
```

### 9. bi_enhanced_agents.py (NEW)
Enhanced AI agents with BI and PII capabilities

**Features:**
- Requirements Analyzer with BI blending
- Quality Validator with PII detection
- Test Case Generator with Gold Layer reconciliation
- Impact Analyzer with multi-hop graph analysis

**PII Detection:**
- Patterns: SSN, Email, Phone, Credit Card, etc.
- Masking strategies: HASH, TRUNCATE, REDACT, TOKENIZE, ENCRYPT, GENERALIZE

### 10. multi_agent_delivery.py (NEW)
7-agent sequential delivery pipeline

**Features:**
- Assessment & Discovery, Data Architect, Data Modeling, Senior Data Engineering, Quality Engineering, BSA, Review & Summary
- Sequential context passing between agents
- Validation at each step with feedback loop integration
- CLI entry point for standalone execution

**Usage:**
```bash
python multi_agent_delivery.py --use-case-id UC-2026-001 --use-case-file data.json --platform databricks
```

### 11. artifact_formatter.py (NEW)
Transforms agent outputs into actionable deliverables

**Features:**
- SQL DDL generation (Bronze/Silver/Gold/Semantic with PII views)
- Pytest test suite generation (DQ, PII, reconciliation, pipeline tests)
- Markdown executive summaries and SDLC artifacts
- Structured output to `output/{use_case_id}/`

### 12. feedback_loop.py (NEW)
Miss Analysis and continuous improvement

**Features:**
- Records validation failures and user feedback
- Categorizes misses by type, severity, agent
- Injects improvement context into agent prompts
- Supports file-based and Unity Catalog persistence

### 13. streamlit_app.py
Web UI for use case capture

**Features:**
- 9-step wizard interface
- Modern, minimalist UI design (Lovable-inspired)
- Dark mode support with toggle
- Clean black & white color scheme
- Inter font family (professional sans-serif)
- Form validation
- File upload support
- Session state management
- Database integration
- Admin panel for reference data management

**[UI Styling Guide →](UI_STYLING_GUIDE.md)**

---

## 🎨 Customization & Configuration

### Managing Reference Data

NiData uses **database-driven reference tables** for configurable dropdown values. You can customize business domains and other reference data through:

1. **Admin UI** (Recommended): Click "⚙️ Admin Settings" in the Streamlit app
2. **SQL**: Direct database updates for bulk operations
3. **CSV Upload**: Import custom reference data from CSV files

**[Full Reference Data Management Guide →](MANAGING_REFERENCE_DATA.md)**

**Key customizable reference tables:**
- ✅ Business Domains - Organize use cases by business area
- ✅ Use Case Types - Define custom use case categories
- ✅ Data Quality Rule Types - Add custom DQ validation types
- ⚠️ Priority Levels, Status Types - Modify with caution (impacts workflow)

**Example: Adding a custom business domain via Admin UI**

1. Open Streamlit app → Admin Settings
2. Navigate to "Business Domains" tab
3. Add new domain (e.g., Code: `LEGAL`, Name: `Legal`)
4. Custom domain immediately appears in dropdowns

---

## ⚙️ Configuration

### Configuration Hierarchy

```
config.yaml (base)
    ↓
config.{environment}.yaml (override)
    ↓
Environment Variables
    ↓
Secrets (Databricks/Docker)
```

### Key Configuration Files

**docker/config/config.yaml** - Base configuration
```yaml
platform:
  type: "databricks"  # or "standalone"

database:
  catalog: "nidata"
  schemas:
    use_cases: "use_cases"
    reports: "reports"

agents:
  model:
    name: "databricks-meta-llama-3-3-70b-instruct"
    temperature: 0.3
```

**docker/config/config.dev.yaml** - Development overrides
**docker/config/config.prod.yaml** - Production overrides

---

## 🧠 BI Metadata Intelligence

NiData integrates directly with Tableau and Power BI platforms to extract business logic and metadata.

### Supported Extraction Methods

| Method | Tableau | Power BI |
|--------|---------|----------|
| **File Parsing** | TWB, TWBX | PBIX metadata |
| **Direct Database** | PostgreSQL (port 8060) | XMLA endpoint, Azure SQL |
| **REST API** | Tableau Server API | Power BI REST API |

### Tableau PostgreSQL Connection

Connect directly to Tableau's internal repository:

```python
from bi_database_connectors import TableauPostgresConnector

connector = TableauPostgresConnector(
    host="tableau-server.company.com",
    port=8060,
    database="workgroup",
    username="readonly",
    password=dbutils.secrets.get("nidata", "tableau_pg_password")
)

metadata = connector.extract_full_metadata()
# Returns: calculated_fields, datasources, workbooks, visualizations
```

### Power BI XMLA Connection

Extract DAX measures via XMLA endpoint:

```python
from bi_database_connectors import PowerBIXMLAConnector

connector = PowerBIXMLAConnector(
    workspace_connection_string="powerbi://api.powerbi.com/...",
    dataset_name="Sales Analytics"
)

measures = connector.extract_dax_measures()
# Returns: measure definitions, dependencies, calculation groups
```

### Extracted Metadata Types

- **Calculated Fields**: Tableau LOD expressions (FIXED, INCLUDE, EXCLUDE)
- **DAX Measures**: Power BI calculations with dependencies
- **Source Mappings**: Database → Dataset → Visualization lineage
- **Field Usage**: Which fields appear in which reports

---

## 🔗 Graph-Based Context

The knowledge graph provides long-term memory and relationship tracking across all agent outputs.

### Graph Structure

```
Nodes (13 types):
  USE_CASE, SOURCE_SYSTEM, SOURCE_TABLE, SOURCE_COLUMN
  TARGET_TABLE, TARGET_COLUMN, TRANSFORMATION, DQ_RULE
  STAKEHOLDER, REPORT, BUSINESS_UNIT, REQUIREMENT, CONSTRAINT

Edges (13 types):
  FEEDS_INTO, DERIVED_FROM, REFERENCES, OWNS, APPROVES
  DEPENDS_ON, TRANSFORMS_TO, VALIDATES, IMPLEMENTS
  CONTAINS, PRIMARY_KEY, FOREIGN_KEY, SERVES
```

### Multi-Hop Impact Analysis

```python
from graph_query_layer import GraphQueryLayer, TraversalDirection

query_layer = GraphQueryLayer(graph)

# Assess impact of a schema change (up to 10 hops downstream)
impact = query_layer.analyze_impact(
    node_id="SOURCE_COLUMN_trade_id",
    change_type="MODIFY",
    change_description="Rename trade_id to transaction_id"
)

print(f"Impacted nodes:   {len(impact.impacted_nodes)}")
print(f"Impacted reports: {len(impact.impacted_reports)}")
print(f"Risk score:       {impact.risk_score:.1f}/10")
print(f"Severity:         {impact.severity.value}")
```

### Graph Explorer (Visual Interface)

The **Graph Explorer** in the Artifact Viewer provides three interactive views of the graph:

| View | Rendered with | Use |
|------|--------------|-----|
| **Interactive Explorer** | streamlit-agraph | Browse all nodes/edges; filter by type; expand from any focal node |
| **Lineage View** | Graphviz | Trace upstream or downstream lineage as a colour-coded DAG |
| **Impact Analysis** | Plotly | Run change impact analysis; view severity breakdown and impacted-node table |

Access via: **Artifact Viewer → 🕸️ Graph Explorer tab**

---

## 🛡️ PII Detection & Masking

Automated detection of sensitive data with configurable masking.

### Supported PII Types

- SSN, Email, Phone Number
- Credit Card, Bank Account
- IP Address, Date of Birth
- Names, Addresses

### Masking Strategies

| Strategy | Example Input | Example Output |
|----------|---------------|----------------|
| HASH | `john@email.com` | `a1b2c3d4e5...` |
| TRUNCATE | `123-45-6789` | `***-**-6789` |
| REDACT | `John Smith` | `[REDACTED]` |
| TOKENIZE | `4111111111111111` | `TOK_a1b2c3` |
| ENCRYPT | `sensitive data` | `encrypted_blob` |
| GENERALIZE | `1990-05-15` | `1990-01-01` |

### Configuration

```yaml
pii_detection:
  enabled: true
  auto_mask: true
  default_strategy: HASH
  field_overrides:
    email: TOKENIZE
    ssn: REDACT
```

---

## 🧪 Testing

### Quick Test

```bash
# Run all tests
cd docker/tests
./run_all_tests.sh
```

### Test Categories

1. **Configuration Tests** - Validate all config files
2. **Import Tests** - Verify module imports
3. **Docker Setup Tests** - Validate Docker configuration
4. **Streamlit Tests** - Test web application

### Test Guides

- [Quick Start Testing](shared/docs/TESTING_QUICK_START.md)
- [VS Code Testing](shared/docs/TESTING_GUIDE_VSCODE.md)
- [Databricks Testing](shared/docs/TESTING_GUIDE_DATABRICKS.md)
- [Complete Testing Guide](shared/docs/TESTING_COMPLETE_GUIDE.md)

---

## 💰 Cost Considerations

### Docker Solution
- **Infrastructure**: Fixed cost (server/cloud VM)
- **Compute**: Always-on or scheduled
- **Storage**: Local/network storage
- **Ideal for**: Small-medium workloads, on-prem

### Databricks Solution
- **Infrastructure**: Pay-per-use (DBUs)
- **Compute**: Auto-scaling, serverless options
- **Storage**: Cloud object storage
- **Cost Optimization**:
  - Community Edition (FREE for dev)
  - Serverless SQL (10 DBUs free/month)
  - Job clusters (50-70% cheaper)
  - Spot instances
  - Auto-termination

**See [Databricks Cost Guide](databricks/README.md#cost-optimization-strategies) for details**

---

## 📊 Database Schema

### Unity Catalog Structure (Databricks)

```
nidata_prod/
├── use_cases/
│   ├── use_case_master
│   ├── functional_requirements
│   ├── nonfunctional_requirements
│   ├── data_quality_rules
│   ├── transformation_rules
│   ├── source_systems
│   ├── source_tables
│   ├── stakeholders
│   └── ... (26 tables total)
├── reports/
│   ├── report_catalog
│   └── report_lineage
├── bi_metadata/                    # NEW - BI Intelligence
│   ├── bi_workbooks
│   ├── bi_datasources
│   ├── bi_calculated_fields
│   ├── bi_visualizations
│   ├── bi_source_viz_mappings
│   ├── gold_layer_bi_alignment
│   └── bi_reconciliation_tests
├── pii/                            # NEW - PII Detection
│   ├── pii_detection_results
│   └── pii_masking_config
├── graph/                          # NEW - Knowledge Graph
│   ├── graph_nodes
│   ├── graph_edges
│   └── graph_traversal_cache
└── orchestration/
    ├── agent_executions
    └── agent_artifacts
```

### PostgreSQL Schema (Docker)

Same schema structure, deployed via:
- `docker/docker/schema.sql` - Core tables
- `docker/docker/bi_metadata_schema.sql` - BI metadata tables

---

## 🔐 Security

### Databricks
- Unity Catalog permissions
- Row-level security
- Column-level encryption
- Databricks secrets

### Docker
- Environment variables
- Docker secrets
- SSL/TLS for nginx
- PostgreSQL authentication

---

## 📚 Documentation

### Multi-Agent Delivery Pipeline
- [Multi-Agent Delivery Guide](docs/user-guides/MULTI_AGENT_DELIVERY_GUIDE.md) - Complete 7-agent pipeline documentation, Artifact Viewer tabs, and Graph Explorer
- [Running the Agentic Solution](docs/user-guides/RUNNING_THE_AGENTIC_SOLUTION.md) - Execution options (notebook, CLI, API)

### Deployment Guides
- [Docker Deployment](docker/README.md)
- [Databricks Deployment](databricks/README.md)

### BI Metadata Intelligence
- [BI Metadata Intelligence Guide](docs/user-guides/BI_METADATA_INTELLIGENCE.md) - Complete BI integration guide
- [Tableau PostgreSQL Setup](docs/user-guides/deployment/DATABRICKS_DEPLOYMENT.md#bi-database-connections) - Direct database connection
- [Power BI XMLA Setup](docs/user-guides/deployment/DATABRICKS_DEPLOYMENT.md#power-bi-xmla-connection) - XMLA endpoint configuration

### Configuration & Customization
- [Managing Reference Data](MANAGING_REFERENCE_DATA.md) - Customize business domains and other reference data
- [UI Styling Guide](UI_STYLING_GUIDE.md) - Modern UI design, dark mode, and customization options

### Testing Guides
- [Quick Start Testing](shared/docs/TESTING_QUICK_START.md)
- [VS Code Testing](shared/docs/TESTING_GUIDE_VSCODE.md)
- [Databricks Testing](shared/docs/TESTING_GUIDE_DATABRICKS.md)
- [Complete Testing Guide](shared/docs/TESTING_COMPLETE_GUIDE.md)

### Project History
- [Rebranding Summary](shared/docs/REBRAND_SUMMARY.md)

---

## 🆚 Choosing a Deployment

| Factor | Docker | Databricks |
|--------|--------|------------|
| **Cost Model** | Fixed | Pay-per-use |
| **Scalability** | Limited | Unlimited |
| **Maintenance** | Self-managed | Managed service |
| **Setup Time** | 15 minutes | 30 minutes |
| **Infrastructure** | Your servers | Cloud-native |
| **Governance** | Manual | Unity Catalog |
| **AI/ML** | External APIs | Built-in models |
| **Best For** | Dev, small teams, on-prem | Enterprise, scale, cloud |

---

## 🛠️ Development

### Prerequisites
- Python 3.8+
- Docker 20.10+ (for Docker deployment)
- Databricks workspace (for Databricks deployment)

### Local Development

```bash
# Clone repository
git clone <repo-url>
cd NiData

# Option 1: Docker development
cd docker
docker-compose --profile development up -d

# Option 2: Local Python development
cd docker
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests: `cd docker/tests && ./run_all_tests.sh`
5. Submit a pull request

---

## 📄 License

[Specify your license here]

---

## 🎓 About

**NiData** (formerly GatherlyAI) is an enterprise AI platform for automating data ingestion requirements capture, designed to transform weeks of manual work into hours through intelligent automation.

**Key Stats:**
- 98% efficiency improvement
- 2-3 weeks → 2 hours
- 7-agent delivery pipeline producing SQL, pytest, and Markdown artifacts
- 8 BI-enhanced AI agents with graph traversal
- Interactive Graph Explorer (node browser, lineage DAG, impact ripple network)
- Feedback loop for continuous improvement across runs
- 40+ database tables (including BI metadata)
- 2 deployment options (Databricks/Docker)
- End-to-end lineage from source to BI visualization
- Direct Tableau/Power BI database integration
- Automated PII detection with 6 masking strategies

---

## 📧 Support

For questions or issues:
1. **Check the [Troubleshooting Guide](TROUBLESHOOTING.md)** - Comprehensive solutions for common issues
2. Review deployment-specific guides:
   - [Docker Deployment Guide](docker/README.md)
   - [Databricks Deployment Guide](databricks/README.md)
3. Check the [documentation](shared/docs/)
4. Submit an issue on GitHub
5. Contact the development team

### Common Issues Quick Links

- [Missing psycopg2 driver](TROUBLESHOOTING.md#issue-no-module-named-psycopg2) - Critical database driver issue
- [Container rebuild process](TROUBLESHOOTING.md#container-rebuild-process) - After dependency changes
- [Deployment mode configuration](TROUBLESHOOTING.md#deployment-mode-issues) - Standalone vs Databricks
- [Logo integration](TROUBLESHOOTING.md#logo-integration) - Adding custom branding
- [Error notifications](TROUBLESHOOTING.md#error-notification-system) - Understanding error messages

---

**Built with ❤️ for data engineers, by data engineers**
