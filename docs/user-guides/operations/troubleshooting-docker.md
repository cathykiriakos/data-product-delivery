# NiData Platform Troubleshooting Guide

**Last Updated:** 2026-01-07
**Version:** 2.0
**Maintainer:** NiData Platform Team

---

## Table of Contents

1. [Database Connection Issues](#database-connection-issues)
2. [Missing Python Dependencies](#missing-python-dependencies)
3. [Configuration File Issues](#configuration-file-issues)
4. [Deployment Mode Issues](#deployment-mode-issues)
5. [Logo and Assets Not Displaying](#logo-and-assets-not-displaying)
6. [Container Health and Startup Issues](#container-health-and-startup-issues)
7. [Network and Port Conflicts](#network-and-port-conflicts)
8. [Data Persistence Issues](#data-persistence-issues)
9. [Performance Issues](#performance-issues)
10. [Error Notification System](#error-notification-system)

---

## Database Connection Issues

### Issue 1: "No module named 'psycopg2'"

**Error Message:**
```
Could not fetch from database: No module named 'psycopg2'. Using config fallback.
```

**Root Cause:**
The PostgreSQL Python driver (`psycopg2-binary`) is missing from the Python environment. This occurs when Docker containers were built before the dependency was added to `requirements.txt`.

**Impact:**
- Application cannot connect to PostgreSQL database
- Reference data (business domains, priority levels, etc.) cannot be loaded
- Dropdowns are empty
- Form submissions may fail
- Application falls back to hardcoded configuration

**Solution:**

✅ **Step 1:** Verify `psycopg2-binary` is in requirements.txt

```bash
grep psycopg2 ~/NiData/docker/requirements.txt
# Should output: psycopg2-binary==2.9.9
```

✅ **Step 2:** Rebuild Docker containers

```bash
cd ~/NiData/docker/docker
docker-compose down
docker-compose build --no-cache streamlit-app
docker-compose build --no-cache schema-setup
docker-compose build --no-cache csv-loader
docker-compose --profile development up -d
```

✅ **Step 3:** Verify database connection

```bash
# Check container logs for successful database connection
docker logs nidata-streamlit | grep -i "database\|postgres\|psycopg2"

# Test database connection inside container
docker exec nidata-streamlit python -c "import psycopg2; print('psycopg2 installed successfully')"
```

✅ **Step 4:** Restart application

```bash
docker restart nidata-streamlit
```

**Prevention:**
- Always rebuild containers after modifying `requirements.txt`
- Use version control to track dependency changes
- Document all dependency updates in commit messages

---

### Issue 2: "Database connection failed"

**Error Message:**
```
❌ Database connection failed: could not connect to server: Connection refused
```

**Root Causes:**
1. PostgreSQL container is not running
2. Network connectivity issues between containers
3. Incorrect database credentials
4. PostgreSQL container not fully initialized

**Solution:**

✅ **Step 1:** Check PostgreSQL container status

```bash
docker ps -a | grep postgres
# Should show "nidata-postgres" as "Up" with healthy status
```

✅ **Step 2:** Check PostgreSQL health

```bash
docker exec nidata-postgres pg_isready -U nidata
# Should output: /var/run/postgresql:5432 - accepting connections
```

✅ **Step 3:** Verify DATABASE_URL environment variable

```bash
docker exec nidata-streamlit env | grep DATABASE_URL
# Should show: DATABASE_URL=postgresql://nidata:password@postgres:5432/nidata
```

✅ **Step 4:** Check PostgreSQL logs

```bash
docker logs nidata-postgres | tail -50
# Look for connection errors, authentication failures, or startup issues
```

✅ **Step 5:** Test database connection manually

```bash
docker exec nidata-postgres psql -U nidata -d nidata -c "SELECT 1;"
# Should output: 1 row returned
```

✅ **Step 6:** Verify network connectivity

```bash
docker network inspect nidata-network
# Verify all containers are connected to the network
```

✅ **Step 7:** Restart PostgreSQL container

```bash
docker restart nidata-postgres
# Wait 10-15 seconds for database to fully start
docker logs nidata-postgres | grep "ready to accept connections"
```

---

## Missing Python Dependencies

### General Dependency Issues

**Symptoms:**
- `ModuleNotFoundError` or `ImportError` messages
- Application crashes on startup
- Missing functionality or features

**Root Cause:**
Dependencies were added to `requirements.txt` but containers were not rebuilt.

**Solution:**

✅ **Complete Rebuild Process:**

```bash
cd ~/NiData/docker/docker

# 1. Stop all containers
docker-compose down

# 2. Rebuild ALL containers (no cache to force fresh install)
docker-compose build --no-cache

# 3. Restart services
docker-compose --profile development up -d

# 4. Verify container health
docker ps
docker logs nidata-streamlit
docker logs nidata-schema-setup
```

✅ **Verify specific dependency:**

```bash
# Check if a specific package is installed
docker exec nidata-streamlit pip list | grep <package-name>

# Example: Check psycopg2
docker exec nidata-streamlit pip list | grep psycopg2
```

---

## Configuration File Issues

### Issue: "Configuration file not found. Using default settings."

**Error Message:**
```
⚠️ Configuration file not found. Using default settings.
```

**Root Causes:**
1. Configuration files not copied during Docker build
2. Incorrect file paths in Dockerfile
3. Configuration files missing from repository
4. Volume mount issues

**Solution:**

✅ **Step 1:** Verify configuration files exist on host

```bash
ls -lh ~/NiData/docker/config/
# Should show:
# - config.yaml
# - config.dev.yaml
# - config.prod.yaml
# - config.standalone.yaml
```

✅ **Step 2:** Check configuration files in container

```bash
docker exec nidata-streamlit ls -lh /app/config/
# Should show same config files as above
```

✅ **Step 3:** Verify Dockerfile copies config files

Check `docker/docker/Dockerfile` or `Dockerfile.streamlit`:

```dockerfile
# Should contain:
COPY ../config/ /app/config/
```

✅ **Step 4:** Verify volume mounts in docker-compose.yml

```yaml
volumes:
  - ../config:/app/config:ro  # Read-only mount
```

✅ **Step 5:** Rebuild container if config files were missing

```bash
cd ~/NiData/docker/docker
docker-compose build streamlit-app
docker-compose up -d
```

**Workaround (Temporary):**

Copy config files into running container:

```bash
docker cp ~/NiData/docker/config/config.yaml nidata-streamlit:/app/config/
docker cp ~/NiData/docker/config/config.standalone.yaml nidata-streamlit:/app/config/
docker restart nidata-streamlit
```

---

## Deployment Mode Issues

### Issue: Databricks Errors in Standalone Mode

**Error Message:**
```
⚠️ Databricks connection issue: [JAVA_GATEWAY_EXITED] Java gateway process exited before sending its port number.
```

**Expected Behavior:**
This is **EXPECTED** in standalone/Docker mode and should be suppressed or shown as an informational message only.

**Root Cause:**
Application attempts to initialize Databricks connection even in standalone deployment mode.

**Solution:**

✅ **Step 1:** Verify DEPLOYMENT_MODE environment variable

```bash
docker exec nidata-streamlit env | grep DEPLOYMENT_MODE
# Should output: DEPLOYMENT_MODE=standalone
```

✅ **Step 2:** Verify configuration file uses standalone platform type

```bash
docker exec nidata-streamlit cat /app/config/config.standalone.yaml | grep "type:"
# Should output: type: "standalone"
```

✅ **Step 3:** Check if schema-setup uses correct environment

```bash
docker inspect nidata-schema-setup | grep -A 5 "Cmd"
# Should show: python schema_setup.py --environment standalone
```

✅ **Step 4:** Update docker-compose.yml if needed

Ensure all services use `--environment standalone`:

```yaml
services:
  schema-setup:
    command: python schema_setup.py --environment standalone
    environment:
      - DEPLOYMENT_MODE=standalone
      - PLATFORM_TYPE=standalone
```

✅ **Step 5:** Rebuild and restart

```bash
cd ~/NiData/docker/docker
docker-compose down
docker-compose build
docker-compose --profile development up -d
```

**Expected UI Behavior in Standalone Mode:**

- ✅ Shows: "ℹ️ Running in Standalone Mode (PostgreSQL)"
- ✅ No Databricks connection errors displayed
- ✅ PostgreSQL connection status shown
- ❌ Should NOT show: Databricks gateway errors

---

### Understanding Deployment Modes

NiData supports two deployment modes:

#### 1. **Databricks Mode**

**Environment Variables:**
```bash
DEPLOYMENT_MODE=databricks
PLATFORM_TYPE=databricks
```

**Configuration:**
```yaml
platform:
  type: "databricks"
```

**Features:**
- Full Databricks workspace integration
- Unity Catalog connectivity
- PySpark and Databricks SDK
- Agent Bricks orchestration
- Databricks SQL execution

**Use When:**
- Deploying inside Databricks workspace
- Using Databricks notebooks
- Accessing Unity Catalog

---

#### 2. **Standalone Mode** (Docker Deployment)

**Environment Variables:**
```bash
DEPLOYMENT_MODE=standalone
PLATFORM_TYPE=standalone
```

**Configuration:**
```yaml
platform:
  type: "standalone"
```

**Features:**
- Platform-agnostic Docker deployment
- PostgreSQL database (instead of Unity Catalog)
- No Databricks dependencies required
- Local or cloud VM deployment
- Portable and repeatable

**Use When:**
- Deploying to any cloud (AWS, Azure, GCP, on-prem)
- Running on local development machine
- No Databricks workspace available
- Testing and development

---

## Logo and Assets Not Displaying

### Issue: Logo shows 🎯 emoji instead of NiData logo

**Symptoms:**
- Browser tab shows target emoji instead of logo
- Application header shows "🎯 NiData" instead of logo image
- Logo file exists but not displayed

**Root Causes:**
1. Logo file (`NiData_Logo.png`) not present in assets directory
2. Assets directory not copied during Docker build
3. Incorrect file path or permissions
4. Container built before logo was added

**Solution:**

✅ **Step 1:** Add logo file to assets directory

```bash
# Copy your logo file
cp /path/to/NiData_Logo.png ~/NiData/docker/app/assets/

# Verify logo exists
ls -lh ~/NiData/docker/app/assets/NiData_Logo.png
```

✅ **Step 2:** Verify Dockerfile copies assets

Check `docker/docker/Dockerfile.streamlit` line 29:

```dockerfile
COPY ../app/assets/ /app/assets/
```

✅ **Step 3:** Rebuild Streamlit container

```bash
cd ~/NiData/docker/docker
docker-compose build streamlit-app
docker-compose up -d
```

✅ **Step 4:** Verify logo exists in container

```bash
docker exec nidata-streamlit ls -lh /app/assets/NiData_Logo.png
# Should show file with size > 0 bytes
```

✅ **Step 5:** Check logo file format

```bash
file ~/NiData/docker/app/assets/NiData_Logo.png
# Should output: PNG image data, ...
```

**Quick Fix (No Rebuild):**

```bash
# Copy logo directly into running container
docker cp ~/NiData/docker/app/assets/NiData_Logo.png nidata-streamlit:/app/assets/

# Restart container
docker restart nidata-streamlit
```

**Note:** Quick fix is temporary - logo will be lost when container is recreated.

---

## Container Health and Startup Issues

### Issue: Container exits immediately or won't start

**Symptoms:**
- Container status shows "Exited (1)" or "Restarting"
- Application not accessible on port 8501
- Health checks failing

**Diagnosis Steps:**

✅ **Step 1:** Check container status

```bash
docker ps -a | grep nidata
# Look for "Exited" status or restart count
```

✅ **Step 2:** View container logs

```bash
docker logs nidata-streamlit --tail 100
docker logs nidata-postgres --tail 50
docker logs nidata-schema-setup
```

✅ **Step 3:** Check for port conflicts

```bash
# Check if port 8501 is already in use
sudo lsof -i :8501
# or
sudo netstat -tlnp | grep 8501
```

✅ **Step 4:** Inspect container configuration

```bash
docker inspect nidata-streamlit
# Check environment variables, volumes, network settings
```

✅ **Step 5:** Check Docker daemon logs

```bash
sudo journalctl -u docker -n 100
```

**Common Solutions:**

1. **Port already in use:**
   ```bash
   # Kill process using port 8501
   sudo kill $(sudo lsof -t -i:8501)

   # Or change port in docker-compose.yml:
   ports:
     - "8502:8501"  # Use different external port
   ```

2. **Insufficient resources:**
   ```bash
   # Check Docker resource usage
   docker stats

   # Increase Docker memory/CPU in Docker Desktop settings
   ```

3. **Permission issues:**
   ```bash
   # Fix volume permissions
   sudo chown -R $USER:$USER ~/NiData/docker/uploads
   sudo chown -R $USER:$USER ~/NiData/docker/logs
   ```

---

## Network and Port Conflicts

### Issue: Cannot access application on localhost:8501

**Symptoms:**
- Browser shows "Connection refused" or "This site can't be reached"
- Container is running but application not accessible
- Port already in use errors

**Solution:**

✅ **Step 1:** Verify container is running and healthy

```bash
docker ps | grep streamlit
# Should show "healthy" status
```

✅ **Step 2:** Check port mapping

```bash
docker port nidata-streamlit
# Should show: 8501/tcp -> 0.0.0.0:8501
```

✅ **Step 3:** Test health endpoint

```bash
curl http://localhost:8501/_stcore/health
# Should return HTTP 200 OK
```

✅ **Step 4:** Check firewall rules

```bash
# Ubuntu/Debian
sudo ufw status
sudo ufw allow 8501/tcp

# CentOS/RHEL
sudo firewall-cmd --add-port=8501/tcp --permanent
sudo firewall-cmd --reload
```

✅ **Step 5:** Test from inside container

```bash
docker exec nidata-streamlit curl -f http://localhost:8501/_stcore/health
# Should succeed if Streamlit is running
```

---

## Data Persistence Issues

### Issue: Data lost after container restart

**Symptoms:**
- Database tables empty after restart
- Uploaded files disappear
- User data not persisting

**Root Cause:**
Data stored in container filesystem instead of Docker volumes.

**Solution:**

✅ **Step 1:** Verify Docker volumes exist

```bash
docker volume ls | grep nidata
# Should show: nidata_postgres_data
```

✅ **Step 2:** Check volume usage

```bash
docker volume inspect nidata_postgres_data
# Check Mountpoint and verify data exists
```

✅ **Step 3:** Verify volume mounts in docker-compose.yml

```yaml
services:
  postgres:
    volumes:
      - postgres_data:/var/lib/postgresql/data  # Named volume

  streamlit-app:
    volumes:
      - ../uploads:/app/uploads  # Host directory mount

volumes:
  postgres_data:
    driver: local
    name: nidata_postgres_data
```

✅ **Step 4:** Backup important data

```bash
# Backup PostgreSQL database
docker exec nidata-postgres pg_dump -U nidata nidata > backup_$(date +%Y%m%d).sql

# Backup uploads directory
tar -czf uploads_backup_$(date +%Y%m%d).tar.gz ~/NiData/docker/uploads/
```

---

## Performance Issues

### Issue: Slow application response or high resource usage

**Symptoms:**
- Pages take long time to load
- Database queries are slow
- High CPU or memory usage
- Container restarts due to resource limits

**Diagnosis:**

✅ **Step 1:** Monitor resource usage

```bash
# Real-time container stats
docker stats

# Check specific container
docker stats nidata-streamlit nidata-postgres
```

✅ **Step 2:** Check database performance

```bash
# Check active connections
docker exec nidata-postgres psql -U nidata -c "SELECT count(*) FROM pg_stat_activity;"

# Check slow queries
docker exec nidata-postgres psql -U nidata -c "SELECT query, state, wait_event_type FROM pg_stat_activity WHERE state != 'idle';"
```

✅ **Step 3:** Review Streamlit logs for errors

```bash
docker logs nidata-streamlit | grep -i "error\|warning\|slow"
```

**Solutions:**

1. **Increase container resources:**

   Update docker-compose.yml:
   ```yaml
   services:
     streamlit-app:
       deploy:
         resources:
           limits:
             cpus: '2'
             memory: 2G
           reservations:
             cpus: '1'
             memory: 1G
   ```

2. **Optimize database:**

   ```bash
   # Run VACUUM and ANALYZE
   docker exec nidata-postgres psql -U nidata -c "VACUUM ANALYZE;"

   # Check database size
   docker exec nidata-postgres psql -U nidata -c "SELECT pg_size_pretty(pg_database_size('nidata'));"
   ```

3. **Clear Streamlit cache:**

   ```bash
   # Clear cache directory in container
   docker exec nidata-streamlit rm -rf /tmp/.streamlit/
   docker restart nidata-streamlit
   ```

---

## Error Notification System

### Understanding the Error Notification Widget

NiData includes a built-in error notification system that displays in the upper-right corner of the application.

**Error Severity Levels:**

1. **🚨 CRITICAL (Red)** - Application cannot function properly
   - Database connection failures
   - Missing required dependencies
   - Critical configuration errors

2. **⚠️ WARNING (Yellow)** - Reduced functionality
   - Optional features disabled
   - Configuration issues with workarounds
   - Databricks connection in standalone mode (dismissible)

3. **ℹ️ INFO (Blue)** - Informational messages
   - Deployment mode notifications
   - Feature availability notices
   - Standalone mode indicator

**Using the Error Notification System:**

✅ **View Active Errors:**
- Look for badge in upper-right corner showing error count
- Click badge or expand "System Notifications" section
- Review error details, resolution steps, and documentation links

✅ **Dismiss Non-Critical Errors:**
- Click "✓ Dismiss" button for dismissible errors
- Errors marked as non-dismissible require action to resolve

✅ **Common Errors and Resolutions:**

| Error Code | Severity | Action Required |
|-----------|----------|-----------------|
| `DB_DRIVER_MISSING` | CRITICAL | Rebuild containers with psycopg2-binary |
| `DB_CONNECTION_FAILED` | CRITICAL | Check PostgreSQL container and credentials |
| `CONFIG_FILE_MISSING` | WARNING | Add config file or use defaults (dismissible) |
| `DATABRICKS_STANDALONE` | INFO | Normal for Docker deployment (dismissible) |
| `DATABRICKS_CONNECTION_ERROR` | WARNING | Expected in standalone mode (dismissible) |

---

## Quick Reference: Common Commands

### Container Management

```bash
# View all containers
docker ps -a

# View logs
docker logs nidata-streamlit --tail 100 --follow

# Restart specific container
docker restart nidata-streamlit

# Restart all services
cd ~/NiData/docker/docker
docker-compose restart

# Stop all services
docker-compose down

# Start all services
docker-compose --profile development up -d

# Rebuild specific service
docker-compose build --no-cache streamlit-app

# Rebuild all services
docker-compose build --no-cache

# Execute command in container
docker exec -it nidata-streamlit /bin/bash
```

### Database Commands

```bash
# Connect to PostgreSQL
docker exec -it nidata-postgres psql -U nidata

# Run SQL query
docker exec nidata-postgres psql -U nidata -c "SELECT * FROM use_cases LIMIT 10;"

# Backup database
docker exec nidata-postgres pg_dump -U nidata nidata > backup.sql

# Restore database
docker exec -i nidata-postgres psql -U nidata nidata < backup.sql

# Check database size
docker exec nidata-postgres psql -U nidata -c "SELECT pg_size_pretty(pg_database_size('nidata'));"
```

### Troubleshooting Commands

```bash
# Check disk space
docker system df

# Clean up unused resources
docker system prune -a

# View Docker events
docker events

# Inspect container
docker inspect nidata-streamlit

# Check network
docker network inspect nidata-network

# View volumes
docker volume ls
docker volume inspect nidata_postgres_data
```

---

## Getting Help

If you encounter issues not covered in this guide:

1. **Check container logs:**
   ```bash
   docker logs nidata-streamlit
   docker logs nidata-postgres
   ```

2. **Review application errors in UI:**
   - Check error notification widget (upper-right corner)
   - Expand error details for resolution steps

3. **Verify environment:**
   ```bash
   docker exec nidata-streamlit env | grep -E "DEPLOYMENT|PLATFORM|DATABASE"
   ```

4. **Collect diagnostic information:**
   ```bash
   # Save logs to file
   docker logs nidata-streamlit > streamlit.log 2>&1
   docker logs nidata-postgres > postgres.log 2>&1

   # Save container configuration
   docker inspect nidata-streamlit > streamlit-inspect.json
   docker inspect nidata-postgres > postgres-inspect.json
   ```

5. **Contact Support:**
   - Include log files and error messages
   - Specify deployment mode (Databricks or Standalone)
   - Provide steps to reproduce the issue

---

**Related Documentation:**
- [Container Rebuild Guide](CONTAINER_REBUILD.md)
- [Assets and Logo Integration](../app/assets/README.md)
- [Main README](../README.md)

---

**Last Updated:** 2026-01-07
**Document Version:** 2.0
**Maintained By:** NiData Platform Team
