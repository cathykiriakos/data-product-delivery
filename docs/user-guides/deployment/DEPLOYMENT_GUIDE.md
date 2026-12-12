# NiData Deployment Guide
Complete step-by-step deployment instructions

## 🎯 Choose Your Path

### Path A: Docker Deployment (Recommended for Testing)
**Best for:** Quick testing, complete stack deployment, local development

### Path B: Local Python Development (No Docker)
**Best for:** Active development, code testing, debugging

### Path C: Databricks Deployment (Production)
**Best for:** Production workloads, enterprise scale, cloud deployment

---

## Path A: Docker Deployment

### Prerequisites
- Docker 20.10+ installed
- Docker Compose 2.0+ installed
- 4GB RAM available
- 10GB disk space

### Step 1: Environment Setup

```bash
# Navigate to docker directory
cd docker

# Copy environment template
cp config/.env.example config/.env

# Edit the .env file (already done for you!)
# File location: docker/config/.env
```

**Key environment variables:**
- `POSTGRES_PASSWORD` - Already set to: `nidata_dev_password_2024`
- `ENVIRONMENT` - Set to: `dev`
- `PLATFORM_TYPE` - Set to: `standalone`

### Step 2: Deploy the Stack

**Option 1: Development Mode (with database UI)**
```bash
cd docker/docker
docker-compose --profile development up -d
```

**Option 2: Production Mode**
```bash
cd docker/docker
docker-compose up -d
```

**Services that will start:**
- ✅ PostgreSQL database (port 5432)
- ✅ Streamlit web app (port 8501)
- ✅ Schema setup (runs once, then exits)
- ✅ CSV loader (continuous)
- ✅ Agent orchestrator (background)
- ✅ Adminer DB UI (port 8080) - development mode only

### Step 3: Verify Deployment

```bash
# Check all services are running
docker-compose ps

# Expected output:
# NAME                    STATUS
# nidata-postgres         Up (healthy)
# nidata-streamlit        Up (healthy)
# nidata-agent-orchestrator  Up
# nidata-csv-loader       Up
# nidata-adminer          Up (dev mode)
# nidata-schema-setup     Exited (0)  <- This is normal!
```

### Step 4: View Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f streamlit-app

# Last 50 lines
docker-compose logs --tail=50
```

### Step 5: Access Applications

1. **Streamlit Web UI**
   - URL: http://localhost:8501
   - Use this for use case capture and management

2. **Adminer Database UI** (development mode only)
   - URL: http://localhost:8080
   - Server: `postgres`
   - Username: `nidata`
   - Password: `nidata_dev_password_2024`
   - Database: `nidata`

### Step 6: Test the Database

```bash
# Connect to PostgreSQL
docker exec -it nidata-postgres psql -U nidata -d nidata

# Run test queries
\dt  -- List all tables
SELECT * FROM ref_priority_levels;
SELECT * FROM ref_status_types;
\q   -- Exit
```

### Troubleshooting

**Issue: Port already in use**
```bash
# Check what's using port 8501
lsof -i :8501
# Or on Windows
netstat -ano | findstr :8501

# Stop the conflicting service or change port in docker-compose.yml
```

**Issue: Container won't start**
```bash
# View detailed logs
docker-compose logs streamlit-app

# Rebuild containers
docker-compose down
docker-compose build --no-cache
docker-compose up -d
```

**Issue: Database connection error**
```bash
# Check if postgres is healthy
docker-compose ps postgres

# Wait for postgres to be healthy
docker-compose logs postgres

# Restart dependent services
docker-compose restart streamlit-app
```

### Stopping the Stack

```bash
# Stop all services
docker-compose down

# Stop and remove volumes (⚠️ DELETES ALL DATA)
docker-compose down -v

# Stop specific service
docker-compose stop streamlit-app
```

---

## Path B: Local Python Development

### Prerequisites
- Python 3.8 or higher
- PostgreSQL 15+ (or use Docker just for PostgreSQL)

### Step 1: Python Environment Setup

```bash
# Create virtual environment
cd docker
python3 -m venv venv

# Activate virtual environment
# On macOS/Linux:
source venv/bin/activate
# On Windows:
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Database Setup

**Option 1: Use Docker for PostgreSQL only**
```bash
cd docker/docker
docker-compose up -d postgres adminer

# Access Adminer at http://localhost:8080
```

**Option 2: Use local PostgreSQL**
```bash
# Install PostgreSQL 15
# macOS: brew install postgresql@15
# Ubuntu: sudo apt install postgresql-15
# Windows: Download from postgresql.org

# Create database
createdb nidata

# Run schema setup
psql -U postgres -d nidata -f docker/docker/schema.sql
```

### Step 3: Configure Environment

```bash
# Set environment variables
export PLATFORM_TYPE=standalone
export DATABASE_URL=postgresql://nidata:nidata_dev_password_2024@localhost:5432/nidata
export PYTHONPATH=/home/user/NiData/docker/app
```

Or create a `.env` file in the docker directory and use python-dotenv.

### Step 4: Run Applications Locally

**Run Streamlit:**
```bash
cd docker
streamlit run app/streamlit_app.py
```

**Run Schema Setup:**
```bash
cd docker
python app/schema_setup.py --environment dev
```

**Run CSV Loader:**
```bash
cd docker
python app/csv_bulk_loader.py --environment dev
```

**Run AI Agents:**
```bash
cd docker
python app/agent_orchestration.py --agent requirements_analyzer --use-case UC_001
```

### Step 5: Development Workflow

```bash
# Run tests
cd docker/tests
./run_all_tests.sh

# Or run specific tests
python test_docker_setup.py
python test_streamlit_app.py
```

