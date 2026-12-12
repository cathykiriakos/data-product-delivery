# NiData Documentation

Welcome to the NiData documentation! This directory contains all user guides, developer guides, and archived documentation.

## 📁 Documentation Structure

### User Guides

Documentation for using and deploying NiData:

#### Multi-Agent Delivery Pipeline (NEW)
- **[Multi-Agent Delivery Guide](user-guides/MULTI_AGENT_DELIVERY_GUIDE.md)** - Complete 7-agent pipeline documentation
- 7-agent sequential chain: Assessment, Architecture, Modeling, Engineering, Quality, BSA, Review
- Output: SQL DDL, pytest suites, Markdown summaries, SDLC artifacts
- Feedback Loop / Miss Analysis for continuous improvement
- Streamlit artifact viewer with tabbed UI

#### Running Agents
- **[Running the Agentic Solution](user-guides/RUNNING_THE_AGENTIC_SOLUTION.md)** - All execution options (notebook, CLI, API)

#### Deployment
- **[Deployment Guide](user-guides/deployment/DEPLOYMENT_GUIDE.md)** - Complete deployment overview
- **[Databricks Deployment](user-guides/deployment/databricks-deployment.md)** - Comprehensive Databricks guide
- **[Databricks Quick Start](user-guides/deployment/databricks-quickstart.md)** - Get started in 5 minutes
- **[Databricks Full Guide](user-guides/deployment/DATABRICKS_DEPLOYMENT.md)** - Detailed Databricks deployment
- **[Docker Deployment](user-guides/deployment/docker-deployment.md)** - Docker deployment guide

#### BI Metadata Intelligence
- **[BI Metadata Intelligence Guide](user-guides/BI_METADATA_INTELLIGENCE.md)** - Complete BI integration guide
- Tableau PostgreSQL direct connection
- Power BI XMLA endpoint integration
- LOD expression and DAX measure extraction
- PII detection and masking
- Knowledge graph and impact analysis

#### Operations
- **[Managing Reference Data](user-guides/operations/MANAGING_REFERENCE_DATA.md)** - Reference data management
- **[Troubleshooting](user-guides/operations/TROUBLESHOOTING.md)** - General troubleshooting
- **[Docker Troubleshooting](user-guides/operations/troubleshooting-docker.md)** - Docker-specific issues

#### Testing
- **[Testing Complete Guide](user-guides/testing/TESTING_COMPLETE_GUIDE.md)** - Comprehensive testing guide
- **[Testing Quick Start](user-guides/testing/TESTING_QUICK_START.md)** - Quick testing guide
- **[Databricks Testing](user-guides/testing/TESTING_GUIDE_DATABRICKS.md)** - Testing in Databricks
- **[VS Code Testing](user-guides/testing/TESTING_GUIDE_VSCODE.md)** - Testing in VS Code

### Developer Guides

Documentation for developers contributing to NiData:

- **[Claude Code Setup](developer-guides/claude-code-setup.md)** - Setting up Claude Code for development
- **[UI Styling Guide](developer-guides/UI_STYLING_GUIDE.md)** - UI design and styling guidelines
- **[Container Rebuild](developer-guides/CONTAINER_REBUILD.md)** - Rebuilding Docker containers
- **[AI Context Layer](../README.md#-ai-context-layer--codegraphcontext)** - CodeGraphContext code-structure graph: setup, `mcp.json`, `.cgcignore`, `requirements-dev.txt`

### Archive

Historical documentation and session summaries:

#### Session Summaries
- **[Session Summary](archive/session-summaries/SESSION_SUMMARY.md)** - Development session notes
- **[Rebrand Summary](archive/session-summaries/REBRAND_SUMMARY.md)** - Rebranding project notes

#### Implementation Notes
- **[Business Domain Fix](archive/implementation-notes/BUSINESS_DOMAIN_FIX_SUMMARY.md)** - Business domain implementation
- **[Deployment Notes](archive/implementation-notes/DEPLOYMENT_NOTES.md)** - Deployment implementation notes

---

## 🚀 Quick Links

### Getting Started
1. **New to NiData?** Start with the [main README](../README.md)
2. **Run the delivery pipeline?** See [Multi-Agent Delivery Guide](user-guides/MULTI_AGENT_DELIVERY_GUIDE.md)
3. **Databricks deployment?** See [Databricks Quick Start](user-guides/deployment/databricks-quickstart.md)
4. **Docker deployment?** See [Docker Deployment](user-guides/deployment/docker-deployment.md)
5. **BI Integration?** See [BI Metadata Intelligence Guide](user-guides/BI_METADATA_INTELLIGENCE.md)

### Common Tasks
- **Running the delivery pipeline**: [Multi-Agent Delivery Guide](user-guides/MULTI_AGENT_DELIVERY_GUIDE.md)
- **Running individual agents**: [Running the Agentic Solution](user-guides/RUNNING_THE_AGENTIC_SOLUTION.md)
- **Deploying schema**: [Databricks Deployment](user-guides/deployment/databricks-deployment.md)
- **Loading data**: [Databricks Deployment](user-guides/deployment/databricks-deployment.md) → CSV Loading section
- **BI metadata extraction**: [BI Metadata Intelligence](user-guides/BI_METADATA_INTELLIGENCE.md)
- **Troubleshooting errors**: [Troubleshooting Guide](user-guides/operations/TROUBLESHOOTING.md)
- **Managing reference data**: [Reference Data Guide](user-guides/operations/MANAGING_REFERENCE_DATA.md)

### Development
- **Setting up dev environment**: [Claude Code Setup](developer-guides/claude-code-setup.md)
- **Running tests**: [Testing Guide](user-guides/testing/TESTING_COMPLETE_GUIDE.md)
- **UI development**: [UI Styling Guide](developer-guides/UI_STYLING_GUIDE.md)

---

## 📚 Additional Resources

- **Main Repository**: [NiData GitHub](https://github.com/cathykiriakos/NiData)
- **Databricks Documentation**: [Databricks Docs](https://docs.databricks.com/)
- **Unity Catalog**: [Unity Catalog Guide](https://docs.databricks.com/data-governance/unity-catalog/index.html)
- **Delta Lake**: [Delta Lake Docs](https://docs.delta.io/)

---

## 🤝 Contributing to Documentation

When adding or updating documentation:

1. **User guides** go in `user-guides/` (deployment, operations, testing)
2. **Developer guides** go in `developer-guides/` (development, architecture, contributing)
3. **Historical content** goes in `archive/` (session notes, implementation history)

Keep documentation:
- ✅ Clear and concise
- ✅ Up to date with code changes
- ✅ Well-organized with proper headers
- ✅ Cross-referenced with related docs
