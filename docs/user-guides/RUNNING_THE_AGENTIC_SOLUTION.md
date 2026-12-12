# Running the NiData Agentic Solution

## Complete Guide to Executing the AI-Powered Workflow

This guide provides comprehensive instructions for running the NiData agentic solution, viewing artifacts, and generating DDL scripts for your use cases.

> **New: Multi-Agent Delivery Pipeline** -- NiData now includes a 7-agent sequential delivery pipeline that produces production-ready SQL DDL, pytest suites, and Markdown deliverables. See the **[Multi-Agent Delivery Guide](MULTI_AGENT_DELIVERY_GUIDE.md)** for full documentation.

---

## Table of Contents

1. [Overview](#overview)
2. [Choosing a Pipeline](#choosing-a-pipeline)
3. [Prerequisites](#prerequisites)
4. [Option 1: Databricks Notebook (Recommended)](#option-1-databricks-notebook-recommended)
5. [Option 2: Command Line Interface](#option-2-command-line-interface)
6. [Option 3: Programmatic API](#option-3-programmatic-api)
7. [Multi-Agent Delivery Pipeline](#multi-agent-delivery-pipeline)
8. [Viewing Artifacts](#viewing-artifacts)
9. [Generating DDL Scripts](#generating-ddl-scripts)
10. [Troubleshooting](#troubleshooting)

---

## Overview

NiData offers **two agent pipelines** depending on your needs:

### 7-Agent Delivery Pipeline (Recommended for end-to-end delivery)

Produces **actionable artifacts** (SQL DDL, pytest suites, Markdown summaries, SDLC user stories):

| Agent | Purpose |
|-------|---------|
| Assessment & Discovery | Ingests BI requirements, scores completeness, identifies gaps |
| Data Architect | Medallion architecture, networking, security, RBAC, PII, NFRs |
| Data Modeling | Dimensions (SCD), Facts, grain definitions, relationships |
| Senior Data Engineering | PII masking SQL, transformation logic, pipeline configs, lineage |
| Quality Engineering | DQ tests, DDL validation, BI reconciliation tests |
| BSA Agent | Epics, Features, User Stories, Spikes |
| Review & Summary | Final audit, alignment scoring, Path to 100% Alignment |

### 8-Agent BI-Enhanced Pipeline (Original)

The original pipeline focused on BI metadata blending and graph-based analysis:

| Agent | Purpose |
|-------|---------|
| Requirements Analyzer | Extracts and validates business requirements |
| Architecture Designer | Designs Bronze/Silver/Gold layer architecture |
| Code Generator | Produces ETL and transformation code |
| Test Case Generator | Creates test cases with reconciliation |
| Documentation Generator | Produces technical specifications |
| Quality Validator | Detects PII and creates DQ rules |
| Lineage Mapper | Maps data flow from source to target |
| Impact Analyzer | Assesses downstream effects of changes |

---

## Choosing a Pipeline

| Need | Recommended Pipeline |
|------|---------------------|
| Production-ready DDL scripts | 7-Agent Delivery |
| Executable test suites | 7-Agent Delivery |
| SDLC artifacts (User Stories) | 7-Agent Delivery |
| Stakeholder-ready summaries | 7-Agent Delivery |
| BI metadata deep analysis | 8-Agent BI-Enhanced |
| Impact analysis with graph | 8-Agent BI-Enhanced |
| Both | Run both on the same use case |

---

## Prerequisites

Before running the agentic solution, ensure you have:

### Data Requirements
- [ ] Use case data loaded into the database
- [ ] Use Case ID ready (e.g., `UC-2026-001`)
- [ ] Source tables defined
- [ ] Optional: BI files (Tableau .twb/.twbx or Power BI metadata)

### Environment Setup

**For Databricks:**
- [ ] Schema deployed (`01_Deploy_Schema` notebook executed)
- [ ] CSV data loaded (`02_Load_CSV_Data` notebook executed)
- [ ] Appropriate cluster permissions

**For Docker/Standalone:**
- [ ] Docker environment running (`docker-compose up`)
- [ ] Database accessible
- [ ] Python dependencies installed

---

## Option 1: Databricks Notebook (Recommended)

The easiest way to run the agentic solution is through the Databricks notebook.

### Step-by-Step Instructions

1. **Open the Notebook**
   ```
   Navigate to: /Repos/<your-username>/NiData/databricks/notebooks/05_Run_Agentic_Solution
   ```

2. **Configure Your Use Case**
   ```python
   # In the Configuration cell, set:
   USE_CASE_ID = "UC-2026-001"  # Your use case ID
   ENVIRONMENT = "dev"          # or "prod"

   # Optional: Include BI files for enhanced analysis
   BI_FILES = ["/Volumes/nidata_dev/use_cases/app_data/bi_files/your_dashboard.twb"]

   # Optional: Run specific agents only
   AGENTS_TO_RUN = []  # Empty = all agents
   ```

3. **Run All Cells**
   - Execute cells in order from top to bottom
   - The workflow will automatically:
     - Load use case data from database
     - Initialize the orchestrator
     - Execute all 8 agents
     - Store results and artifacts

4. **Review Results**
   - Workflow summary displayed at the end
   - Detailed agent results available
   - Results saved to `orchestration.workflow_executions` table

### Notebook Quick Reference

| Notebook | Purpose |
|----------|---------|
| `05_Run_Agentic_Solution.py` | Execute the agentic workflow |
| `06_View_Use_Case_Artifacts.py` | View all generated artifacts |
| `07_Generate_DDL_Scripts.py` | Generate database scripts |

---

## Option 2: Command Line Interface

For automation and CI/CD integration, use the CLI runner.

### Basic Usage

```bash
# Navigate to the app directory
cd docker/app

# Run full workflow for a use case
python run_agentic_solution.py --use-case-id UC-2026-001

# Run specific agents only
python run_agentic_solution.py --use-case-id UC-2026-001 \
    --agents requirements_analyzer quality_validator

# Include BI files for enhanced analysis
python run_agentic_solution.py --use-case-id UC-2026-001 \
    --bi-files /path/to/sales.twb /path/to/dashboard.twbx

# Production environment
python run_agentic_solution.py --use-case-id UC-2026-001 \
    --environment prod

# Dry run (validate without executing)
python run_agentic_solution.py --use-case-id UC-2026-001 --dry-run
```

### Interactive Mode

```bash
# Start interactive mode with prompts
python run_agentic_solution.py --interactive
```

Interactive mode will prompt for:
1. Use Case ID
2. Agents to run (or all)
3. BI files to include
4. Confirmation before execution

### Configuration File

Create a JSON configuration file for repeatable executions:

```json
{
  "use_case_id": "UC-2026-001",
  "agents": ["requirements_analyzer", "quality_validator", "impact_analyzer"],
  "bi_files": ["/path/to/dashboard.twb"],
  "environment": "dev",
  "output_dir": "artifacts"
}
```

Run with:
```bash
python run_agentic_solution.py --from-file workflow_config.json
```

### CLI Options Reference

| Option | Short | Description |
|--------|-------|-------------|
| `--use-case-id` | `-u` | Use case ID to process |
| `--agents` | `-a` | Specific agents to run |
| `--bi-files` | `-b` | BI files to include |
| `--environment` | `-e` | Environment (dev/staging/prod) |
| `--config` | `-c` | Path to config file |
| `--dry-run` | `-d` | Validate without executing |
| `--output-dir` | `-o` | Output directory |
| `--interactive` | `-i` | Interactive mode |
| `--from-file` | `-f` | Run from JSON config |
| `--list-agents` | | List available agents |
| `--quiet` | `-q` | Suppress verbose output |

---

## Option 3: Programmatic API

For integration into your own Python applications:

```python
from run_agentic_solution import AgenticSolutionRunner

# Initialize the runner
runner = AgenticSolutionRunner(
    config_path="config.yaml",
    environment="dev"
)

# Load use case data (or provide your own dict)
use_case_data = runner.load_use_case_data("UC-2026-001")

# Execute the workflow
results = runner.run(
    use_case_id="UC-2026-001",
    agents=None,  # None = all agents
    bi_files=["dashboard.twb"],
    dry_run=False,
    output_dir="artifacts"
)

# Check results
if results['status'] == 'COMPLETED':
    print(f"Success! Workflow ID: {results['workflow_id']}")
    print(f"Total cost: ${results['total_cost']:.4f}")
else:
    print(f"Failed: {results['errors']}")
```

### Using the BI-Enhanced Orchestrator Directly

```python
from bi_enhanced_orchestration import BIEnhancedOrchestrator

# Initialize
orchestrator = BIEnhancedOrchestrator(
    config_path="config.yaml",
    environment="dev"
)

# Prepare use case data
use_case_data = {
    'use_case_id': 'UC-2026-001',
    'use_case_name': 'Sales Analytics Pipeline',
    'source_tables': [...],
    'transformation_rules': [...],
    'data_quality_rules': [...]
}

# Execute with BI metadata
results = orchestrator.execute_bi_enhanced_workflow(
    use_case_id="UC-2026-001",
    use_case_data=use_case_data,
    bi_files=["sales_dashboard.twb"],
    agent_names=None  # All agents
)
```

---

## Multi-Agent Delivery Pipeline

The 7-agent delivery pipeline is the recommended approach for producing production-ready artifacts.

### CLI

```bash
cd docker/app

python multi_agent_delivery.py \
  --use-case-id UC-2026-001 \
  --use-case-file use_case_data.json \
  --platform databricks \
  --output-dir output
```

### Programmatic API

```python
from multi_agent_delivery import MultiAgentDeliveryOrchestrator

orchestrator = MultiAgentDeliveryOrchestrator(
    config=config,
    platform="databricks",
    output_dir="output",
)

results = orchestrator.execute(
    use_case_id="UC-2026-001",
    use_case_data=use_case_data,
    bi_metadata=bi_metadata,
)

print(f"Status: {results['status']}")
print(f"Alignment: {results['agent_outputs']['review_summary']['alignment_score']}%")
```

### Streamlit UI

1. Open the NiData Streamlit app
2. Click **"Delivery Artifacts"** in the sidebar
3. Use the **Launch Pipeline** form or view existing artifacts

### Output Artifacts

| File | Format | Purpose |
|------|--------|---------|
| `sql/ddl_complete.sql` | SQL | Complete DDL for Bronze/Silver/Gold/Semantic |
| `tests/test_suite.py` | Python | Pytest suite (DQ, PII, reconciliation) |
| `delivery_summary.md` | Markdown | Executive summary for stakeholders |
| `sdlc_artifacts.md` | Markdown | Epics, Features, User Stories |
| `metadata/lineage_metadata.json` | JSON | Source-to-Gold lineage |

For comprehensive documentation, see the **[Multi-Agent Delivery Guide](MULTI_AGENT_DELIVERY_GUIDE.md)**.

---

## Viewing Artifacts

After running the agentic solution, view all generated artifacts.

### Using the Streamlit Artifact Viewer (Delivery Pipeline)

For delivery pipeline artifacts, use the built-in Streamlit viewer:

1. Open the NiData Streamlit app
2. Click **"Delivery Artifacts"** in the sidebar
3. Select a use case from the dropdown
4. Browse tabs: Summary, DDL Script, Test Suite, SDLC, Lineage, Feedback Loop, Pipeline Status
5. Download any artifact directly from the viewer

### Using the Artifacts Viewer Notebook

1. **Open the Notebook**
   ```
   Navigate to: /Repos/<your-username>/NiData/databricks/notebooks/06_View_Use_Case_Artifacts
   ```

2. **Set Your Use Case ID**
   ```python
   USE_CASE_ID = "UC-2026-001"
   ```

3. **Run All Cells**

   The notebook displays:
   - Executive Summary with metrics
   - Functional Requirements
   - Non-Functional Requirements
   - Data Quality Rules
   - Transformation Rules
   - Source Systems & Tables
   - Stakeholders
   - Agent Execution History
   - Generated Artifacts (files)
   - Data Lineage Visualization

4. **Export for Presentation**
   ```python
   EXPORT_TO_HTML = True  # Enable HTML export
   ```

### Artifact Locations

**Delivery Pipeline (7-agent):**

| Platform | Location |
|----------|----------|
| Databricks | `/Volumes/{catalog}/use_cases/app_data/delivery_output/{use_case_id}/` |
| Docker | `docker/output/{use_case_id}/` |

**BI-Enhanced Pipeline (8-agent):**

| Platform | Location |
|----------|----------|
| Databricks | `/Volumes/{catalog}/use_cases/app_data/artifacts/{use_case_id}/` |
| Docker | `docker/artifacts/{use_case_id}/` |

---

## Generating DDL Scripts

Generate database scripts for deploying your use case schema.

### Using the DDL Generator Notebook

1. **Open the Notebook**
   ```
   Navigate to: /Repos/<your-username>/NiData/databricks/notebooks/07_Generate_DDL_Scripts
   ```

2. **Configure Options**
   ```python
   USE_CASE_ID = "UC-2026-001"
   OUTPUT_FORMAT = "databricks"  # or "postgresql", "generic"

   # Include/exclude layers
   INCLUDE_BRONZE_LAYER = True
   INCLUDE_SILVER_LAYER = True
   INCLUDE_GOLD_LAYER = True
   INCLUDE_DQ_VIEWS = True
   ```

3. **Run All Cells**
   - DDL script generated and displayed
   - Exported to volumes for download

### Using the CLI

```bash
cd docker/app

# Generate Databricks DDL
python ddl_generator.py --use-case-id UC-2026-001 --format databricks

# Generate PostgreSQL DDL
python ddl_generator.py --use-case-id UC-2026-001 --format postgresql

# Generate all formats
python ddl_generator.py --use-case-id UC-2026-001 --all-formats

# Custom output directory
python ddl_generator.py --use-case-id UC-2026-001 --output-dir ./ddl_scripts

# Exclude certain layers
python ddl_generator.py --use-case-id UC-2026-001 --no-bronze --no-dq
```

### DDL CLI Options

| Option | Description |
|--------|-------------|
| `--format` | Output format (databricks/postgresql/generic) |
| `--all-formats` | Generate all formats |
| `--catalog` | Catalog/database name |
| `--output-dir` | Output directory |
| `--no-bronze` | Exclude Bronze layer |
| `--no-silver` | Exclude Silver layer |
| `--no-gold` | Exclude Gold layer |
| `--no-dq` | Exclude DQ views |
| `--no-comments` | Exclude documentation comments |
| `--stdout` | Print to screen instead of file |

### Generated DDL Structure

```
{use_case_id}_{format}_{timestamp}.sql
├── Bronze Layer (raw data landing)
│   └── {table}_raw tables
├── Silver Layer (cleaned data)
│   └── {table} tables with transformations
├── Gold Layer (business-ready)
│   ├── {use_case}_summary
│   └── {use_case}_fact
└── Data Quality Views
    ├── dq_results_{use_case}
    └── dq_summary_{use_case}
```

---

## Troubleshooting

### Common Issues

#### "Use case not found"
- Ensure data is loaded via `02_Load_CSV_Data` notebook
- Verify the exact Use Case ID spelling

#### Module import errors
- Run notebook cells in order
- Restart Python after pip install cells
- Verify paths are correctly configured

#### Permission errors
- Check Unity Catalog permissions
- Verify cluster has access to volumes
- Contact workspace admin for elevated permissions

#### Workflow execution fails
- Check error messages in results
- Verify LLM endpoint is accessible
- Check cost limits not exceeded

### Getting Help

- Check logs in `orchestration.agent_executions` table
- Review workflow results JSON
- Refer to `/docs/user-guides/` for detailed documentation

### Support

For issues and feedback:
- GitHub: https://github.com/cathykiriakos/NiData/issues
- Documentation: `/docs/` directory

---

## Summary

| Task | Notebook | CLI | Streamlit |
|------|----------|-----|-----------|
| Run 7-Agent Delivery Pipeline | -- | `multi_agent_delivery.py` | "Delivery Artifacts" sidebar |
| Run 8-Agent BI Pipeline | `05_Run_Agentic_Solution.py` | `run_agentic_solution.py` | -- |
| View Delivery Artifacts | -- | -- | "Delivery Artifacts" sidebar |
| View BI Pipeline Artifacts | `06_View_Use_Case_Artifacts.py` | -- | -- |
| Generate DDL | `07_Generate_DDL_Scripts.py` | `ddl_generator.py` | -- |

### Recommended Workflow

1. Load your use case data (CSV or Streamlit UI)
2. Run the **7-agent delivery pipeline** for production-ready artifacts
3. Review artifacts in the Streamlit Artifact Viewer (DDL, Tests, Summary, SDLC)
4. Submit feedback via the Feedback Loop tab
5. Present the `delivery_summary.md` to stakeholders for sign-off
6. Deploy `ddl_complete.sql` to your target environment
7. Run `test_suite.py` to validate the deployment
8. Use `sdlc_artifacts.md` for sprint planning

Optionally, run the **8-agent BI-enhanced pipeline** for deeper BI metadata analysis and graph-based impact assessment.
