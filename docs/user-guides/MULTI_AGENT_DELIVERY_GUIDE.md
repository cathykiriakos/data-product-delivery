# Multi-Agent End-to-End Data Delivery Guide

## Complete Guide to the 7-Agent Sequential Delivery Pipeline

The Multi-Agent Delivery Pipeline transforms use case requirements into production-ready artifacts through a chain of 7 specialized agents. Each agent passes vetted context and artifacts to the next, producing **SQL DDL scripts**, **pytest test suites**, **Markdown summaries**, and **SDLC artifacts** -- not raw JSON.

---

## Table of Contents

1. [Overview](#overview)
2. [Agent Chain](#agent-chain)
3. [Running the Pipeline](#running-the-pipeline)
4. [Output Artifacts](#output-artifacts)
5. [Feedback Loop / Miss Analysis](#feedback-loop--miss-analysis)
6. [Streamlit Artifact Viewer](#streamlit-artifact-viewer)
7. [Graph Explorer](#graph-explorer)
8. [Configuration](#configuration)
9. [Architecture](#architecture)
10. [Troubleshooting](#troubleshooting)

---

## Overview

The pipeline implements a sequential agentic chain where each agent builds on the outputs of all prior agents:

```
Use Case Data + BI Metadata
        |
        v
[1. Assessment & Discovery] --> completeness score, gaps, BI alignment
        |
        v
[2. Data Architect] ----------> Medallion architecture, security, RBAC, PII strategy, NFRs
        |
        v
[3. Data Modeling] -----------> Dimensions, Facts, grain definitions, relationships
        |
        v
[4. Senior Data Engineering] -> PII masking SQL, pipeline configs, lineage, transforms
        |
        v
[5. Quality Engineering] -----> DQ tests, DDL validation, reconciliation tests
        |
        v
[6. BSA Agent] ---------------> Epics, Features, User Stories, Spikes
        |
        v
[7. Review & Summary] --------> Audit, alignment score, Path to 100%
        |
        v
Formatted Artifacts:
  - output/{use_case_id}/sql/ddl_complete.sql
  - output/{use_case_id}/tests/test_suite.py
  - output/{use_case_id}/delivery_summary.md
  - output/{use_case_id}/sdlc_artifacts.md
  - output/{use_case_id}/metadata/lineage_metadata.json
```

---

## Agent Chain

### Agent 1: Assessment & Discovery

**Purpose:** Ingests BI requirements (Tableau/Power BI) and evaluates use-case completeness.

**Inputs:** Use case data, BI metadata (workbooks, calculated fields)

**Outputs:**
- Completeness score (0-100%) with per-dimension breakdown
- Identified gaps with severity (CRITICAL / HIGH / MEDIUM / LOW)
- BI platform detection and calculated field cross-referencing
- PROCEED or NEEDS_REVIEW recommendation

**Key Behavior:** Cross-references BI calculated fields against functional requirements to detect undocumented business logic.

---

### Agent 2: Data Architect

**Purpose:** Generates a full architectural design pattern from Source to Semantic layer.

**Inputs:** Discovery output, use case data

**Outputs:**
- Medallion Architecture design (Bronze / Silver / Gold / Semantic)
- **Networking:** Private Link, VNet integration, IP allowlisting
- **Security:** Encryption at rest/transit, secret management, Unity Catalog governance
- **RBAC:** Role definitions (data_engineer, data_analyst, business_user, privileged_user, admin)
- **PII Strategy:** Detection approach, masking methods, governance tagging, audit logging
- **NFRs:** Latency, throughput, availability, RPO/RTO, data retention, scalability

---

### Agent 3: Data Modeling

**Purpose:** Generates Conceptual and Physical models with Dimensions and Facts.

**Inputs:** Architecture output, use case data (source tables, columns, targets)

**Outputs:**
- Conceptual model (entities and relationships)
- Dimension tables with SCD types (Type 0, 1, 2), surrogate keys, natural keys
- Fact tables with grain definitions, measures, partition columns
- Standard `dim_date` dimension (always included)
- Relationship mapping (facts to dimensions)

**Modeling Standards:**
- SCD Type 2 for slowly changing entities (customers, employees, accounts)
- SCD Type 1 for reference data (status, category)
- SCD Type 0 for static lookups (date, geography)
- All fact tables partitioned by date

---

### Agent 4: Senior Data Engineering

**Purpose:** Builds the design framework using metadata-driven patterns.

**Inputs:** Architecture, model, use case data

**Outputs:**
- **PII Masking:** SQL masking views per identified PII column (SSN, Email, Phone, Credit Card, etc.)
- **Transformation Logic:** Bronze-to-Silver (schema enforcement, DQ), Silver-to-Gold (SCD merge, surrogate keys), Gold-to-Semantic (denormalized views)
- **Pipeline Configurations:** Schedules, triggers, dependencies, compute settings
- **Lineage Chains:** Source-to-Gold lineage for every data path
- **Semantic Views:** SQL view definitions for BI consumption
- **Accuracy Metadata:** Row count reconciliation, checksum strategies
- **Validity Metadata:** Schema validation, business rule enforcement, freshness checks

**PII Masking Strategies:**

| PII Type | Strategy | SQL Example |
|----------|----------|-------------|
| SSN | HASH | `SHA2(ssn \|\| current_timestamp(), 256)` |
| Email | TOKENIZE | `MD5(email)` |
| Phone | TRUNCATE | `CONCAT('***-***-', RIGHT(phone, 4))` |
| Credit Card | HASH | `SHA2(cc_num, 256)` |
| Health Info | REDACT | `'[REDACTED]'` |
| Financial | GENERALIZE | Range buckets (Under 50K, 50K-100K, Over 100K) |

---

### Agent 5: Quality Engineering

**Purpose:** Generates a comprehensive test bed suite and validates DDL/ETL against requirements.

**Inputs:** Model, engineering output, use case DQ rules, BI metadata

**Outputs:**
- **DQ Rule Tests:** Executable test cases for each data quality rule
- **DDL Validation:** Verifies DDL covers all functional requirements
- **BI Reconciliation Tests:** Compares Gold layer aggregates against BI calculated field logic (tolerance: 1%)
- **PII Masking Tests:** Verifies PII columns are masked in Silver/Gold views
- **Pipeline Tests:** Row count and checksum validation
- Test coverage summary by category

---

### Agent 6: BSA Agent

**Purpose:** Converts the process into SDLC artifacts for user validation.

**Inputs:** All prior agent outputs

**Outputs:**
- **Epics:** High-level workstreams (e.g., "Data Ingestion & Delivery: {Use Case}")
- **Features:** Bronze Ingestion, Silver Transformation, Gold Dimensional Model, Testing & Validation
- **User Stories:** Standard format (As a..., I want..., So that...) with acceptance criteria checklists
- **Story Points:** Fibonacci estimates (1, 2, 3, 5, 8, 13)
- **Spikes:** Source connectivity validation, BI calculated field mapping

**Story Mapping:**
- 1 story per source table (Bronze ingestion)
- Stories for DQ rules and PII masking (Silver)
- 1 story per dimension + fact (Gold)
- DQ + reconciliation testing stories

---

### Agent 7: Review & Summary

**Purpose:** Final use-case summary, audits prior agents, defines Path to 100% Alignment.

**Inputs:** All 6 prior agent outputs

**Outputs:**
- **Status:** COMPLETE or NEEDS_REVIEW
- **Alignment Score:** Overall percentage (0-100) across 6 dimensions
- **Audit Findings:** Issues found in prior agent outputs with severity
- **Path to 100%:** Prioritized action items with owners and priority
- **Executive Summary:** Concise narrative for stakeholders
- **Agent Summary:** Status and key metric per agent

**Alignment Dimensions:**

| Dimension | Source |
|-----------|--------|
| Requirements Completeness | Assessment agent completeness score |
| Architecture Coverage | Networking + Security + RBAC + PII + NFRs |
| Data Model | Dimensions and facts defined |
| Engineering Design | Pipelines + transformations + lineage |
| Test Coverage | DQ + reconciliation + PII test count |
| SDLC Artifacts | Epics and stories complete |

---

## Running the Pipeline

### Option 1: Command Line

```bash
cd docker/app

# Basic execution
python multi_agent_delivery.py \
  --use-case-id UC-2026-001 \
  --use-case-file use_case_data.json \
  --platform databricks \
  --output-dir output

# With BI files
python multi_agent_delivery.py \
  --use-case-id UC-2026-001 \
  --use-case-file use_case_data.json \
  --bi-files dashboard.twb measures.pbix
```

### Option 2: Programmatic API

```python
from multi_agent_delivery import MultiAgentDeliveryOrchestrator

# Initialize
orchestrator = MultiAgentDeliveryOrchestrator(
    config=config,
    platform="databricks",   # or "postgresql", "generic"
    output_dir="output",
)

# Execute
results = orchestrator.execute(
    use_case_id="UC-2026-001",
    use_case_data=use_case_data,
    bi_metadata=bi_metadata,   # optional
)

# Check results
print(f"Status: {results['status']}")
print(f"Artifacts: {results['artifacts']}")
print(f"Feedback: {results['feedback_summary']}")
```

### Option 3: Streamlit UI

1. Open the NiData Streamlit application
2. Click **"Delivery Artifacts"** in the sidebar
3. Use the **Launch Pipeline** form at the bottom
4. After execution, view artifacts in the tabbed viewer

---

## Output Artifacts

All artifacts are written to `output/{use_case_id}/`:

| Artifact | Path | Format | Description |
|----------|------|--------|-------------|
| DDL Script | `sql/ddl_complete.sql` | SQL | Complete DDL with Bronze/Silver/Gold/Semantic tables, PII views |
| Test Suite | `tests/test_suite.py` | Python | Executable pytest suite (DQ, PII, reconciliation, pipeline) |
| Delivery Summary | `delivery_summary.md` | Markdown | Executive summary for stakeholder sign-off |
| SDLC Artifacts | `sdlc_artifacts.md` | Markdown | Epics, Features, User Stories, Spikes |
| Lineage Metadata | `metadata/lineage_metadata.json` | JSON | Source-to-Gold lineage chains (JSON is best practice for graph data) |

### DDL Script Structure

```sql
-- BRONZE LAYER - Raw Ingestion
CREATE TABLE IF NOT EXISTS {catalog}.bronze.{table}_raw (...)
    USING DELTA
    TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true');

-- SILVER LAYER - Cleansed & Conformed
CREATE TABLE IF NOT EXISTS {catalog}.silver.{table}_cleaned (...)

-- GOLD LAYER - Dimensional Model
-- Dimension: dim_customer (SCD Type 2)
CREATE TABLE IF NOT EXISTS {catalog}.gold.dim_customer (...)
-- Fact: fact_transactions (Grain: One row per transaction)
CREATE TABLE IF NOT EXISTS {catalog}.gold.fact_transactions (...)
    PARTITIONED BY (event_date);

-- PII MASKING VIEWS
CREATE OR REPLACE VIEW silver.{table}_masked AS ...

-- SEMANTIC LAYER VIEWS
CREATE OR REPLACE VIEW semantic.vw_{fact}_detail AS ...
```

### Test Suite Structure

```python
class TestDataQuality:
    """DQ validation tests from business rules."""
    def test_not_null_customer_id(self, spark_session): ...
    def test_valid_date_range(self, spark_session): ...

class TestPIIMasking:
    """Verify PII columns are masked."""
    def test_customers_ssn_masked(self, spark_session): ...
    def test_customers_email_masked(self, spark_session): ...

class TestGoldLayerReconciliation:
    """Reconcile Gold layer with BI calculated fields."""
    def test_reconcile_total_revenue(self, spark_session): ...

class TestPipelineValidation:
    """Validate ETL pipeline transformations."""
    def test_bronze_ingestion_row_count(self, spark_session): ...
```

---

## Feedback Loop / Miss Analysis

The pipeline includes a built-in feedback mechanism that continuously improves agent quality.

### How It Works

1. After each agent executes, its output is validated against minimum requirements
2. If validation fails, a **miss record** is created with category, severity, and remediation
3. If a user provides feedback via the Streamlit UI, it is logged as a **user feedback miss**
4. On subsequent runs, the feedback loop injects **improvement context** into agents, helping them avoid repeated mistakes

### Miss Categories

| Category | Description |
|----------|-------------|
| VALIDATION_FAILURE | Agent output failed a validation rule |
| INCOMPLETE_REQUIREMENT | Missing requirement data |
| ARCHITECTURE_GAP | Missing architecture component |
| MODELING_DEFICIENCY | Incomplete or incorrect model |
| PII_MISS | Undetected PII column |
| DQ_RULE_GAP | Missing data quality rule |
| TEST_COVERAGE_GAP | Insufficient test coverage |
| USER_FEEDBACK | User-submitted correction |
| ALIGNMENT_MISS | Gap found during review audit |
| SDLC_GAP | Missing SDLC artifact |

### Storage

- **File-based:** `output/_feedback_loop/misses_{use_case_id}.jsonl`
- **Databricks:** `{catalog}.orchestration.feedback_loop_misses` (Delta table)

### Querying Misses

```python
from feedback_loop import FeedbackLoop

fb = FeedbackLoop(config, platform="databricks")
fb.load_from_file("UC-2026-001")

# Summary
summary = fb.get_miss_summary("UC-2026-001")
print(f"Total: {summary['total_misses']}, Unresolved: {summary['unresolved']}")

# By agent
agent_misses = fb.get_misses_by_agent("data_modeling")

# Improvement context for next run
context = fb.get_improvement_context("data_modeling", "UC-2026-001")
```

---

## Streamlit Artifact Viewer

The artifact viewer is integrated into the main NiData Streamlit app and can also run standalone.

### Accessing the Viewer

**In the main app:** Click **"Delivery Artifacts"** in the sidebar.

**Standalone:**
```bash
cd docker/app
streamlit run streamlit_artifact_viewer.py
```

### Viewer Tabs

| Tab | Content |
|-----|---------|
| **Summary** | Executive summary Markdown (stakeholder-ready) |
| **DDL Script** | SQL with syntax highlighting + download |
| **Test Suite** | Python pytest suite with syntax highlighting + download |
| **SDLC Artifacts** | Epics, Features, User Stories in Markdown |
| **Lineage** | JSON lineage metadata with expandable tree |
| **Feedback Loop** | Miss analysis dashboard with severity metrics and user feedback form |
| **Pipeline Status** | Agent completion status and generated file listing |
| **🕸️ Graph Explorer** | Interactive three-tab knowledge graph visualisation (see [Graph Explorer](#graph-explorer)) |

### User Feedback Submission

From the **Feedback Loop** tab:
1. Select the agent to provide feedback on
2. Enter feedback text describing what needs improvement
3. Set severity (LOW / MEDIUM / HIGH / CRITICAL)
4. Click **Submit Feedback**

Feedback is recorded in the feedback loop and will be used to improve future pipeline runs.

---

---

## Graph Explorer

The Graph Explorer is the visual interface to the agent knowledge graph. It is the eighth tab in the Artifact Viewer and renders the nodes, edges, lineage chains, and impact assessments produced by the agent pipeline.

### Prerequisites

The Graph Explorer renders data from `AgentKnowledgeGraph` / `GraphQueryLayer`. Data is loaded in priority order:

1. **PostgreSQL** (Docker) — loaded via `DATABASE_URL` + `build_graph_from_use_case_data()`
2. **Serialised JSON** — `output/{use_case_id}/graph.json` (if the pipeline wrote one)
3. **Empty state** — friendly message shown if neither is available

Optional rendering libraries (each has a graceful fallback):

```bash
pip install streamlit-agraph pyvis networkx
```

| Library | Used for | Fallback |
|---------|----------|---------|
| `streamlit-agraph` | Tab 1 preferred renderer | pyvis |
| `pyvis` | Tab 1 secondary renderer | plotly |
| `plotly` | Tab 3 charts (already in requirements) | text table |

### Tab 1 — 🕸️ Interactive Explorer

**Controls (left panel):**
- **Node types** — multiselect to show/hide node categories
- **Focus node** — select any node to expand only its neighbourhood
- **Max hops** — slider (1–5) controlling expansion depth from the focus node

**Graph display:**
- Nodes are colour-coded by type (see legend below the graph)
- Node size scales with completeness score
- Hover over any node for type, name, and completeness tooltip
- Edge labels show relationship type (hidden when > 80 edges for readability)

**Node detail card** (below graph):
- Select any visible node from the dropdown to view its attributes, constraint counts, and all inbound/outbound connections

**Node type colour legend:**

| Type | Colour | Type | Colour |
|------|--------|------|--------|
| USE_CASE | `#FF6B6B` coral | TRANSFORMATION | `#54A0FF` blue |
| SOURCE_SYSTEM | `#4ECDC4` teal | DQ_RULE | `#A29BFE` lavender |
| SOURCE_TABLE | `#45B7D1` sky | STAKEHOLDER | `#FF9F43` orange |
| SOURCE_COLUMN | `#96CEB4` sage | REPORT | `#74B9FF` light blue |
| TARGET_TABLE | `#FECA57` yellow | BUSINESS_UNIT | `#B2BEC3` silver |
| TARGET_COLUMN | `#FF9FF3` pink | REQUIREMENT | `#00CEC9` cyan |
| CONSTRAINT | `#E17055` burnt orange | | |

### Tab 2 — 🔀 Lineage View

Renders a directed acyclic graph (Graphviz) of data lineage from any node.

**Controls:**
- **Start node** — any node in the graph (source nodes sorted first)
- **Direction** — UPSTREAM, DOWNSTREAM, or BIDIRECTIONAL
- **Max hops** — slider (1–8)

Click **Trace Lineage** to:
1. Run `GraphQueryLayer.traverse_multi_hop()` with the selected parameters
2. Render a colour-coded Graphviz DAG (`st.graphviz_chart`) — the start node is outlined in white
3. List all discovered paths below the diagram (up to 25 shown)
4. Show a node-type breakdown table and edge types traversed

**Reading the diagram:**
- Arrows follow data flow direction
- Each node box shows the node name and type
- Edge labels show the relationship type (e.g. `FEEDS_INTO`, `TRANSFORMS_TO`)

### Tab 3 — 💥 Impact Analysis

Models the ripple effect of a proposed change across the graph.

**Controls:**
- **Node to change** — any node in the graph
- **Change type** — MODIFY, DELETE, or ADD
- **Describe the change** — optional free-text description passed to the analysis

Click **Run Impact Analysis** to call `GraphQueryLayer.analyze_impact()` and display:

**Results layout:**

```
┌─────────────────────────────────────────────────────────┐
│  Overall Severity: HIGH  ·  Risk Score: 7.4 / 10        │
├────────────┬──────────────┬──────────────┬──────────────┤
│ Impacted   │ Impacted     │ Business     │ Lineage      │
│ Nodes: 12  │ Reports: 3   │ Units: 2     │ Paths: 5     │
├────────────┴──────────────┴──────────────┴──────────────┤
│  [Severity bar chart]  │  [Impact ripple network]        │
├─────────────────────────────────────────────────────────┤
│  Impacted Nodes table (Node · Type · Severity · Hops)   │
├─────────────────────────────────────────────────────────┤
│  Mitigation Recommendations                             │
│  Affected Business Units                               │
└─────────────────────────────────────────────────────────┘
```

**Severity bar chart** — horizontal bars grouped by CRITICAL / HIGH / MEDIUM / LOW / INFO.

**Impact ripple network** — radial Plotly scatter; the changed node is a white star at the centre; impacted nodes radiate outward in concentric rings by hop distance, coloured by severity.

**Impacted nodes table** — sortable by severity; columns: Node, Type, Severity, Hops, Remediation required, Completeness.

---

## Configuration

### Docker (config.yaml)

```yaml
agents:
  # Multi-Agent Delivery Pipeline
  delivery_agents:
    - name: "assessment_discovery"
      enabled: true
      display_name: "Assessment & Discovery Agent"
      system_prompt_template: "prompts/assessment_discovery.txt"
    - name: "data_architect"
      enabled: true
      display_name: "Data Architect Agent"
      system_prompt_template: "prompts/data_architect.txt"
    - name: "data_modeling"
      enabled: true
      display_name: "Data Modeling Agent"
      system_prompt_template: "prompts/data_modeling.txt"
    - name: "senior_data_engineering"
      enabled: true
      display_name: "Senior Data Engineering Agent"
      system_prompt_template: "prompts/senior_data_engineering.txt"
    - name: "quality_engineering"
      enabled: true
      display_name: "Quality Engineering Agent"
      system_prompt_template: "prompts/quality_engineering.txt"
    - name: "bsa"
      enabled: true
      display_name: "BSA Agent"
      system_prompt_template: "prompts/bsa_agent.txt"
    - name: "review_summary"
      enabled: true
      display_name: "Review & Summary Agent"
      system_prompt_template: "prompts/review_summary.txt"

  # Artifact output settings
  artifact_output:
    base_dir: "output"
    formats:
      ddl: "sql"
      tests: "py"
      summaries: "md"
      lineage: "json"
      sdlc: "md"
```

### Databricks (config.databricks.yaml)

Same `delivery_agents` block. The `artifact_output.base_dir` uses a Unity Catalog Volumes path:

```yaml
artifact_output:
  base_dir: "/Volumes/{catalog}/use_cases/app_data/delivery_output"
```

---

## Architecture

### Module Map

| Module | Purpose |
|--------|---------|
| `multi_agent_delivery.py` | 7-agent orchestrator, agent implementations, CLI entry point |
| `artifact_formatter.py` | Converts agent outputs to SQL, Python, and Markdown files |
| `feedback_loop.py` | Miss Analysis recording, querying, and agent context injection |
| `streamlit_artifact_viewer.py` | Tabbed artifact viewer for Streamlit |

### Agent Prompt Files

Located in `docker/prompts/` (and mirrored to `databricks/prompts/`):

| File | Agent |
|------|-------|
| `assessment_discovery.txt` | Assessment & Discovery |
| `data_architect.txt` | Data Architect |
| `data_modeling.txt` | Data Modeling |
| `senior_data_engineering.txt` | Senior Data Engineering |
| `quality_engineering.txt` | Quality Engineering |
| `bsa_agent.txt` | BSA |
| `review_summary.txt` | Review & Summary |

### Relationship to Existing Agents

The 7-agent delivery pipeline operates **alongside** the existing 8-agent BI-enhanced pipeline (in `agent_orchestration.py` and `bi_enhanced_agents.py`). The existing pipeline is not modified.

| Existing Pipeline (8 agents) | New Delivery Pipeline (7 agents) |
|-------------------------------|-----------------------------------|
| Requirements Analyzer | Assessment & Discovery |
| Architecture Designer | Data Architect |
| Code Generator | Data Modeling |
| Test Case Generator | Senior Data Engineering |
| Documentation Generator | Quality Engineering |
| Quality Validator | BSA |
| Lineage Mapper | Review & Summary |
| Impact Analyzer | -- |

The delivery pipeline focuses on **actionable output formats** (SQL, pytest, Markdown) rather than JSON, and includes the feedback loop for continuous improvement.

---

## Troubleshooting

### Pipeline fails at a specific agent

Check the `errors` field in the results dictionary. The feedback loop will have recorded the failure with details:

```python
results = orchestrator.execute(...)
if results['status'] == 'FAILED':
    print(results['errors'])
    print(results['feedback_summary'])
```

### No artifacts generated

Ensure the `output` directory is writable. On Databricks, verify the Volumes path exists:

```python
import os
os.makedirs("/Volumes/nidata_dev/use_cases/app_data/delivery_output", exist_ok=True)
```

### Import errors

Ensure `agent_orchestration.py` is in the same directory as `multi_agent_delivery.py`, or add the app directory to `sys.path`:

```python
import sys
sys.path.insert(0, "/path/to/docker/app")
```

### Low alignment score

Review the `path_to_100` field in the Review & Summary agent output. It lists prioritized action items to improve alignment:

```python
review = results['agent_outputs']['review_summary']
for item in review['path_to_100']:
    print(f"[{item['priority']}] {item['action']}")
```

---

**Built with NiData Multi-Agent Delivery Framework**
