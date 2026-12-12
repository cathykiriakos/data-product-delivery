# NiData Docker Solution

This directory contains the platform-agnostic Docker deployment of NiData. It is **one concrete instantiation** of the abstract platform model described in the root `README.md`. Here, the Compute Engine is PostgreSQL via psycopg2, the Storage Layer is a PostgreSQL schema, the Governance Control Plane uses PostgreSQL column/table comments, and the Orchestration Engine is the `multi_agent_delivery.py` sequential chain. All agent logic, governance policies, and RACI rules are platform-agnostic and shared across deployments. To extend to a new platform, add a YAML config block and implement the `_init_generic()` pattern — no agent or governance code changes are required.

## 📁 Directory Structure

```
docker/
├── app/                  # Python application code
│   ├── schema_setup.py          # Database schema management
│   ├── csv_bulk_loader.py       # CSV data loading
│   ├── agent_orchestration.py   # AI agent framework
│   ├── tableau_integration.py   # Tableau metadata extraction
│   ├── streamlit_app.py         # Web UI application
│   ├── multi_agent_delivery.py  # 7-agent delivery pipeline (NEW)
│   ├── artifact_formatter.py    # SQL/Markdown/Python output (NEW)
│   ├── feedback_loop.py         # Miss Analysis mechanism (NEW)
│   ├── streamlit_artifact_viewer.py # Delivery artifact viewer — 8 tabs (NEW)
│   ├── graph_explorer.py        # Three-tab graph visualisation (NEW)
│   ├── bi_parser_utility.py     # BI metadata parsing
│   ├── bi_database_connectors.py # Tableau PG & Power BI XMLA
│   ├── bi_enhanced_orchestration.py # BI-enhanced workflow
│   ├── bi_enhanced_agents.py    # Enhanced AI agents
│   ├── graph_query_layer.py     # Knowledge graph traversal
│   ├── utils/                   # Utility modules
│   └── assets/                  # Static assets
├── config/               # Configuration files
│   ├── config.yaml              # Base config (includes delivery_agents)
│   ├── config.dev.yaml          # Development config
│   ├── config.prod.yaml         # Production config
│   └── .env.example             # Environment template
├── docker/               # Docker infrastructure
│   ├── docker-compose.yml       # Docker services
│   ├── Dockerfile               # Application container
│   ├── schema.sql               # Core PostgreSQL DDL
│   ├── bi_metadata_schema.sql   # BI metadata tables
│   └── postgres/                # PostgreSQL setup
├── prompts/              # AI agent prompts (8 legacy + 7 delivery)
├── tests/                # Docker-specific tests
├── uploads/              # File uploads (runtime)
├── artifacts/            # AI agent outputs (runtime)
├── output/               # Delivery pipeline output (runtime, NEW)
│   └── {use_case_id}/          # Per-use-case artifacts
│       ├── sql/                 #   DDL scripts
│       ├── tests/               #   Pytest test suites
│       ├── metadata/            #   Lineage JSON
│       ├── delivery_summary.md  #   Executive summary
│       └── sdlc_artifacts.md    #   Epics/Stories
├── logs/                 # Application logs (runtime)
├── requirements.txt      # Python dependencies
└── README.md             # This file
```

## 🚀 Quick Start

**New to Docker deployment?**

👉 **[Start with the Docker Deployment Guide](../docs/user-guides/deployment/docker-deployment.md)**

Quick start commands:

```bash
# 1. Navigate to docker directory
cd docker

# 2. Copy environment template
cp config/.env.example config/.env

# 3. Edit configuration (add your settings)
nano config/.env

# 4. Start services
docker-compose -f docker/docker-compose.yml up -d

# 5. Access application
open http://localhost:8501
```

## 📚 Documentation

All Docker documentation has been moved to the centralized docs directory:

### Multi-Agent Delivery Pipeline
- **[Multi-Agent Delivery Guide](../docs/user-guides/MULTI_AGENT_DELIVERY_GUIDE.md)** - Full 7-agent pipeline documentation
- **[Running the Agentic Solution](../docs/user-guides/RUNNING_THE_AGENTIC_SOLUTION.md)** - All execution options

### Deployment Guides
- **[Docker Deployment Guide](../docs/user-guides/deployment/docker-deployment.md)** - Complete Docker setup
- **[Deployment Guide](../docs/user-guides/deployment/DEPLOYMENT_GUIDE.md)** - General deployment overview

### Testing & Operations
- **[Docker Troubleshooting](../docs/user-guides/operations/troubleshooting-docker.md)** - Docker-specific issues
- **[General Troubleshooting](../docs/user-guides/operations/TROUBLESHOOTING.md)** - Common issues
- **[VS Code Testing](../docs/user-guides/testing/TESTING_GUIDE_VSCODE.md)** - Testing in VS Code
- **[Testing Complete Guide](../docs/user-guides/testing/TESTING_COMPLETE_GUIDE.md)** - Comprehensive testing

