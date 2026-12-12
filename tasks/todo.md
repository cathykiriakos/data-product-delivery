# NiData Task Tracker

## Active Task

_None._

## Backlog

_Empty._

## Completed

### Databricks MCP Integration + E2E Test Automation
*Completed: 2026-03-16*

**What changed:**
- `mcp.json` — Added `DatabricksManagedMCP` (HTTP, disabled; requires Unity Catalog SQL functions pre-registered) and `NiDataDatabricks` (custom stdio server, enabled; 8 tools in `alwaysAllow`)
- `databricks/mcp_server/__init__.py` (new) — module init
- `databricks/mcp_server/nidata_databricks_mcp.py` (new) — Custom MCP server using `FastMCP` + `databricks-sdk`. 8 tools: `nidata_health_check`, `nidata_list_use_cases`, `nidata_query_catalog`, `nidata_setup_schema`, `nidata_load_csv_data`, `nidata_run_delivery_pipeline`, `nidata_get_use_case_artifacts`, `nidata_create_workspace`. Uses Statement Execution API for all SQL; `nidata_run_delivery_pipeline` submits a Databricks Job for notebook `05_Run_Agentic_Solution.py` or falls back to standalone subprocess.
- `tests/e2e_databricks/__init__.py` (new) — module init
- `tests/e2e_databricks/conftest.py` (new) — session-scoped fixtures: `databricks_client`, `test_catalog`, `test_schema`, `test_run_id`, `warehouse_id`, `sql_executor`, `setup_and_teardown`. Auto-skips if `DATABRICKS_HOST`/`DATABRICKS_TOKEN` not set.
- `tests/e2e_databricks/test_databricks_e2e.py` (new) — 5 test classes, 20+ tests: `TestDatabricksConnectivity`, `TestSchemaSetup` (parametrized over 22 tables), `TestCSVDataLoading` (parametrized over 21 CSV files + row count checks), `TestDeliveryPipeline`, `TestArtifactValidation`
- `tests/run_databricks_e2e.py` (new) — CLI runner with auto-.env loading, `--test <category>`, `--no-pipeline`, `--verbose` flags
- `requirements-dev.txt` — Added `mcp>=1.0.0`, `databricks-sdk>=0.32.0`, `pytest-asyncio>=0.23.0`

**Verification steps:**
```bash
pip install -r requirements-dev.txt

# Test MCP server CLI
python databricks/mcp_server/nidata_databricks_mcp.py --help

# Run E2E (connectivity + schema + data only, no LLM pipeline)
export DATABRICKS_HOST=https://your-workspace.azuredatabricks.net
export DATABRICKS_TOKEN=dapi...
export NIDATA_CATALOG=nidata_dev
python tests/run_databricks_e2e.py --no-pipeline

# Full E2E including delivery pipeline
export ANTHROPIC_API_KEY=sk-ant-...
python tests/run_databricks_e2e.py
```

**Design notes:**
- Custom MCP uses PAT auth (simpler than OAuth, works in CI/CD)
- `DatabricksManagedMCP` is disabled because it requires Unity Catalog SQL functions (not Delta tables) to be pre-registered server-side
- Test isolation via `NIDATA_CATALOG` (default `nidata_dev`); set `NIDATA_E2E_CLEANUP=1` to drop schema after tests
- Pipeline runs as a Databricks Job (notebook path: `/Repos/NiData/databricks/notebooks/05_Run_Agentic_Solution`) to keep Spark inside the cluster

## Completed

### CodeGraphContext Integration — NiData AI Context Layer
*Completed: 2026-03-15*

