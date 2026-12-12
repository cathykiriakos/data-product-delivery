# NiData Docker Platform-Agnostic Solution

This directory contains the platform-agnostic Docker deployment of NiData, designed to run on any infrastructure with Docker support.

---

## 🎯 Deployment Modes

NiData supports **two deployment modes** with automatic mode detection:

### 1. **Standalone Mode** (Default - Platform-Agnostic Docker)

**Best for:** Development, testing, cloud VMs (AWS, Azure, GCP), on-premises servers

**Features:**
- ✅ Runs anywhere with Docker
- ✅ PostgreSQL database (no Databricks required)
- ✅ No vendor lock-in
- ✅ Fully portable and repeatable
- ✅ Development and production ready

**Environment Variables:**
```bash
DEPLOYMENT_MODE=standalone
PLATFORM_TYPE=standalone
```

**Configuration:** `config/config.standalone.yaml`

---

### 2. **Databricks Mode**

**Best for:** Databricks workspace deployments

**Features:**
- ✅ Unity Catalog integration
- ✅ PySpark and Databricks SDK
- ✅ Agent Bricks orchestration
- ✅ Databricks SQL execution

**Environment Variables:**
```bash
DEPLOYMENT_MODE=databricks
PLATFORM_TYPE=databricks
```

**Configuration:** `config/config.prod.yaml` or `config/config.dev.yaml`

---

## 📁 Directory Structure

```
docker/
├── app/                    # Python application code
│   ├── streamlit_app.py   # Main Streamlit web application
│   ├── schema_setup.py    # Database schema initialization
│   ├── csv_bulk_loader.py # Bulk CSV data loading
│   ├── agent_orchestration.py  # AI agent framework
│   ├── tableau_integration.py  # Tableau data extraction
│   ├── utils/             # Utility modules
│   │   └── error_manager.py    # Error notification system
│   └── assets/            # Static assets (logos, images)
│       ├── README.md      # Logo integration guide
│       └── NiData_Logo.png     # NiData logo (ADD THIS FILE)
├── config/                 # Configuration files
│   ├── config.yaml        # Base configuration
│   ├── config.dev.yaml    # Development overrides
│   ├── config.prod.yaml   # Production overrides (Databricks)
│   ├── config.standalone.yaml  # Standalone mode config
│   └── .env.example       # Environment variables template
├── docker/                 # Docker infrastructure
│   ├── Dockerfile         # Base Docker image
│   ├── Dockerfile.streamlit    # Streamlit-specific image
│   ├── docker-compose.yml # Service orchestration
│   ├── nginx.conf         # Nginx reverse proxy config
│   ├── schema.sql         # Initial database schema
│   └── ssl/               # SSL certificates (production)
├── docs/                   # Documentation
│   ├── TROUBLESHOOTING.md # Comprehensive troubleshooting guide
│   └── CONTAINER_REBUILD.md    # Container rebuild instructions
├── prompts/                # AI agent prompts
├── uploads/                # File upload directory
├── artifacts/              # Agent-generated outputs
├── logs/                   # Application logs
├── requirements.txt        # Python dependencies
└── README.md              # This file
```

## 🚀 Quick Start

### Prerequisites

- Docker 20.10+ and Docker Compose 2.0+
- 4GB RAM minimum, 8GB recommended
- 10GB disk space

### 1. Environment Setup

```bash
cd docker
cp config/.env.example config/.env
```

Edit `config/.env` and set:
- `POSTGRES_PASSWORD` - Strong database password
- `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` - For AI agents (optional)

### 2. Start Services

**Development mode** (with database admin interface):
```bash
cd docker
docker-compose -f docker-compose.yml --profile development up -d
```

**Production mode**:
```bash
cd docker
docker-compose -f docker-compose.yml up -d
```

**With Tableau integration**:
```bash
docker-compose -f docker-compose.yml --profile tableau up -d
```

### 3. Access the Application

- **Streamlit UI**: http://localhost:8501
- **Adminer (dev)**: http://localhost:8080
  - Server: `postgres`
  - Username: `nidata`
  - Password: (from .env)
  - Database: `nidata`

## 📊 Services