### Developer Guides
- **[Container Rebuild](../docs/developer-guides/CONTAINER_REBUILD.md)** - Rebuilding containers
- **[UI Styling Guide](../docs/developer-guides/UI_STYLING_GUIDE.md)** - UI development
- **[Claude Code Setup](../docs/developer-guides/claude-code-setup.md)** - Development setup

### Reference
- **[Managing Reference Data](../docs/user-guides/operations/MANAGING_REFERENCE_DATA.md)** - Reference data operations
- **[Main Documentation Index](../docs/README.md)** - Complete documentation index

## 🐳 Docker Services

The Docker Compose setup includes:

- **app**: Streamlit web application (port 8501)
- **postgres**: PostgreSQL database (port 5432)
- **pgadmin**: Database management UI (port 5050)

## 🔧 Configuration

### Environment Variables

Copy and edit the `.env` file:

```bash
cp config/.env.example config/.env
```

Key settings:
- Database connection
- AI API keys (OpenAI, Anthropic)
- Application settings
- BI platform credentials (NEW)

### BI Metadata Environment Variables (NEW)

```bash
# Tableau PostgreSQL connection
TABLEAU_PG_HOST=tableau-server.company.com
TABLEAU_PG_PORT=8060
TABLEAU_PG_DATABASE=workgroup
TABLEAU_PG_USERNAME=readonly
TABLEAU_PG_PASSWORD=your_password

# Power BI XMLA connection
POWERBI_WORKSPACE_CONNECTION=powerbi://api.powerbi.com/v1.0/myorg/workspace
POWERBI_CLIENT_ID=your_client_id
POWERBI_CLIENT_SECRET=your_client_secret
POWERBI_TENANT_ID=your_tenant_id
```

### Application Config

YAML configuration files in `config/`:
- `config.dev.yaml` - Development settings
- `config.prod.yaml` - Production settings

### BI Metadata Configuration (NEW)

Add to your config YAML:

```yaml
bi_metadata:
  enabled: true

  tableau:
    connection_method: "postgres"  # postgres, rest_api, hybrid
    postgres:
      host: "${TABLEAU_PG_HOST}"
      port: 8060
      database: "workgroup"
      username: "${TABLEAU_PG_USERNAME}"
      password: "${TABLEAU_PG_PASSWORD}"

  powerbi:
    connection_method: "xmla"  # xmla, azure_sql, rest_api
    xmla:
      workspace_connection: "${POWERBI_WORKSPACE_CONNECTION}"
      datasets:
        - "Sales Analytics"

  pii_detection:
    enabled: true
    auto_mask: true
    default_strategy: "HASH"
```

## 🛠️ Development

### Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Run locally (without Docker)
streamlit run app/streamlit_app.py
```

### Testing

```bash
# Run tests
pytest tests/

# With coverage
pytest --cov=app tests/
```

See [Testing Guide](../docs/user-guides/testing/TESTING_COMPLETE_GUIDE.md) for more details.

### 🧠 AI Context Layer (CodeGraphContext)

The repo root includes a code-structure knowledge graph powered by [CodeGraphContext](../README.md#-ai-context-layer--codegraphcontext). This is **separate from** the business-domain graph in `app/graph_query_layer.py` — it indexes Python modules, function calls, and class hierarchies so domain agents can perform impact analysis before modifying shared code.

```bash
# Install dev dependencies (from repo root — do NOT add to this requirements.txt)
pip install -r ../requirements-dev.txt

