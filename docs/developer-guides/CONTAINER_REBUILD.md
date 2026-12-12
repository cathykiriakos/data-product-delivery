# NiData Container Rebuild Guide

**Last Updated:** 2026-01-07
**Version:** 2.0
**Maintainer:** NiData Platform Team

---

## Table of Contents

1. [When to Rebuild Containers](#when-to-rebuild-containers)
2. [Quick Rebuild Guide](#quick-rebuild-guide)
3. [Detailed Rebuild Process](#detailed-rebuild-process)
4. [Selective Service Rebuild](#selective-service-rebuild)
5. [Rebuild After Dependency Changes](#rebuild-after-dependency-changes)
6. [Rebuild After Configuration Changes](#rebuild-after-configuration-changes)
7. [Rebuild After Code Changes](#rebuild-after-code-changes)
8. [Rebuild After Asset Updates](#rebuild-after-asset-updates)
9. [Troubleshooting Rebuild Issues](#troubleshooting-rebuild-issues)
10. [Best Practices](#best-practices)

---

## When to Rebuild Containers

You **MUST** rebuild Docker containers in these scenarios:

### ✅ Dependency Changes

- **Added new Python package** to `requirements.txt`
- **Updated package version** in `requirements.txt`
- **Removed package** from `requirements.txt`
- **Changed system dependencies** (e.g., added PostgreSQL driver)

**Example:**
```diff
# requirements.txt
streamlit==1.30.0
pandas==2.1.4
+ psycopg2-binary==2.9.9  # NEW: PostgreSQL driver added
```

⚠️ **If you don't rebuild:** Application will fail with `ModuleNotFoundError`

---

### ✅ Configuration File Changes

- **Modified** `config.yaml`, `config.dev.yaml`, `config.prod.yaml`, or `config.standalone.yaml`
- **Changed deployment mode** (databricks → standalone or vice versa)
- **Updated database connection settings**
- **Changed application settings**

**Note:** Configuration files are typically **mounted as volumes**, so rebuilds may not be required. However, rebuilding ensures consistency.

---

### ✅ Dockerfile Changes

- **Modified** `Dockerfile` or `Dockerfile.streamlit`
- **Changed base image** (e.g., `python:3.11-slim`)
- **Added system packages** (e.g., `apt-get install`)
- **Changed COPY or RUN instructions**
- **Updated environment variables**

⚠️ **If you don't rebuild:** Changes to Dockerfile will not take effect

---

### ✅ Application Code Changes

- **Modified** Python application files (`streamlit_app.py`, `schema_setup.py`, etc.)
- **Added new utility modules**
- **Changed import statements**
- **Refactored code structure**

**Note:** Code is typically **mounted as volumes** during development, so rebuilds are optional for quick testing. However, production deployments should always rebuild.

---

### ✅ Asset Changes

- **Added logo file** (`NiData_Logo.png`)
- **Updated images or icons**
- **Added new static assets**
- **Changed asset directory structure**

⚠️ **If you don't rebuild:** New assets will not be available in container

---

### ✅ Docker Compose Changes

- **Modified** `docker-compose.yml`
- **Changed service configuration**
- **Updated environment variables**
- **Added or removed services**
- **Changed volume mounts**
- **Modified network settings**

**Note:** Some changes (like environment variables) only require `docker-compose up -d`. Others (like new services) require rebuild.

---

## Quick Rebuild Guide

### Full Rebuild (All Services)

**Use when:** Major changes affecting multiple services or first-time setup issues

```bash
# Navigate to Docker directory
cd ~/NiData/docker/docker

# Stop all containers
docker-compose down

# Rebuild all services (no cache for clean build)
docker-compose build --no-cache

# Start all services (development profile includes Adminer)
docker-compose --profile development up -d

# Verify containers are running
docker ps

# Check logs for errors
docker logs nidata-streamlit
docker logs nidata-postgres
```

**Expected Output:**
```
Creating nidata-postgres ... done
Creating nidata-schema-setup ... done
Creating nidata-csv-loader ... done
Creating nidata-agent-orchestrator ... done
Creating nidata-streamlit ... done
Creating nidata-adminer ... done
```

---

### Quick Rebuild (Streamlit Only)

**Use when:** Changed only Streamlit app code or dependencies

```bash
cd ~/NiData/docker/docker

# Rebuild only Streamlit service
docker-compose build streamlit-app

# Restart Streamlit service
docker-compose up -d streamlit-app

# Verify it's running
docker logs nidata-streamlit --tail 50
```

---

### Minimal Restart (No Rebuild)

**Use when:** Changed **only** configuration files or code mounted as volumes

```bash
cd ~/NiData/docker/docker

# Restart specific service
docker-compose restart streamlit-app

# Or restart all services without rebuild
docker-compose restart
```

---

## Detailed Rebuild Process

### Step-by-Step Full Rebuild

#### Step 1: Navigate to Docker Directory

```bash
cd ~/NiData/docker/docker
```

**Verify you're in the correct directory:**
```bash
pwd
# Should output: /home/user/NiData/docker/docker (or similar)

ls
# Should show: docker-compose.yml, Dockerfile, Dockerfile.streamlit, etc.
```

---

#### Step 2: Stop All Running Containers

```bash
docker-compose down
```

**What this does:**
- Stops all running containers
- Removes stopped containers
- Removes networks created by docker-compose
- **DOES NOT** remove volumes (data is preserved)

**Expected Output:**
```
Stopping nidata-streamlit ... done
Stopping nidata-csv-loader ... done
Stopping nidata-postgres ... done
Removing nidata-streamlit ... done
Removing nidata-csv-loader ... done
Removing nidata-postgres ... done
Removing network nidata-network
```

**⚠️ Warning:** Use `docker-compose down -v` to **also remove volumes** (deletes all data!)

---

#### Step 3: Rebuild Container Images

```bash
docker-compose build --no-cache
```

**What this does:**
- Rebuilds all services defined in `docker-compose.yml`
- `--no-cache` flag forces Docker to ignore cached layers
- Reinstalls all dependencies from scratch
- Ensures clean, reproducible build

**Expected Output:**
```
Building schema-setup
[+] Building 45.2s (12/12) FINISHED
 => [internal] load build definition from Dockerfile
 => [internal] load .dockerignore
 => [internal] load metadata for docker.io/library/python:3.11-slim
 => [1/7] FROM docker.io/library/python:3.11-slim
 => [2/7] WORKDIR /app
 => [3/7] RUN apt-get update && apt-get install -y gcc g++ libpq-dev curl
 => [4/7] COPY requirements.txt .
 => [5/7] RUN pip install --no-cache-dir -r requirements.txt
 => [6/7] COPY app/ /app/
 => [7/7] COPY config/ /app/config/
 => exporting to image
 => => exporting layers
 => => writing image sha256:abc123...
 => => naming to docker.io/library/docker_streamlit-app
```

**Build Time Estimates:**
- **First build:** 3-5 minutes (downloads base images, installs dependencies)
- **Subsequent builds (with cache):** 30-60 seconds
- **Rebuild with --no-cache:** 2-4 minutes

---

#### Step 4: Start Services

```bash
# Start with development profile (includes Adminer for database management)
docker-compose --profile development up -d

# Or start without Adminer
docker-compose up -d
```

**What this does:**
- Creates and starts containers from rebuilt images
- Creates network `nidata-network`
- Mounts volumes
- Sets environment variables
- Runs health checks

**Expected Output:**
```
Creating network "nidata-network" with driver "bridge"
Creating volume "nidata_postgres_data" with local driver
Creating nidata-postgres ... done
Creating nidata-schema-setup ... done
Creating nidata-csv-loader ... done
Creating nidata-agent-orchestrator ... done
Creating nidata-streamlit ... done
Creating nidata-adminer ... done
```

**`-d` flag:** Runs containers in detached mode (background)

---

#### Step 5: Verify Containers are Running

```bash
docker ps
```

**Expected Output:**
```
CONTAINER ID   IMAGE                      STATUS                   PORTS
abc123         docker_streamlit-app       Up 10 seconds (healthy)  0.0.0.0:8501->8501/tcp
def456         postgres:15-alpine         Up 15 seconds (healthy)  0.0.0.0:5432->5432/tcp
ghi789         docker_csv-loader          Up 10 seconds
jkl012         docker_agent-orchestrator  Up 10 seconds
mno345         adminer:latest             Up 8 seconds             0.0.0.0:8080->8080/tcp
```

**Check for:**
- ✅ **STATUS:** Should show "Up X seconds" or "Up X minutes"
- ✅ **HEALTH:** Should show "(healthy)" for streamlit and postgres
- ❌ **Exited or Restarting:** Indicates a problem - check logs

---

#### Step 6: Check Container Logs

```bash
# Streamlit application logs
docker logs nidata-streamlit --tail 50

# PostgreSQL database logs
docker logs nidata-postgres --tail 30

# Schema setup logs (should exit successfully after running once)
docker logs nidata-schema-setup
```

**Look for:**
- ✅ **Success indicators:** "Streamlit running on port 8501", "database system is ready"
- ❌ **Errors:** `ModuleNotFoundError`, `Connection refused`, `Permission denied`

---

#### Step 7: Test Application Access

```bash
# Test Streamlit health endpoint
curl http://localhost:8501/_stcore/health

# Should return: ok

# Or open in browser
# http://localhost:8501
```

**Expected Result:**
- ✅ Application loads successfully
- ✅ No "psycopg2" or database errors
- ✅ Reference data dropdowns are populated
- ✅ Logo displays (if NiData_Logo.png was added)

---

## Selective Service Rebuild

### Rebuild Only Streamlit App

**When to use:**
- Changed Streamlit app code
- Updated Streamlit-specific dependencies
- Modified UI or templates

```bash
cd ~/NiData/docker/docker

# Stop Streamlit container
docker-compose stop streamlit-app

# Rebuild Streamlit service
docker-compose build --no-cache streamlit-app

# Start Streamlit container
docker-compose up -d streamlit-app

# Verify logs
docker logs nidata-streamlit --tail 50 --follow
```

---

### Rebuild Only Schema Setup

**When to use:**
- Changed database schema
- Updated schema setup logic
- Modified initial data seeding

```bash
cd ~/NiData/docker/docker

# Remove existing schema-setup container
docker-compose rm -f schema-setup

# Rebuild schema-setup service
docker-compose build --no-cache schema-setup

# Run schema setup (one-time execution)
docker-compose up schema-setup

# Check logs
docker logs nidata-schema-setup
```

---

### Rebuild Multiple Specific Services

**When to use:**
- Changed shared dependencies
- Updated multiple related services

```bash
cd ~/NiData/docker/docker

# Rebuild multiple services
docker-compose build --no-cache streamlit-app csv-loader agent-orchestrator

# Restart those services
docker-compose up -d streamlit-app csv-loader agent-orchestrator
```

---

## Rebuild After Dependency Changes

### Scenario: Added psycopg2-binary to requirements.txt

**Problem:**
```
Could not fetch from database: No module named 'psycopg2'
```

**Solution:**

```bash
cd ~/NiData/docker/docker

# 1. Verify dependency is in requirements.txt
grep psycopg2 ../requirements.txt
# Should output: psycopg2-binary==2.9.9

# 2. Stop containers
docker-compose down

# 3. Rebuild (no cache to force fresh pip install)
docker-compose build --no-cache

# 4. Start services
docker-compose --profile development up -d

# 5. Verify psycopg2 is installed
docker exec nidata-streamlit pip list | grep psycopg2
# Should output: psycopg2-binary  2.9.9

# 6. Test database connection
docker exec nidata-streamlit python -c "import psycopg2; print('✅ psycopg2 installed')"
```

---

### Scenario: Updated Python package version

**Example:** Upgrading Streamlit from 1.30.0 to 1.31.0

```bash
# Edit requirements.txt
# Change: streamlit==1.30.0
# To:     streamlit==1.31.0

cd ~/NiData/docker/docker

# Rebuild with no cache
docker-compose down
docker-compose build --no-cache streamlit-app
docker-compose up -d

# Verify new version
docker exec nidata-streamlit pip show streamlit
```

---

## Rebuild After Configuration Changes

### Scenario: Changed platform type from databricks to standalone

**Files Changed:**
- `config/config.standalone.yaml` created or modified
- `docker-compose.yml` changed `--environment prod` to `--environment standalone`

**Rebuild Process:**

```bash
cd ~/NiData/docker/docker

# 1. Verify docker-compose.yml uses correct environment
grep "environment standalone" docker-compose.yml
# Should find: python schema_setup.py --environment standalone

# 2. Verify config file exists
ls -lh ../config/config.standalone.yaml

# 3. Rebuild all services (config changes affect multiple services)
docker-compose down
docker-compose build --no-cache
docker-compose --profile development up -d

# 4. Verify deployment mode
docker exec nidata-streamlit env | grep DEPLOYMENT_MODE
# Should output: DEPLOYMENT_MODE=standalone

# 5. Check that Databricks errors are suppressed
docker logs nidata-streamlit | grep -i databricks
# Should NOT show Java gateway errors
```

---

## Rebuild After Code Changes

### Development Workflow (Code Mounted as Volume)

**When code is mounted as volume:**
- Changes are immediately reflected in container
- No rebuild needed for quick testing
- ⚠️ **BUT:** Still rebuild for production deployment

```bash
# Check if code is mounted as volume
docker inspect nidata-streamlit | grep -A 10 "Mounts"

# If you see:
# "Source": "/home/user/NiData/docker/app"
# "Destination": "/app"
# Then code changes are live without rebuild
```

**Quick restart after code changes:**
```bash
cd ~/NiData/docker/docker
docker-compose restart streamlit-app

# Or for even faster reload (Streamlit auto-detects changes)
# Just refresh browser - Streamlit will auto-reload
```

---

### Production Deployment (Code Baked Into Image)

**For production, always rebuild to bake code into image:**

```bash
cd ~/NiData/docker/docker

# Rebuild with code changes
docker-compose build --no-cache streamlit-app

# Deploy to production
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

---

## Rebuild After Asset Updates

### Scenario: Added NiData_Logo.png

**Steps:**

```bash
# 1. Add logo file to assets directory
cp /path/to/NiData_Logo.png ~/NiData/docker/app/assets/

# 2. Verify file exists
ls -lh ~/NiData/docker/app/assets/NiData_Logo.png

# 3. Rebuild Streamlit (Dockerfile copies assets)
cd ~/NiData/docker/docker
docker-compose build --no-cache streamlit-app

# 4. Restart Streamlit
docker-compose up -d streamlit-app

# 5. Verify logo is in container
docker exec nidata-streamlit ls -lh /app/assets/NiData_Logo.png

# 6. Test logo displays in browser
# Open http://localhost:8501 and check:
# - Browser tab icon (favicon)
# - Application header logo
```

**Quick temporary method (no rebuild):**

```bash
# Copy logo directly into running container
docker cp ~/NiData/docker/app/assets/NiData_Logo.png nidata-streamlit:/app/assets/

# Restart to pick up changes
docker restart nidata-streamlit
```

⚠️ **Note:** Temporary method loses logo when container is recreated

---

## Troubleshooting Rebuild Issues

### Issue 1: Build fails with "no space left on device"

**Error:**
```
ERROR: failed to solve: write /var/lib/docker/tmp/...: no space left on device
```

**Solution:**

```bash
# Check Docker disk usage
docker system df

# Remove unused images, containers, and build cache
docker system prune -a

# Remove specific old images
docker images
docker rmi <image-id>

# Check host system disk space
df -h

# Clean up old Docker volumes (⚠️ WARNING: deletes data)
docker volume prune
```

---

### Issue 2: Build fails with "unauthorized: authentication required"

**Error:**
```
ERROR: failed to solve: failed to fetch an image or build from source: pull access denied
```

**Solution:**

```bash
# Login to Docker Hub (if using private images)
docker login

# Or specify registry credentials
docker login registry.example.com

# Check base image name in Dockerfile
grep "FROM" ../docker/Dockerfile
# Ensure base image exists and is accessible
```

---

### Issue 3: Build succeeds but container won't start

**Symptoms:**
- Container exits immediately
- Shows "Exited (1)" status

**Solution:**

```bash
# Check container logs for startup errors
docker logs nidata-streamlit

# Common issues:
# 1. Syntax error in Python code
# 2. Missing environment variable
# 3. Port already in use
# 4. Permission issues

# Test container manually
docker run -it --rm docker_streamlit-app /bin/bash
# Then run: streamlit run streamlit_app.py
# Check for errors
```

---

### Issue 4: Rebuild uses cached layers despite --no-cache

**Symptoms:**
- Changes not reflected after rebuild
- Old dependencies still present

**Solution:**

```bash
# Nuclear option: Remove all images and rebuild
docker-compose down
docker rmi $(docker images -q 'docker_*')
docker-compose build --no-cache
docker-compose up -d

# Or use --pull to force base image update
docker-compose build --no-cache --pull
```

---

## Best Practices

### ✅ DO:

1. **Always use --no-cache for dependency changes**
   ```bash
   docker-compose build --no-cache
   ```

2. **Check logs after rebuild**
   ```bash
   docker logs nidata-streamlit --tail 50
   ```

3. **Verify dependencies are installed**
   ```bash
   docker exec nidata-streamlit pip list
   ```

4. **Test application after rebuild**
   ```bash
   curl http://localhost:8501/_stcore/health
   ```

5. **Document what changed in commit message**
   ```bash
   git commit -m "Add psycopg2-binary dependency - requires container rebuild"
   ```

6. **Backup data before major rebuilds**
   ```bash
   docker exec nidata-postgres pg_dump -U nidata nidata > backup.sql
   ```

---

### ❌ DON'T:

1. **Don't skip `docker-compose down` before rebuild**
   - Running containers may interfere with rebuild

2. **Don't use `docker-compose down -v` unless you want to delete data**
   - `-v` flag removes volumes (deletes database)

3. **Don't rebuild in production without testing**
   - Test rebuilds in development first

4. **Don't forget to check health status after rebuild**
   - Use `docker ps` to verify containers are healthy

5. **Don't ignore error logs**
   - Always check logs after rebuild for issues

---

## Quick Command Reference

### Complete Rebuild Workflow

```bash
# 1. Navigate to Docker directory
cd ~/NiData/docker/docker

# 2. Stop containers
docker-compose down

# 3. Rebuild all services
docker-compose build --no-cache

# 4. Start services
docker-compose --profile development up -d

# 5. Check status
docker ps

# 6. View logs
docker logs nidata-streamlit --tail 50
docker logs nidata-postgres --tail 30

# 7. Test application
curl http://localhost:8501/_stcore/health
```

---

### Fast Rebuild (Streamlit Only)

```bash
cd ~/NiData/docker/docker
docker-compose build streamlit-app
docker-compose up -d streamlit-app
docker logs nidata-streamlit --tail 50
```

---

### Emergency Reset (Full Clean)

**⚠️ WARNING: Deletes all data including database!**

```bash
cd ~/NiData/docker/docker

# Stop and remove everything
docker-compose down -v

# Remove all NiData images
docker rmi $(docker images -q 'docker_*')

# Clean Docker system
docker system prune -a

# Rebuild from scratch
docker-compose build --no-cache
docker-compose --profile development up -d
```

---

## Related Documentation

- [Troubleshooting Guide](TROUBLESHOOTING.md)
- [Assets and Logo Integration](../app/assets/README.md)
- [Main README](../README.md)

---

**Last Updated:** 2026-01-07
**Document Version:** 2.0
**Maintained By:** NiData Platform Team