| Service | Description | Port |
|---------|-------------|------|
| postgres | PostgreSQL 15 database | 5432 |
| streamlit-app | Web interface | 8501 |
| agent-orchestrator | AI agents (manual exec) | - |
| csv-loader | Bulk data loading | - |
| adminer | Database UI (dev only) | 8080 |
| nginx | Reverse proxy (prod only) | 80, 443 |

## 🛠️ Common Operations

### View Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f streamlit-app
```

### Run AI Agents

```bash
# Execute into the agent container
docker exec -it nidata-agent-orchestrator bash

# Run an agent
python agent_orchestration.py --agent requirements_analyzer --use-case UC_123
```

### Load CSV Data

```bash
# Place CSV files in uploads/ directory
cp my_data.csv uploads/

# CSV loader will automatically process files
docker-compose logs -f csv-loader
```

### Database Backup

```bash
docker exec nidata-postgres pg_dump -U nidata nidata > backup_$(date +%Y%m%d).sql
```

### Database Restore

```bash
cat backup.sql | docker exec -i nidata-postgres psql -U nidata nidata
```

## 🔧 Configuration

### config/config.yaml

Base configuration shared across all environments.

### config/config.dev.yaml

Development overrides:
- Debug logging enabled
- Table optimizations disabled
- Console-only logging

### config/config.prod.yaml

Production overrides:
- Minimal logging
- All optimizations enabled
- Unity Catalog logging
- Notifications enabled

## 🧪 Testing

Run integration tests:

```bash
cd docker
python -m pytest tests/ -v
```

## 📈 Monitoring

Monitor service health:

```bash
docker-compose ps
docker stats
```

Check application logs:

```bash
tail -f logs/nidata_*.log
```

## 🛑 Stopping Services

```bash
# Stop all services
docker-compose down

# Stop and remove volumes (⚠️ deletes all data)
docker-compose down -v
```

## 🔐 Security

### Production Checklist

- [ ] Change default PostgreSQL password
- [ ] Configure SSL certificates in `docker/ssl/`
- [ ] Enable nginx reverse proxy profile
- [ ] Set strong API keys
- [ ] Configure firewall rules
- [ ] Enable Docker secrets for sensitive data
- [ ] Regular security updates

### SSL Setup

For production with nginx:

```bash
# Generate self-signed cert (development)
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout docker/ssl/key.pem \
  -out docker/ssl/cert.pem

# Or use Let's Encrypt for production
```

## 📦 Updating

Pull latest changes and rebuild:

```bash
git pull
docker-compose build --no-cache
docker-compose up -d
```

## 🐛 Troubleshooting

For comprehensive troubleshooting, see **[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)**

### Common Issues - Quick Fixes

#### Issue 1: "No module named 'psycopg2'"

**Error:** `Could not fetch from database: No module named 'psycopg2'`

**Cause:** Container built before psycopg2-binary was added to requirements.txt

**Solution:** **Rebuild containers** (see [docs/CONTAINER_REBUILD.md](docs/CONTAINER_REBUILD.md))

```bash
cd docker/docker
docker-compose down
docker-compose build --no-cache
docker-compose --profile development up -d
```

---

#### Issue 2: Databricks Errors in Standalone Mode

**Error:** `Databricks connection issue: [JAVA_GATEWAY_EXITED]`

**Expected Behavior:** This is **normal** in standalone Docker deployment

**Solution:** Verify deployment mode is set correctly:

```bash
docker exec nidata-streamlit env | grep DEPLOYMENT_MODE
# Should output: DEPLOYMENT_MODE=standalone
```

If set to standalone, these errors should be suppressed. If you still see them, rebuild:

```bash
cd docker/docker
docker-compose down
docker-compose build --no-cache
docker-compose up -d
```

---

#### Issue 3: Logo Not Displaying

**Symptoms:** Seeing 🎯 emoji instead of NiData logo

**Solution:** Add logo file and rebuild (see [app/assets/README.md](app/assets/README.md))

```bash
# 1. Add logo file
cp /path/to/NiData_Logo.png ~/NiData/docker/app/assets/

# 2. Rebuild Streamlit container
cd docker/docker
docker-compose build streamlit-app
docker-compose up -d
```

---

#### Issue 4: Database Connection Failed

**Error:** `Database connection failed: Connection refused`

**Solution:**

```bash
# 1. Check if postgres is running and healthy
docker ps | grep postgres

# 2. View postgres logs
docker logs nidata-postgres