**What changed:**
- `mcp.json` (new) — MCP server config at repo root; exposes 10 cgc tools to all domain agents via `cgc mcp start`
- `.cgcignore` (new) — excludes venv, `__pycache__`, build artifacts, runtime data dirs (`docker/output/`, `docker/logs/`), Docker SQL infra, Databricks volumes, docs archive, pitchbook materials, IDE dirs
- `requirements-dev.txt` (new) — dev dependency file; tracks `codegraphcontext>=0.3.1` and `kuzu>=0.11.0`; must NOT be added to `docker/requirements.txt`
- All four `.claude/skills/*/SKILL.md` — added `## Graph Context Protocol` section before `## Interaction with Other Agents`; DE, BI, ML get Impact Analysis + Platform Routing Tracing sub-sections; Governance also gets Code Quality Audits sub-section
- Root `README.md` — added `## 🧠 AI Context Layer — CodeGraphContext` section after Platform-Agnostic Architecture section; explains business-domain vs code-structure graph distinction, setup commands, example queries
- `cgc index .` — initial graph build completed; NiData repo indexed in KùzuDB at `~/.codegraphcontext/`

**Verification:**
- `cgc --version` → `CodeGraphContext 0.3.1`
- `cgc list` → NiData repo listed as indexed
- `mcp.json` exists at repo root; valid JSON; 10 tools in `alwaysAllow`
- `.cgcignore` exists at repo root; excludes `docker/logs/`, `.git/`, `__pycache__/`
- All four SKILL.md files contain `## Graph Context Protocol` section
- Root `README.md` contains `AI Context Layer — CodeGraphContext` section
- `kuzu` installed as required backend; added to `requirements-dev.txt`

**Notes:**
- `cgc.exe` is installed at `C:\Users\cathy\AppData\Roaming\Python\Python313\Scripts\` — this directory must be on PATH for `cgc mcp start` to work from `mcp.json`. Add it to system PATH or user PATH via Windows Settings → Advanced System Settings → Environment Variables.
- Installed version is 0.3.1 (plan specified 0.3.0; 0.3.1 is the latest available and is backward-compatible)
- KùzuDB is not bundled with `codegraphcontext` — must be installed separately via `pip install kuzu`

---

### Platform-Agnostic / Multi-Backend Strategy
*Completed: 2026-03-15*

**What changed:**
- All four `.claude/skills/*/SKILL.md` files refactored: replaced "Technology Stack" table with "Abstract Layer Architecture" + "Current Platform Implementations" sections; added three new rules (Agnostic-First, Dynamic Routing Constraint, Extensibility by Config) to each
- `CLAUDE.md` RACI Matrix: added "Platform routing / dialect translation" row (DE = R/A, all others = I)
- `CLAUDE.md` Codebase Mapping: renamed left column from enterprise tool names to abstract layer names; updated descriptions accordingly
- Root `README.md`: added "Platform-Agnostic Architecture" section with abstract layer → current implementation matrix; added "Extensibility" subsection
- `docker/README.md`: added abstract platform framing paragraph (Docker = one concrete instantiation)
- `databricks/README.md`: mirrored Docker framing (Databricks = one concrete instantiation)

**Verification:**
- All four SKILL.md files: no hardcoded platform names in the Architecture section; abstract layers used; routing constraint rule present
- Root `README.md`: contains "Platform-Agnostic Architecture" section and "Extensibility" subsection
- `CLAUDE.md` RACI: contains "Platform routing / dialect translation" row with DE = R/A
- `docker/README.md` and `databricks/README.md`: each contains one-paragraph abstract platform framing

---

### Scaffold Multi-Agent Enterprise Data Program Skills
*Completed: 2026-03-15*

**What changed:**
- Created `.claude/skills/` directory with four domain-scoped SKILL.md files (data-governance, data-engineering, business-intelligence, machine-learning)
- Each SKILL.md uses YAML frontmatter trigger convention + Markdown instructions (Level 1 + Level 2 loading)
- Appended Cross-Domain RACI section to `CLAUDE.md` covering conflict resolution priority and RACI matrix

**Verification:**
- `.claude/skills/` has four subdirectories, each with a valid SKILL.md
- Each SKILL.md has a `---` YAML frontmatter block with `name` and `description`
- `CLAUDE.md` contains the new "## Cross-Domain Agent RACI" section after "Key Patterns"

---
## How to Use This File
- One task at a time. Write the plan here before touching code.
- Check items off as you go.
- Add a **Review** section when done: what changed, how it was verified.
