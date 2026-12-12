"""
NiData Use Case Workspace Manager for Databricks
Handles creation and management of dedicated workspaces for each use case

This module provides:
- Workspace creation with folder structure
- Schema creation for use case isolation
- Artifact deployment to workspaces
- Workspace lifecycle management
- Collaboration permissions

Designed for Databricks environments with Unity Catalog and Workspace APIs.
"""

import yaml
import os
import json
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
from dataclasses import dataclass, asdict, field
from enum import Enum
import logging
import re


class WorkspaceStatus(str, Enum):
    """Workspace lifecycle status"""
    CREATING = "CREATING"
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"
    DELETED = "DELETED"
    ERROR = "ERROR"


class ArtifactType(str, Enum):
    """Types of artifacts that can be deployed"""
    DDL = "DDL"
    NOTEBOOK = "NOTEBOOK"
    PIPELINE = "PIPELINE"
    CONFIG = "CONFIG"
    DASHBOARD = "DASHBOARD"
    QUERY = "QUERY"
    JOB = "JOB"


@dataclass
class WorkspaceConfig:
    """Configuration for a use case workspace"""
    use_case_id: str
    workspace_name: str
    base_path: str = "/Workspace/Shared/NiData/use_cases"
    catalog: str = "nidata_dev"
    create_schema: bool = True
    deploy_ddl: bool = True
    deploy_notebooks: bool = True
    deploy_pipelines: bool = False
    permissions: Dict[str, str] = field(default_factory=dict)