# 3. Test connection manually
docker exec nidata-postgres psql -U nidata -c "SELECT 1;"

# 4. Restart postgres if needed
docker restart nidata-postgres
```

---

#### Issue 5: Container Rebuild Required

**When to rebuild:**
- ✅ Added/updated Python dependencies in `requirements.txt`
- ✅ Modified Dockerfile or Dockerfile.streamlit
- ✅ Added logo or asset files
- ✅ Changed configuration files (if using baked-in config)

**How to rebuild:**

See comprehensive guide: **[docs/CONTAINER_REBUILD.md](docs/CONTAINER_REBUILD.md)**

```bash
cd docker/docker
docker-compose down
docker-compose build --no-cache
docker-compose --profile development up -d
```

---

### Error Notification System

NiData includes a built-in error notification widget (upper-right corner of UI):

- **🚨 CRITICAL (Red)** - Requires immediate action (database failures, missing dependencies)
- **⚠️ WARNING (Yellow)** - Reduced functionality (configuration issues)
- **ℹ️ INFO (Blue)** - Informational (deployment mode, feature availability)

**Each error includes:**
- Clear description
- Root cause analysis
- Step-by-step resolution instructions
- Documentation links

**To view errors:**
1. Look for notification badge in upper-right corner
2. Click to expand error details
3. Follow resolution steps
4. Dismiss non-critical errors after resolving

---

### Quick Diagnostic Commands

```bash
# View all container status
docker ps -a

# Check container logs
docker logs nidata-streamlit --tail 50
docker logs nidata-postgres --tail 30

# Verify deployment mode
docker exec nidata-streamlit env | grep -E "DEPLOYMENT|PLATFORM"

# Test database connection
docker exec nidata-postgres psql -U nidata -c "SELECT 1;"

# Test Streamlit health
curl http://localhost:8501/_stcore/health

# View resource usage
docker stats
```

---

### Complete Troubleshooting Resources

For detailed troubleshooting including:
- Missing dependencies
- Configuration file issues
- Deployment mode problems
- Network and port conflicts
- Data persistence issues
- Performance optimization

**See:** [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)

## 📚 Additional Resources

### Documentation

- **[Multi-Agent Delivery Guide](../MULTI_AGENT_DELIVERY_GUIDE.md)** - 7-agent delivery pipeline documentation
- **[Running the Agentic Solution](../RUNNING_THE_AGENTIC_SOLUTION.md)** - All execution options
- **[Troubleshooting Guide](docs/TROUBLESHOOTING.md)** - Comprehensive error resolution guide
- **[Container Rebuild Guide](docs/CONTAINER_REBUILD.md)** - When and how to rebuild containers
- **[Logo Integration Guide](app/assets/README.md)** - Adding NiData logo and assets
- [NiData Main Documentation](../README.md) - Overall project documentation
- [Testing Guide](../shared/docs/TESTING_QUICK_START.md) - Testing procedures
- [Databricks Solution](../databricks/README.md) - Databricks-specific deployment

### Key Configuration Files

- `config/config.yaml` - Base configuration (includes `delivery_agents` for the 7-agent pipeline)
- `config/config.standalone.yaml` - Standalone mode overrides (Docker)
- `config/config.dev.yaml` - Development overrides (Databricks)
- `config/config.prod.yaml` - Production overrides (Databricks)
- `requirements.txt` - Python dependencies (rebuild required if changed)
- `docker/docker-compose.yml` - Service orchestration

### Important Files to Know

- `app/streamlit_app.py` - Main application entry point (lines 34-35: deployment mode detection)
- `app/multi_agent_delivery.py` - 7-agent delivery pipeline orchestrator
- `app/artifact_formatter.py` - SQL/Markdown/Python output formatter
- `app/feedback_loop.py` - Miss Analysis and continuous improvement
- `app/streamlit_artifact_viewer.py` - Delivery artifact viewer UI
- `app/utils/error_manager.py` - Error notification system
- `docker/Dockerfile.streamlit` - Streamlit container build (line 29: copies assets)
- `app/schema_setup.py` - Database initialization (lines 39-42: platform detection)

## 🤝 Support

For issues or questions:
1. Check the troubleshooting section
2. Review logs: `docker-compose logs`
3. Submit an issue on GitHub