---

## Path C: Databricks Deployment

See [databricks/README.md](databricks/README.md) for complete Databricks deployment guide.

### Quick Start (Zero Cost)

1. **Sign up for Databricks Community Edition** (FREE)
   - Go to: https://community.cloud.databricks.com
   - Create account
   - Limited to single-node clusters but perfect for testing!

2. **Upload Code**
   ```bash
   # Clone repo to Databricks Repos
   Workspace → Repos → Add Repo
   Git URL: <your-repo-url>
   Branch: claude/organize-repo-structure-EF3L5
   ```

3. **Create Notebook and Run**
   ```python
   # In Databricks notebook
   %run /Repos/nidata/docker/app/schema_setup

   # Initialize and deploy
   setup = SchemaSetup(
       config_path="/Repos/nidata/docker/config/config.yaml",
       environment="dev"
   )
   setup.full_deployment(drop_existing=False)
   ```

4. **Deploy Streamlit App**
   ```
   App Editor → Create App → Select streamlit_app.py
   ```

### Cost Optimization

**FREE Options:**
- ✅ Community Edition (single-node, perfect for dev)
- ✅ Serverless SQL (10 DBUs free per month)
- ✅ Develop locally first, deploy only for testing

**Low-Cost Options:**
- Use job clusters instead of all-purpose ($0.10-0.20/DBU vs $0.40-0.80/DBU)
- Enable auto-termination (10 minutes idle)
- Use spot instances (50-70% cheaper)
- Single-node mode for development

---

## Comparison: Which Path?

| Factor | Docker | Local Python | Databricks |
|--------|--------|--------------|------------|
| **Setup Time** | 5 minutes | 10 minutes | 30 minutes |
| **Cost** | Free (local) | Free | Free (Community) |
| **Best For** | Full stack testing | Active development | Production |
| **Database** | PostgreSQL | PostgreSQL | Unity Catalog |
| **Scalability** | Limited | Limited | Unlimited |
| **Learning Curve** | Easy | Easy | Moderate |

---

## Next Steps After Deployment

### 1. Verify Database Schema
```sql
-- Check tables are created
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;

-- Check reference data
SELECT * FROM ref_priority_levels;
SELECT * FROM ref_status_types;
SELECT * FROM ref_use_case_types;
```

### 2. Test Streamlit Application
1. Open http://localhost:8501
2. Navigate through the 9-step wizard
3. Create a test use case
4. Upload sample CSV data

### 3. Test CSV Bulk Loader
```bash
# Create sample CSV
cat > docker/uploads/use_case_master.csv << 'EOF'
use_case_id,use_case_name,use_case_type_code,priority_code,status_code,business_domain
UC_TEST_001,Test Use Case 1,DATA_ING,HIGH,DRAFT,Analytics
UC_TEST_002,Test Use Case 2,DATA_TRANS,MEDIUM,DRAFT,Finance
EOF

# Watch loader process it
docker-compose logs -f csv-loader
```

### 4. Run the Multi-Agent Delivery Pipeline
```bash
cd docker/app

# Run the 7-agent delivery pipeline
python multi_agent_delivery.py \
  --use-case-id UC_TEST_001 \
  --use-case-file ../uploads/use_case_data.json \
  --platform postgresql \
  --output-dir ../output

# View generated artifacts
ls -la ../output/UC_TEST_001/
# sql/ddl_complete.sql     - Executable DDL
# tests/test_suite.py      - Pytest test suite
# delivery_summary.md      - Executive summary
# sdlc_artifacts.md        - User stories
```

Or use the Streamlit artifact viewer: click **"Delivery Artifacts"** in the sidebar.

See the **[Multi-Agent Delivery Guide](../MULTI_AGENT_DELIVERY_GUIDE.md)** for full details.

### 5. Test AI Agents (Requires API Keys)
```bash
# Set API key in .env file
echo "OPENAI_API_KEY=sk-your-key" >> docker/config/.env

# Restart services
docker-compose restart agent-orchestrator

# Execute agent
docker exec -it nidata-agent-orchestrator bash
python agent_orchestration.py --agent requirements_analyzer --use-case UC_TEST_001
```

---

## Health Checks

### Quick Health Check Script

```bash
#!/bin/bash
echo "=== NiData Health Check ==="
echo ""

# Check Docker services
echo "Docker Services:"
docker-compose ps

echo ""
echo "Database Health:"
docker exec nidata-postgres pg_isready -U nidata

echo ""
echo "Streamlit Health:"
curl -f http://localhost:8501/_stcore/health || echo "Streamlit not ready"

echo ""
echo "Database Tables:"
docker exec nidata-postgres psql -U nidata -d nidata -c "\dt" | wc -l
echo " tables found"
```

---

## Support

Having issues? Check:
1. [Docker README](docker/README.md)
2. [Databricks README](databricks/README.md)
3. [Testing Guides](shared/docs/TESTING_QUICK_START.md)
4. Logs: `docker-compose logs -f`

---

## Security Checklist

Before deploying to production:

- [ ] Change `POSTGRES_PASSWORD` to strong password
- [ ] Change `SECRET_KEY` to random secure key
- [ ] Enable SSL/TLS (nginx configuration)
- [ ] Set up firewall rules
- [ ] Use Docker secrets for sensitive data
- [ ] Enable audit logging
- [ ] Configure backup strategy
- [ ] Set up monitoring and alerts
- [ ] Review and restrict user permissions
- [ ] Enable encryption at rest

---

**Ready to deploy? Choose your path and get started!** 🚀
