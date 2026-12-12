-- Databricks notebook source
-- MAGIC %md
-- MAGIC # Create Unity Catalog for NiData
-- MAGIC
-- MAGIC This script creates the Unity Catalog structure for NiData.
-- MAGIC
-- MAGIC **Note:** This script is for Unity Catalog only. Community Edition users should skip this.

-- COMMAND ----------

-- Create development catalog
CREATE CATALOG IF NOT EXISTS nidata_dev
COMMENT 'NiData development environment - Use case and report metadata management';

-- COMMAND ----------

-- Create production catalog
CREATE CATALOG IF NOT EXISTS nidata_prod
COMMENT 'NiData production environment - Use case and report metadata management';

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Create Schemas in Development Catalog

-- COMMAND ----------

USE CATALOG nidata_dev;

-- Use cases schema
CREATE SCHEMA IF NOT EXISTS use_cases
COMMENT 'Use case management, requirements, and data lineage tracking';

-- Reports schema
CREATE SCHEMA IF NOT EXISTS reports
COMMENT 'Report catalog and lineage metadata';

-- Orchestration schema
CREATE SCHEMA IF NOT EXISTS orchestration
COMMENT 'AI agent execution tracking and workflow state management';

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Create Schemas in Production Catalog

-- COMMAND ----------

USE CATALOG nidata_prod;

-- Use cases schema
CREATE SCHEMA IF NOT EXISTS use_cases
COMMENT 'Use case management, requirements, and data lineage tracking';

-- Reports schema
CREATE SCHEMA IF NOT EXISTS reports
COMMENT 'Report catalog and lineage metadata';

-- Orchestration schema
CREATE SCHEMA IF NOT EXISTS orchestration
COMMENT 'AI agent execution tracking and workflow state management';

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Create Volumes for File Storage

-- COMMAND ----------

-- Development volumes
USE CATALOG nidata_dev;
USE SCHEMA use_cases;

CREATE VOLUME IF NOT EXISTS app_data
COMMENT 'Application data including CSV uploads, configuration files, and artifacts';

CREATE VOLUME IF NOT EXISTS working_data
COMMENT 'Working data including temporary files, error logs, and processing outputs';

-- COMMAND ----------

-- Production volumes
USE CATALOG nidata_prod;
USE SCHEMA use_cases;

CREATE VOLUME IF NOT EXISTS app_data
COMMENT 'Application data including CSV uploads, configuration files, and artifacts';

CREATE VOLUME IF NOT EXISTS working_data
COMMENT 'Working data including temporary files, error logs, and processing outputs';

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Verify Setup

-- COMMAND ----------

-- Show all catalogs
SHOW CATALOGS;

-- COMMAND ----------

-- Show schemas in development
USE CATALOG nidata_dev;
SHOW SCHEMAS;

-- COMMAND ----------

-- Show volumes in use_cases schema
USE SCHEMA use_cases;
SHOW VOLUMES;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Grant Permissions (Optional)
-- MAGIC
-- MAGIC Uncomment and modify these statements to grant permissions to users/groups.

-- COMMAND ----------

-- -- Grant usage to all users
-- GRANT USE CATALOG ON CATALOG nidata_dev TO `account users`;
-- GRANT USE SCHEMA ON SCHEMA nidata_dev.use_cases TO `account users`;
-- GRANT USE SCHEMA ON SCHEMA nidata_dev.reports TO `account users`;
-- GRANT USE SCHEMA ON SCHEMA nidata_dev.orchestration TO `account users`;

-- -- Grant read access to data analysts
-- GRANT SELECT ON SCHEMA nidata_dev.use_cases TO `data_analysts`;
-- GRANT SELECT ON SCHEMA nidata_dev.reports TO `data_analysts`;

-- -- Grant write access to data engineers
-- GRANT MODIFY ON SCHEMA nidata_dev.use_cases TO `data_engineers`;
-- GRANT MODIFY ON SCHEMA nidata_dev.reports TO `data_engineers`;
-- GRANT MODIFY ON SCHEMA nidata_dev.orchestration TO `data_engineers`;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Next Steps
-- MAGIC
-- MAGIC ✅ Catalog and schemas created successfully!
-- MAGIC
-- MAGIC Next, run the schema deployment notebook to create tables:
-- MAGIC - `/databricks/notebooks/01_Deploy_Schema`