@dataclass
class WorkspaceInfo:
    """Information about a created workspace"""
    use_case_id: str
    workspace_name: str
    workspace_path: str
    schema_name: str
    status: WorkspaceStatus
    created_at: datetime
    created_by: str
    artifacts_deployed: List[str] = field(default_factory=list)
    permissions: Dict[str, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DeploymentResult:
    """Result of an artifact deployment"""
    artifact_type: ArtifactType
    artifact_name: str
    artifact_path: str
    success: bool
    message: str
    deployed_at: datetime = field(default_factory=datetime.now)


class UseCaseWorkspaceManager:
    """
    Manages dedicated workspaces for use cases in Databricks

    Provides functionality to:
    - Create isolated workspaces with proper folder structure
    - Create dedicated schemas in Unity Catalog
    - Deploy artifacts (DDL, notebooks, pipelines)
    - Manage workspace permissions
    - Track workspace lifecycle
    """

    FOLDER_STRUCTURE = [
        "notebooks",
        "notebooks/ingestion",
        "notebooks/transformation",
        "notebooks/quality",
        "notebooks/testing",
        "ddl",
        "ddl/staging",
        "ddl/target",
        "ddl/views",
        "pipelines",
        "configs",
        "tests",
        "docs",
        "artifacts"
    ]

    def __init__(self, config_path: str = None, environment: str = "dev"):
        """
        Initialize the workspace manager

        Args:
            config_path: Path to configuration file
            environment: Environment (dev, staging, prod)
        """
        self.environment = environment
        self.config = self._load_config(config_path)
        self.logger = self._setup_logging()
        self._init_spark()

    def _load_config(self, config_path: Optional[str]) -> Dict:
        """Load configuration from file or defaults"""
        if config_path:
            try:
                with open(config_path, 'r') as f:
                    return yaml.safe_load(f)
            except FileNotFoundError:
                pass

        # Try default paths
        default_paths = [
            "config.databricks.yaml",
            "../config/config.databricks.yaml",
            f"config.{self.environment}.yaml"
        ]

        for path in default_paths:
            try:
                with open(path, 'r') as f:
                    return yaml.safe_load(f)
            except FileNotFoundError:
                continue

        # Return defaults
        return {
            'database': {
                'catalog': os.getenv('NIDATA_CATALOG', 'nidata_dev'),
                'schemas': {'use_cases': 'use_cases'}
            },
            'workspace': {
                'base_path': '/Workspace/Shared/NiData/use_cases',
                'default_permissions': {
                    'nidata-admins': 'CAN_MANAGE',
                    'nidata-users': 'CAN_EDIT'
                }
            }
        }

    def _setup_logging(self) -> logging.Logger:
        """Setup logging configuration"""
        logger = logging.getLogger('workspace_manager')
        logger.setLevel(logging.INFO)

        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter('%(levelname)s:%(name)s:%(message)s'))
            logger.addHandler(handler)

        return logger

    def _init_spark(self):
        """Initialize Spark session"""
        try:
            from pyspark.sql import SparkSession
            from pyspark.dbutils import DBUtils

            self.spark = SparkSession.builder.getOrCreate()
            self.dbutils = DBUtils(self.spark)
            self.spark_available = True
        except ImportError:
            self.spark = None
            self.dbutils = None
            self.spark_available = False

    @property
    def catalog_name(self) -> str:
        """Get catalog name from config"""
        return self.config.get('database', {}).get('catalog', 'nidata_dev')

    @property
    def base_schema(self) -> str:
        """Get base schema name"""
        return self.config.get('database', {}).get('schemas', {}).get('use_cases', 'use_cases')

    def sanitize_name(self, name: str) -> str:
        """Sanitize a name for use in paths and identifiers"""
        # Replace spaces and special chars with underscores
        sanitized = re.sub(r'[^a-zA-Z0-9_]', '_', name)
        # Remove consecutive underscores
        sanitized = re.sub(r'_+', '_', sanitized)
        # Remove leading/trailing underscores
        sanitized = sanitized.strip('_')
        # Lowercase and limit length
        return sanitized.lower()[:50]

    def generate_schema_name(self, use_case_id: str) -> str:
        """Generate schema name for a use case"""
        sanitized = self.sanitize_name(use_case_id)
        return f"uc_{sanitized}"

    def create_workspace(self, config: WorkspaceConfig) -> WorkspaceInfo:
        """
        Create a dedicated workspace for a use case

        Args:
            config: Workspace configuration

        Returns:
            WorkspaceInfo with created workspace details
        """
        self.logger.info(f"Creating workspace for use case: {config.use_case_id}")

        # Sanitize workspace name
        workspace_name = self.sanitize_name(config.workspace_name)
        workspace_path = f"{config.base_path}/{workspace_name}"
        schema_name = self.generate_schema_name(config.use_case_id)

        # Create workspace info
        workspace_info = WorkspaceInfo(
            use_case_id=config.use_case_id,
            workspace_name=workspace_name,
            workspace_path=workspace_path,
            schema_name=schema_name,
            status=WorkspaceStatus.CREATING,
            created_at=datetime.now(),
            created_by=self._get_current_user(),
            permissions=config.permissions
        )

        try:
            # Step 1: Create folder structure
            self._create_folder_structure(workspace_path)

            # Step 2: Create dedicated schema
            if config.create_schema:
                self._create_use_case_schema(config.use_case_id, schema_name)

            # Step 3: Create workspace metadata file
            self._create_workspace_metadata(workspace_path, workspace_info)

            # Step 4: Deploy initial artifacts
            deployed_artifacts = []

            if config.deploy_ddl:
                ddl_result = self._deploy_initial_ddl(config.use_case_id, workspace_path, schema_name)
                if ddl_result.success:
                    deployed_artifacts.append(ddl_result.artifact_path)

            if config.deploy_notebooks:
                notebook_results = self._deploy_initial_notebooks(config.use_case_id, workspace_path)
                deployed_artifacts.extend([r.artifact_path for r in notebook_results if r.success])

            # Step 5: Record workspace in metadata table
            self._record_workspace(workspace_info)

            # Step 6: Apply permissions
            if config.permissions:
                self._apply_permissions(workspace_path, config.permissions)

            workspace_info.status = WorkspaceStatus.ACTIVE
            workspace_info.artifacts_deployed = deployed_artifacts

            self.logger.info(f"✅ Workspace created: {workspace_path}")
            return workspace_info

        except Exception as e:
            self.logger.error(f"❌ Failed to create workspace: {str(e)}")
            workspace_info.status = WorkspaceStatus.ERROR
            workspace_info.metadata['error'] = str(e)
            return workspace_info

    def _create_folder_structure(self, workspace_path: str):
        """Create the folder structure for a workspace"""
        self.logger.info(f"Creating folder structure at {workspace_path}")

        if self.spark_available:
            for folder in self.FOLDER_STRUCTURE:
                folder_path = f"{workspace_path}/{folder}"
                try:
                    # Use dbutils to create folders
                    dbfs_path = folder_path.replace('/Workspace', 'dbfs:/Workspace')
                    self.dbutils.fs.mkdirs(dbfs_path)
                except Exception as e:
                    # Folder may already exist
                    self.logger.debug(f"Folder creation note: {str(e)}")
        else:
            # Local fallback
            for folder in self.FOLDER_STRUCTURE:
                folder_path = f"{workspace_path}/{folder}"
                os.makedirs(folder_path, exist_ok=True)

    def _create_use_case_schema(self, use_case_id: str, schema_name: str):
        """Create a dedicated schema for the use case"""
        if not self.spark_available:
            self.logger.warning("Spark not available, skipping schema creation")
            return

        self.logger.info(f"Creating schema: {self.catalog_name}.{schema_name}")

        create_schema_sql = f"""
            CREATE SCHEMA IF NOT EXISTS {self.catalog_name}.{schema_name}
            COMMENT 'Dedicated schema for use case: {use_case_id}'
        """

        self.spark.sql(create_schema_sql)
        self.logger.info(f"✅ Schema created: {self.catalog_name}.{schema_name}")

    def _create_workspace_metadata(self, workspace_path: str, workspace_info: WorkspaceInfo):
        """Create workspace metadata file"""
        metadata = {
            'use_case_id': workspace_info.use_case_id,
            'workspace_name': workspace_info.workspace_name,
            'workspace_path': workspace_info.workspace_path,
            'schema_name': workspace_info.schema_name,
            'catalog': self.catalog_name,
            'created_at': workspace_info.created_at.isoformat(),
            'created_by': workspace_info.created_by,
            'status': workspace_info.status.value,
            'version': '1.0'
        }

        metadata_path = f"{workspace_path}/workspace.yaml"

        if self.spark_available:
            dbfs_path = metadata_path.replace('/Workspace', 'dbfs:/Workspace')
            self.dbutils.fs.put(dbfs_path, yaml.dump(metadata, default_flow_style=False), overwrite=True)
        else:
            with open(metadata_path, 'w') as f:
                yaml.dump(metadata, f, default_flow_style=False)

    def _deploy_initial_ddl(
        self,
        use_case_id: str,
        workspace_path: str,
        schema_name: str
    ) -> DeploymentResult:
        """Deploy initial DDL structure to workspace"""
        from artifact_generator import ArtifactGenerator

        try:
            generator = ArtifactGenerator(self.catalog_name, schema_name)
            ddl_content = generator.generate_schema_ddl(use_case_id)

            ddl_path = f"{workspace_path}/ddl/schema.sql"

            if self.spark_available:
                dbfs_path = ddl_path.replace('/Workspace', 'dbfs:/Workspace')
                self.dbutils.fs.put(dbfs_path, ddl_content, overwrite=True)
            else:
                with open(ddl_path, 'w') as f:
                    f.write(ddl_content)

            return DeploymentResult(
                artifact_type=ArtifactType.DDL,
                artifact_name="schema.sql",
                artifact_path=ddl_path,
                success=True,
                message="DDL deployed successfully"
            )

        except Exception as e:
            return DeploymentResult(
                artifact_type=ArtifactType.DDL,
                artifact_name="schema.sql",
                artifact_path="",
                success=False,
                message=f"DDL deployment failed: {str(e)}"
            )

    def _deploy_initial_notebooks(
        self,
        use_case_id: str,
        workspace_path: str
    ) -> List[DeploymentResult]:
        """Deploy initial notebook templates"""
        results = []

        notebook_templates = [
            {
                'name': '01_Setup',
                'path': 'notebooks/01_Setup',
                'content': self._generate_setup_notebook(use_case_id)
            },
            {
                'name': '02_Ingestion',
                'path': 'notebooks/ingestion/02_Ingestion',
                'content': self._generate_ingestion_notebook(use_case_id)
            },
            {
                'name': '03_Quality_Checks',
                'path': 'notebooks/quality/03_Quality_Checks',
                'content': self._generate_quality_notebook(use_case_id)
            },
            {
                'name': '04_Transformation',
                'path': 'notebooks/transformation/04_Transformation',
                'content': self._generate_transformation_notebook(use_case_id)
            }
        ]

        for template in notebook_templates:
            try:
                notebook_path = f"{workspace_path}/{template['path']}"

                if self.spark_available:
                    # For Databricks, we would use the Workspace API
                    # Here we save as .py files that can be imported
                    file_path = f"{notebook_path}.py"
                    dbfs_path = file_path.replace('/Workspace', 'dbfs:/Workspace')
                    self.dbutils.fs.put(dbfs_path, template['content'], overwrite=True)
                else:
                    file_path = f"{notebook_path}.py"
                    os.makedirs(os.path.dirname(file_path), exist_ok=True)
                    with open(file_path, 'w') as f:
                        f.write(template['content'])

                results.append(DeploymentResult(
                    artifact_type=ArtifactType.NOTEBOOK,
                    artifact_name=template['name'],
                    artifact_path=notebook_path,
                    success=True,
                    message="Notebook deployed successfully"
                ))

            except Exception as e:
                results.append(DeploymentResult(
                    artifact_type=ArtifactType.NOTEBOOK,
                    artifact_name=template['name'],
                    artifact_path="",
                    success=False,
                    message=f"Notebook deployment failed: {str(e)}"
                ))

        return results

    def _generate_setup_notebook(self, use_case_id: str) -> str:
        """Generate setup notebook content"""
        return f'''# Databricks notebook source
# MAGIC %md
# MAGIC # Use Case Setup: {use_case_id}
# MAGIC
# MAGIC This notebook initializes the environment for the use case.

# COMMAND ----------

# Configuration
USE_CASE_ID = "{use_case_id}"
CATALOG = "{self.catalog_name}"
SCHEMA = "{self.generate_schema_name(use_case_id)}"

# COMMAND ----------

# Set context
spark.sql(f"USE CATALOG {{CATALOG}}")
spark.sql(f"USE SCHEMA {{SCHEMA}}")

# COMMAND ----------

# Verify setup
print(f"Use Case ID: {{USE_CASE_ID}}")
print(f"Catalog: {{CATALOG}}")
print(f"Schema: {{SCHEMA}}")
print("Setup complete!")
'''

    def _generate_ingestion_notebook(self, use_case_id: str) -> str:
        """Generate ingestion notebook content"""
        return f'''# Databricks notebook source
# MAGIC %md
# MAGIC # Data Ingestion: {use_case_id}
# MAGIC
# MAGIC This notebook handles data ingestion from source systems.

# COMMAND ----------

# MAGIC %run ../01_Setup

# COMMAND ----------

# MAGIC %md
# MAGIC ## Source System Configuration
# MAGIC Configure your source system connections below.

# COMMAND ----------

# Source configuration - customize per source system
source_config = {{
    "source_type": "JDBC",  # JDBC, API, FILE, DELTA_SHARING
    "connection_name": "",   # Name of the connection in Unity Catalog
    "source_table": "",      # Source table or endpoint
}}

# COMMAND ----------

# MAGIC %md
# MAGIC ## Extract Data

# COMMAND ----------

def extract_data(config):
    """Extract data from source system"""
    # Implement based on source type
    pass

# raw_df = extract_data(source_config)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Load to Staging

# COMMAND ----------

# Load to staging table
# raw_df.write.mode("append").saveAsTable(f"stg_{{USE_CASE_ID}}_raw")
'''

    def _generate_quality_notebook(self, use_case_id: str) -> str:
        """Generate quality checks notebook content"""
        return f'''# Databricks notebook source
# MAGIC %md
# MAGIC # Data Quality Checks: {use_case_id}
# MAGIC
# MAGIC This notebook applies data quality rules and validations.

# COMMAND ----------

# MAGIC %run ../01_Setup

# COMMAND ----------

# MAGIC %md
# MAGIC ## Quality Rules
# MAGIC Define your data quality rules below.

# COMMAND ----------

quality_rules = [
    {{
        "rule_name": "not_null_check",
        "rule_type": "COMPLETENESS",
        "column": "",
        "expression": "column IS NOT NULL",
        "severity": "ERROR"
    }},
    # Add more rules as needed
]

# COMMAND ----------

# MAGIC %md
# MAGIC ## Run Quality Checks

# COMMAND ----------

def run_quality_checks(df, rules):
    """Run quality checks on dataframe"""
    results = []
    for rule in rules:
        # Implement rule validation
        pass
    return results

# COMMAND ----------

# MAGIC %md
# MAGIC ## Quality Report

# COMMAND ----------

# Generate quality report
# quality_results = run_quality_checks(staging_df, quality_rules)
'''

    def _generate_transformation_notebook(self, use_case_id: str) -> str:
        """Generate transformation notebook content"""
        return f'''# Databricks notebook source
# MAGIC %md
# MAGIC # Data Transformation: {use_case_id}
# MAGIC
# MAGIC This notebook applies transformations and loads to target tables.

# COMMAND ----------

# MAGIC %run ../01_Setup

# COMMAND ----------

# MAGIC %md
# MAGIC ## Transformation Logic
# MAGIC Define your transformations below.

# COMMAND ----------

from pyspark.sql import functions as F

# COMMAND ----------

def apply_transformations(df):
    """Apply transformation logic"""
    transformed_df = df
    # Add transformations here
    return transformed_df

# COMMAND ----------

# MAGIC %md
# MAGIC ## Load to Target

# COMMAND ----------

def load_to_target(df, target_table, mode="merge"):
    """Load data to target table"""
    if mode == "merge":
        # Implement SCD logic if needed
        pass
    else:
        df.write.mode(mode).saveAsTable(target_table)

# COMMAND ----------

# Execute pipeline
# staging_df = spark.table(f"stg_{{USE_CASE_ID}}_raw")
# transformed_df = apply_transformations(staging_df)
# load_to_target(transformed_df, f"{{USE_CASE_ID}}_target")
'''

    def _record_workspace(self, workspace_info: WorkspaceInfo):
        """Record workspace in metadata table"""
        if not self.spark_available:
            return

        try:
            self.spark.sql(f"""
                INSERT INTO {self.catalog_name}.{self.base_schema}.use_case_workspaces (
                    use_case_id, workspace_name, workspace_path, schema_name,
                    status, created_at, created_by
                ) VALUES (
                    '{workspace_info.use_case_id}',
                    '{workspace_info.workspace_name}',
                    '{workspace_info.workspace_path}',
                    '{workspace_info.schema_name}',
                    '{workspace_info.status.value}',
                    CURRENT_TIMESTAMP(),
                    '{workspace_info.created_by}'
                )
            """)
        except Exception as e:
            self.logger.warning(f"Could not record workspace: {str(e)}")

    def _apply_permissions(self, workspace_path: str, permissions: Dict[str, str]):
        """Apply permissions to workspace"""
        # This would use the Databricks Workspace API
        self.logger.info(f"Applying permissions to {workspace_path}: {permissions}")

    def _get_current_user(self) -> str:
        """Get current user"""
        if self.spark_available:
            try:
                return self.spark.sql("SELECT CURRENT_USER()").collect()[0][0]
            except:
                pass
        return os.getenv('USER', 'unknown')

    def list_workspaces(self, use_case_id: str = None) -> List[WorkspaceInfo]:
        """List workspaces, optionally filtered by use case"""
        if not self.spark_available:
            return []

        try:
            query = f"SELECT * FROM {self.catalog_name}.{self.base_schema}.use_case_workspaces"
            if use_case_id:
                query += f" WHERE use_case_id = '{use_case_id}'"
            query += " ORDER BY created_at DESC"

            df = self.spark.sql(query)

            workspaces = []
            for row in df.collect():
                workspaces.append(WorkspaceInfo(
                    use_case_id=row['use_case_id'],
                    workspace_name=row['workspace_name'],
                    workspace_path=row['workspace_path'],
                    schema_name=row['schema_name'],
                    status=WorkspaceStatus(row['status']),
                    created_at=row['created_at'],
                    created_by=row['created_by']
                ))

            return workspaces

        except Exception as e:
            self.logger.error(f"Failed to list workspaces: {str(e)}")
            return []

    def archive_workspace(self, use_case_id: str) -> bool:
        """Archive a workspace"""
        if not self.spark_available:
            return False

        try:
            self.spark.sql(f"""
                UPDATE {self.catalog_name}.{self.base_schema}.use_case_workspaces
                SET status = '{WorkspaceStatus.ARCHIVED.value}',
                    updated_at = CURRENT_TIMESTAMP()
                WHERE use_case_id = '{use_case_id}'
            """)
            return True
        except Exception as e:
            self.logger.error(f"Failed to archive workspace: {str(e)}")
            return False

    def deploy_artifact(
        self,
        use_case_id: str,
        artifact_type: ArtifactType,
        artifact_name: str,
        artifact_content: str
    ) -> DeploymentResult:
        """Deploy an artifact to a workspace"""
        workspaces = self.list_workspaces(use_case_id)

        if not workspaces:
            return DeploymentResult(
                artifact_type=artifact_type,
                artifact_name=artifact_name,
                artifact_path="",
                success=False,
                message=f"No workspace found for use case: {use_case_id}"
            )

        workspace = workspaces[0]

        # Determine artifact path based on type
        type_paths = {
            ArtifactType.DDL: "ddl",
            ArtifactType.NOTEBOOK: "notebooks",
            ArtifactType.PIPELINE: "pipelines",
            ArtifactType.CONFIG: "configs",
            ArtifactType.DASHBOARD: "artifacts",
            ArtifactType.QUERY: "artifacts",
            ArtifactType.JOB: "artifacts"
        }

        artifact_folder = type_paths.get(artifact_type, "artifacts")
        artifact_path = f"{workspace.workspace_path}/{artifact_folder}/{artifact_name}"

        try:
            if self.spark_available:
                dbfs_path = artifact_path.replace('/Workspace', 'dbfs:/Workspace')
                self.dbutils.fs.put(dbfs_path, artifact_content, overwrite=True)
            else:
                os.makedirs(os.path.dirname(artifact_path), exist_ok=True)
                with open(artifact_path, 'w') as f:
                    f.write(artifact_content)

            return DeploymentResult(
                artifact_type=artifact_type,
                artifact_name=artifact_name,
                artifact_path=artifact_path,
                success=True,
                message="Artifact deployed successfully"
            )

        except Exception as e:
            return DeploymentResult(
                artifact_type=artifact_type,
                artifact_name=artifact_name,
                artifact_path="",
                success=False,
                message=f"Artifact deployment failed: {str(e)}"
            )


# Convenience functions for notebook usage
def create_use_case_workspace(
    use_case_id: str,
    workspace_name: str,
    catalog: str = None,
    create_schema: bool = True,
    deploy_ddl: bool = True
) -> WorkspaceInfo:
    """
    Create a workspace for a use case

    Example usage in notebook:
        from workspace_manager import create_use_case_workspace

        workspace = create_use_case_workspace(
            use_case_id="UC_20240115_ABC123",
            workspace_name="customer_360_ingestion"
        )
    """
    manager = UseCaseWorkspaceManager()

    config = WorkspaceConfig(
        use_case_id=use_case_id,
        workspace_name=workspace_name,
        catalog=catalog or manager.catalog_name,
        create_schema=create_schema,
        deploy_ddl=deploy_ddl
    )

    return manager.create_workspace(config)


def list_use_case_workspaces(use_case_id: str = None) -> List[WorkspaceInfo]:
    """List workspaces"""
    manager = UseCaseWorkspaceManager()
    return manager.list_workspaces(use_case_id)


if __name__ == "__main__":
    # Test
    print("Workspace Manager module loaded successfully")
