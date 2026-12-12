# NiData Platform - Troubleshooting Guide

This guide helps you resolve common issues encountered when deploying and running the NiData platform.

---

## Table of Contents

1. [Critical Issues](#critical-issues)
2. [Database Connection Issues](#database-connection-issues)
3. [Configuration Issues](#configuration-issues)
4. [Deployment Mode Issues](#deployment-mode-issues)
5. [Container Rebuild Process](#container-rebuild-process)
6. [Logo Integration](#logo-integration)
7. [Error Notification System](#error-notification-system)

---

## Critical Issues

### Issue: "No module named 'psycopg2'"

**Symptom:**
- Error message: `Could not fetch from database: No module named 'psycopg2'. Using config fallback.`
- Dropdowns are empty
- Database queries fail

**Root Cause:**
PostgreSQL Python driver is missing from the environment.

**Solution:**

1. **Verify** `psycopg2-binary` is in requirements.txt:
   ```bash
   cat docker/requirements.txt | grep psycopg2
   ```

   Should show:
   ```
   psycopg2-binary==2.9.9
   ```

2. **If missing**, add it to `docker/requirements.txt`:
   ```text
   psycopg2-binary==2.9.9
   ```

3. **Rebuild containers** (REQUIRED after requirements.txt changes):
   ```bash
   cd docker/docker
   docker-compose down
   docker-compose build streamlit-app
   docker-compose --profile development up -d
   ```

4. **Verify** the fix:
   ```bash
   docker logs nidata-streamlit
   ```

   Should NOT see psycopg2 errors.

---

## Database Connection Issues

### Issue: Database connection failed

**Symptoms:**
- Error: `Database connection failed`
- Reference data not loading
- Empty dropdowns

**Diagnostic Steps:**

1. **Check if PostgreSQL container is running:**
   ```bash
   docker ps | grep postgres
   ```

   Should show `nidata-postgres` with status "Up"

2. **Check PostgreSQL logs:**
   ```bash
   docker logs nidata-postgres
   ```

3. **Test database connectivity:**
   ```bash
   docker exec -it nidata-postgres psql -U nidata -d nidata -c "\dt"
   ```

**Solutions:**

**If PostgreSQL is not running:**
```bash
cd docker/docker
docker-compose up -d postgres
```

**If password is incorrect:**
1. Check `.env` file or `docker-compose.yml` for `POSTGRES_PASSWORD`
2. Ensure `DATABASE_URL` matches:
   ```
   postgresql://nidata:YOUR_PASSWORD@postgres:5432/nidata
   ```

**If network issues:**
```bash
# Recreate network
docker-compose down
docker-compose up -d
```

---

## Configuration Issues

### Issue: "Configuration file not found"

**Symptom:**
- Warning: `⚠️ Configuration file not found. Using default settings.`

**Root Cause:**
Configuration file is not in expected location within container.

**Solution:**

1. **Verify config file exists:**
   ```bash
   ls -la docker/config/config.yaml
   ```

2. **Check Dockerfile copies config:**
   ```dockerfile
   # Should be in Dockerfile.streamlit
   COPY ../config/ /app/config/
   ```

3. **Rebuild if needed:**
   ```bash
   cd docker/docker
   docker-compose build streamlit-app
   docker-compose up -d streamlit-app
   ```

4. **Verify inside container:**
   ```bash
   docker exec -it nidata-streamlit ls -la /app/config/
   ```

**Note:** If running in standalone mode, default settings will work. This warning can be dismissed.

---

## Deployment Mode Issues

### Understanding Deployment Modes

NiData supports two deployment modes:

| Mode | Description | Database | Databricks |
|------|-------------|----------|------------|
| **standalone** | Platform-agnostic Docker deployment | PostgreSQL | Disabled |
| **databricks** | Databricks workspace integration | Unity Catalog | Enabled |

### Issue: Databricks warnings in standalone mode

**Symptom:**
- Warning: `⚠️ Databricks connection issue: [JAVA_GATEWAY_EXITED]`
- This appears even though you're using Docker deployment

**Solution:**

This is **EXPECTED** in standalone mode. The warning has been updated to be informational.

**Verify deployment mode:**
```bash
docker exec -it nidata-streamlit env | grep DEPLOYMENT_MODE
```

Should show:
```
DEPLOYMENT_MODE=standalone
```

**If not set:**

1. Edit `docker-compose.yml`:
   ```yaml
   streamlit-app:
     environment:
       - DEPLOYMENT_MODE=standalone
   ```

2. Restart container:
   ```bash
   docker-compose up -d streamlit-app
   ```

### Issue: Need to switch from standalone to Databricks mode

**Steps:**

1. Edit `docker-compose.yml`:
   ```yaml
   streamlit-app:
     environment:
       - DEPLOYMENT_MODE=databricks
       - DATABRICKS_WORKSPACE_URL=<your-workspace>
       - DATABRICKS_TOKEN=<your-token>
   ```

2. Rebuild and restart:
   ```bash
   docker-compose down
   docker-compose build
   docker-compose up -d
   ```

---

## Container Rebuild Process

### When to Rebuild

You **MUST** rebuild containers when:
- ✅ Adding/removing dependencies in `requirements.txt`
- ✅ Modifying `Dockerfile` or `Dockerfile.streamlit`
- ✅ Adding new utility modules or assets
- ✅ Changing Python code that's copied into the container

You **DO NOT** need to rebuild when:
- ❌ Changing environment variables in `docker-compose.yml`
- ❌ Modifying config files (if mounted as volumes)
- ❌ Changing database data

### Full Rebuild Process

```bash
# Navigate to docker directory
cd docker/docker

# Stop all containers
docker-compose down

# Optional: Remove old images to force clean rebuild
docker-compose build --no-cache streamlit-app

# Or standard rebuild
docker-compose build streamlit-app

# Start containers
docker-compose --profile development up -d

# Verify logs
docker logs -f nidata-streamlit
```

### Rebuild Specific Service

```bash
# For Streamlit app only
docker-compose build streamlit-app
docker-compose up -d streamlit-app

# For schema setup
docker-compose build schema-setup
docker-compose up schema-setup

# For all services
docker-compose build
docker-compose up -d
```

### Troubleshooting Rebuild Issues

**Issue: Build fails with "COPY failed"**

**Solution:**
Check that paths in Dockerfile are correct relative to build context:
```dockerfile
# Context is ../ (parent of docker/)
COPY ../app/streamlit_app.py /app/
COPY ../config/ /app/config/
```

**Issue: Changes not reflected after rebuild**

**Solution:**
```bash
# Force recreation of containers
docker-compose up -d --force-recreate streamlit-app

# Or remove and recreate
docker-compose rm -f streamlit-app
docker-compose up -d streamlit-app
```

---

## Logo Integration

### Adding the NiData Logo

**Requirements:**
- Filename: `NiData_Logo.png`
- Location: `docker/app/assets/NiData_Logo.png`
- Format: PNG with transparency
- Recommended size: 512x512px or higher

**Steps:**

1. **Place logo file:**
   ```bash
   cp /path/to/NiData_Logo.png docker/app/assets/
   ```

2. **Verify file exists:**
   ```bash
   ls -la docker/app/assets/NiData_Logo.png
   ```

3. **Rebuild container:**
   ```bash
   cd docker/docker
   docker-compose build streamlit-app
   docker-compose up -d streamlit-app
   ```

4. **Verify inside container:**
   ```bash
   docker exec -it nidata-streamlit ls -la /app/assets/
   ```

**Result:**
- Logo appears in browser tab (favicon)
- Logo displays in application header
- Emoji fallback (🎯) used if logo not found

---

## Error Notification System

### Understanding Error Notifications

The NiData platform includes a built-in error notification system that displays in the upper-right corner.

**Error Severity Levels:**

| Level | Icon | Color | Description |
|-------|------|-------|-------------|
| CRITICAL | 🚨 | Red | Blocking issues preventing core functionality |
| WARNING | ⚠️ | Yellow | Non-blocking issues that may affect features |
| INFO | ℹ️ | Blue | Informational messages about deployment |

### Common Error Codes

#### DB_DRIVER_MISSING (CRITICAL)
**Message:** "Database driver not installed"

**Resolution:**
1. Add `psycopg2-binary==2.9.9` to `requirements.txt`
2. Rebuild containers
3. Restart application

#### DB_CONNECTION_FAILED (CRITICAL)
**Message:** "Database connection failed"

**Resolution:**
1. Check PostgreSQL container: `docker ps`
2. Verify `DATABASE_URL` environment variable
3. Check network connectivity
4. Verify database credentials

#### CONFIG_FILE_MISSING (WARNING)
**Message:** "Configuration file not found"

**Resolution:**
1. Verify `config.yaml` exists in `docker/config/`
2. Ensure Dockerfile copies config directory
3. Rebuild container if needed
4. **Or** dismiss warning if using defaults

#### DATABRICKS_STANDALONE (INFO)
**Message:** "Running in standalone mode"

**Resolution:**
This is normal for Docker deployments. Dismiss this notification.

#### DATABRICKS_CONNECTION_ERROR (WARNING)
**Message:** "Databricks connection unavailable"

**Resolution:**
- **If standalone mode:** Dismiss this warning (expected behavior)
- **If databricks mode:** Check credentials and network connectivity

### Dismissing Notifications

1. Click on the error notification badge in upper-right corner
2. Expand the notification details
3. Click "✓ Dismiss" button for dismissible notifications

**Note:** Critical errors cannot be dismissed until resolved.

---

## Advanced Troubleshooting

### Viewing Container Logs

```bash
# Streamlit app logs
docker logs -f nidata-streamlit

# PostgreSQL logs
docker logs -f nidata-postgres

# All services
docker-compose logs -f
```

### Accessing Container Shell

```bash
# Streamlit container
docker exec -it nidata-streamlit bash

# PostgreSQL container
docker exec -it nidata-postgres bash
```

### Checking Environment Variables

```bash
# Inside container
docker exec -it nidata-streamlit env

# Specific variable
docker exec -it nidata-streamlit env | grep DEPLOYMENT_MODE
```

### Resetting Everything

```bash
# WARNING: This deletes all data
cd docker/docker
docker-compose down -v
docker-compose up -d

# Or keep data but recreate containers
docker-compose down
docker-compose up -d
```

---

## Getting Help

If you encounter issues not covered in this guide:

1. **Check application logs:**
   ```bash
   docker logs nidata-streamlit
   ```

2. **Check error notifications** in the UI (upper-right corner)

3. **Verify deployment checklist:**
   - [ ] All required containers running
   - [ ] `DEPLOYMENT_MODE` environment variable set
   - [ ] Database accessible
   - [ ] Config files present
   - [ ] Required dependencies installed

4. **Review recent changes:**
   - Did you modify `requirements.txt`? → Rebuild required
   - Did you change environment variables? → Restart required
   - Did you update code files? → Rebuild required

---

## Quick Reference

### Common Commands

```bash
# Start services
docker-compose up -d

# Stop services
docker-compose down

# Rebuild and restart
docker-compose build && docker-compose up -d

# View logs
docker logs -f nidata-streamlit

# Check running containers
docker ps

# Access database
docker exec -it nidata-postgres psql -U nidata -d nidata
```

### Important Files

```
docker/
├── requirements.txt          # Python dependencies
├── docker/
│   ├── Dockerfile.streamlit  # Streamlit container definition
│   └── docker-compose.yml    # Service orchestration
├── config/
│   └── config.yaml          # Application configuration
└── app/
    ├── streamlit_app.py     # Main application
    ├── utils/
    │   └── error_manager.py # Error notification system
    └── assets/
        └── NiData_Logo.png  # Logo file (add this)
```

---

**Last Updated:** 2026-01-07
**Version:** 2.1