# Rebuild index after significant code changes (run from repo root)
cgc index ..
```

The MCP server config is at `../mcp.json`. See the [root README](../README.md#-ai-context-layer--codegraphcontext) for full setup and query examples.

### Rebuilding Containers

```bash
# Rebuild and restart
docker-compose -f docker/docker-compose.yml up -d --build
```

See [Container Rebuild Guide](../docs/developer-guides/CONTAINER_REBUILD.md) for more details.

## 📊 Application Features

### Core Modules

1. **Schema Setup** (`schema_setup.py`)
   - Database schema deployment
   - Table creation and migration
   - Reference data loading

2. **CSV Bulk Loader** (`csv_bulk_loader.py`)
   - CSV file validation
   - Bulk data loading
   - Error handling and logging

3. **Agent Orchestration** (`agent_orchestration.py`)
   - 8-agent AI framework
   - Requirements extraction
   - Code generation

4. **Tableau Integration** (`tableau_integration.py`)
   - Metadata extraction
   - Lineage tracking
   - Report analysis

5. **Streamlit App** (`streamlit_app.py`)
   - Web-based UI
   - Interactive dashboards
   - Data management

### Multi-Agent Delivery Pipeline Modules (NEW)

6. **Multi-Agent Delivery** (`multi_agent_delivery.py`)
   - 7-agent sequential delivery pipeline
   - Assessment, Architecture, Modeling, Engineering, Quality, BSA, Review
   - Each agent passes vetted context to the next
   - CLI entry point for standalone execution

7. **Artifact Formatter** (`artifact_formatter.py`)
   - SQL DDL generation (Bronze/Silver/Gold/Semantic layers)
   - Pytest test suite generation
   - Markdown executive summaries and SDLC artifacts
   - Outputs to `output/{use_case_id}/`

8. **Feedback Loop** (`feedback_loop.py`)
   - Miss Analysis: records validation failures and user feedback
   - Categorizes misses by type, severity, agent
   - Injects improvement context into agent prompts on re-runs
   - File-based and Unity Catalog storage

9. **Streamlit Artifact Viewer** (`streamlit_artifact_viewer.py`)
   - 8-tab viewer: Summary, DDL, Tests, SDLC, Lineage, Feedback, Pipeline Status, Graph Explorer
   - Integrated into main Streamlit app via sidebar button
   - Download support for all artifacts
   - User feedback submission form

10. **Graph Explorer** (`graph_explorer.py`)
    - Three-tab interactive knowledge graph visualisation
    - **Tab 1 — Interactive Explorer**: Browse all nodes/edges, filter by type, focus on a node and expand neighbours; click for detail card (attributes, completeness score, connections)
    - **Tab 2 — Lineage View**: Select any node, choose UPSTREAM / DOWNSTREAM / BIDIRECTIONAL, render colour-coded DAG via Graphviz
    - **Tab 3 — Impact Analysis**: Select a node and change type (MODIFY / DELETE / ADD), view severity bar chart, radial impact ripple network, impacted-node table, and mitigation recommendations
    - Rendering fallback chain: streamlit-agraph → pyvis → plotly (Tab 1 works with existing deps)
    - Optional install: `pip install streamlit-agraph pyvis networkx`

### BI Metadata Intelligence Modules

11. **BI Parser Utility** (`bi_parser_utility.py`)
    - Parse Tableau TWB/TWBX files
    - Extract LOD expressions (FIXED, INCLUDE, EXCLUDE)
    - Parse Power BI DAX measures
    - Source-to-visualization mapping

12. **BI Database Connectors** (`bi_database_connectors.py`)
    - Tableau PostgreSQL Connector (port 8060)
    - Power BI XMLA Connector (DMV queries)
    - Power BI Azure SQL Connector
    - Unified BIMetadataDiscoveryService

13. **Graph Query Layer** (`graph_query_layer.py`)
    - Multi-hop graph traversal
    - Impact assessment scoring
    - Lineage chain construction
    - Context window aggregation

14. **BI Enhanced Agents** (`bi_enhanced_agents.py`)
    - Requirements Analyzer with BI blending
    - Quality Validator with PII detection
    - Test Case Generator with Gold Layer reconciliation
    - Impact Analyzer with multi-hop graph analysis

15. **BI Enhanced Orchestration** (`bi_enhanced_orchestration.py`)
    - LangGraph-style workflow
    - BI metadata discovery step
    - Graph context initialization
    - Enhanced agent coordination

## 🎯 Use Cases

### Choose Docker Deployment When:
- ✅ You need full infrastructure control
- ✅ You want fixed, predictable costs
- ✅ You have on-premises requirements
- ✅ Your data volumes are small-medium
- ✅ You prefer self-managed solutions

### Choose Databricks When:
- ✅ You need enterprise-scale data processing
- ✅ You want managed infrastructure
- ✅ You need built-in governance
- ✅ You have variable workloads
- ✅ You want integrated ML/AI capabilities

See [Databricks vs Docker comparison](../docs/user-guides/deployment/DEPLOYMENT_GUIDE.md)

## 📖 Next Steps

- **First time user?** → [Docker Deployment Guide](../docs/user-guides/deployment/docker-deployment.md)
- **Running tests?** → [Testing Guide](../docs/user-guides/testing/TESTING_COMPLETE_GUIDE.md)
- **Having issues?** → [Docker Troubleshooting](../docs/user-guides/operations/troubleshooting-docker.md)
- **All documentation** → [Documentation Index](../docs/README.md)

## ❓ Support

For issues or questions:
1. Check the [Docker Troubleshooting Guide](../docs/user-guides/operations/troubleshooting-docker.md)
2. Review the [General Troubleshooting Guide](../docs/user-guides/operations/TROUBLESHOOTING.md)
3. Open an issue on GitHub

---

For complete documentation, see [docs/README.md](../docs/README.md)
