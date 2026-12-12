"""
NiData Schema Setup for Databricks
Automated Unity Catalog schema deployment with full configuration management

This module handles:
- Catalog and schema creation in Unity Catalog
- Delta Lake table deployment with proper properties
- Reference data seeding using MERGE statements
- Volume creation for file storage
- Deployment verification

Designed specifically for Databricks environments with Unity Catalog.
"""

import yaml
import os
import re
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import logging


class DatabricksSchemaSetup:
    """
    Handles Unity Catalog schema deployment for NiData on Databricks

    This class is specifically designed for Databricks environments and
    handles all the platform-specific requirements for Delta Lake tables.
    """

    def __init__(self, config_path: str = None, environment: str = "dev"):
        """
        Initialize Databricks schema setup

        Args:
            config_path: Path to configuration file (auto-detected if None)
            environment: Environment name (dev, prod, staging)
        """
        self.environment = environment
        self.config = self._load_config(config_path, environment)
        self.logger = self._setup_logging()
        self._init_spark()

    def _load_config(self, config_path: Optional[str], environment: str) -> Dict:
        """
        Load and merge configuration files

        Searches for config in multiple locations:
        1. Provided config_path
        2. Workspace path based on current notebook location
        3. Default paths in the repository
        """
        # Try to find config file
        config_paths_to_try = []

        if config_path:
            config_paths_to_try.append(config_path)

        # Add workspace paths to search
        try:
            # Try to get current notebook path from dbutils
            from pyspark.dbutils import DBUtils
            from pyspark.sql import SparkSession
            spark = SparkSession.builder.getOrCreate()
            dbutils = DBUtils(spark)
            notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()

            # Derive config paths from notebook location
            workspace_base = '/'.join(notebook_path.split('/')[:-2])  # Go up to NiData root
            config_paths_to_try.extend([
                f"/Workspace{workspace_base}/databricks/config/config.{environment}.yaml",
                f"/Workspace{workspace_base}/databricks/config/config.databricks.yaml",
                f"/Workspace{workspace_base}/config/config.{environment}.yaml",
            ])
        except:
            pass

        # Default paths
        config_paths_to_try.extend([
            f"config.{environment}.yaml",
            f"config.databricks.yaml",
            "config.yaml",
        ])

        # Find and load config
        config = None
        config_found_path = None

        for path in config_paths_to_try:
            try:
                with open(path, 'r') as f:
                    config = yaml.safe_load(f)
                    config_found_path = path
                    break
            except FileNotFoundError:
                continue

        if config is None:
            raise FileNotFoundError(
                f"Configuration file not found. Tried: {config_paths_to_try}\n"
                f"Please create a config.{environment}.yaml file."
            )

        # Store the config path for reference
        config['_config_path'] = config_found_path

        return config

    def _setup_logging(self) -> logging.Logger:
        """Setup logging configuration"""
        log_level_str = self.config.get('logging', {}).get('level', 'INFO')
        log_level = getattr(logging, log_level_str, logging.INFO)

        # Create logger
        logger = logging.getLogger('schema_setup')
        logger.setLevel(log_level)

        # Add handler if not already present
        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setLevel(log_level)
            formatter = logging.Formatter('%(levelname)s:%(name)s:%(message)s')
            handler.setFormatter(formatter)
            logger.addHandler(handler)

        return logger

    def _init_spark(self):
        """Initialize Spark session for Databricks"""
        try:
            from pyspark.sql import SparkSession
            self.spark = SparkSession.builder.getOrCreate()
            self.logger.info("Spark session initialized")
        except ImportError:
            raise RuntimeError("Databricks environment required but PySpark not available")

    def _resolve_path_placeholders(self, path: str) -> str:
        """
        Replace placeholders in paths with actual values

        Handles {username}, {catalog}, and other common placeholders.
        """
        if not path or '{' not in path:
            return path

        # Replace {username} with current user's email
        if '{username}' in path:
            try:
                from pyspark.dbutils import DBUtils
                dbutils = DBUtils(self.spark)
                notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
                # Username is typically at index 2: /Users/email@company.com/...
                parts = notebook_path.split('/')
                if len(parts) > 2 and parts[1] == 'Users':
                    username = parts[2]
                else:
                    # Fallback: try to get from Spark
                    username = self.spark.sql("SELECT current_user()").collect()[0][0]
                path = path.replace('{username}', username)
            except Exception as e:
                self.logger.warning(f"Could not resolve {{username}} placeholder: {e}")

        # Replace {catalog} with catalog name
        if '{catalog}' in path:
            path = path.replace('{catalog}', self.catalog_name)

        return path

    def _execute_sql(self, sql: str) -> any:
        """Execute SQL statement and return result"""
        return self.spark.sql(sql)

    @property
    def catalog_name(self) -> str:
        """Get the catalog name from config"""
        return self.config['database']['catalog']

    @property
    def schemas(self) -> Dict[str, str]:
        """Get the schemas dictionary from config"""
        return self.config['database']['schemas']

    def create_catalog(self, drop_existing: bool = False) -> bool:
        """
        Create Unity Catalog

        Args:
            drop_existing: Whether to drop existing catalog before creation

        Returns:
            Success status
        """
        try:
            if drop_existing:
                self.logger.warning(f"Dropping catalog: {self.catalog_name}")
                self._execute_sql(f"DROP CATALOG IF EXISTS {self.catalog_name} CASCADE")

            self.logger.info(f"Creating catalog: {self.catalog_name}")

            comment = f"NiData {self.environment} environment - Use case and report metadata management"
            self._execute_sql(f"""
                CREATE CATALOG IF NOT EXISTS {self.catalog_name}
                COMMENT '{comment}'
            """)

            self.logger.info(f"✅ Catalog '{self.catalog_name}' ready")
            return True

        except Exception as e:
            self.logger.error(f"❌ Failed to create catalog: {str(e)}")
            return False

    def create_schemas(self) -> bool:
        """
        Create all schemas defined in configuration

        Ensures all three schemas (use_cases, reports, orchestration) exist.
        """
        try:
            # Ensure all required schemas are in config
            required_schemas = ['use_cases', 'reports', 'orchestration']
            for schema_key in required_schemas:
                if schema_key not in self.schemas:
                    self.schemas[schema_key] = schema_key
                    self.logger.warning(f"⚠️  Added missing schema to config: {schema_key}")

            self.logger.info(f"📦 Creating schemas in catalog: {self.catalog_name}")

            # Set catalog context
            self._execute_sql(f"USE CATALOG {self.catalog_name}")

            schema_comments = {
                'use_cases': 'Use case management, requirements, and data lineage tracking',
                'reports': 'Report catalog and lineage metadata',
                'orchestration': 'AI agent execution tracking and workflow state management'
            }

            for schema_key, schema_name in self.schemas.items():
                comment = schema_comments.get(schema_key, f'Schema for {schema_key.replace("_", " ")}')
                self._execute_sql(f"""
                    CREATE SCHEMA IF NOT EXISTS {schema_name}
                    COMMENT '{comment}'
                """)
                self.logger.info(f"✅ Schema created: {self.catalog_name}.{schema_name}")

            return True

        except Exception as e:
            self.logger.error(f"❌ Failed to create schemas: {str(e)}")
            return False

    def create_volumes(self) -> bool:
        """Create Unity Catalog volumes for file storage"""
        try:
            volumes = self.config['database'].get('volumes', {})

            if not volumes:
                self.logger.info("No volumes defined in config, skipping")
                return True

            # Volumes are created in the use_cases schema
            schema_name = self.schemas.get('use_cases', 'use_cases')

            self._execute_sql(f"USE CATALOG {self.catalog_name}")
            self._execute_sql(f"USE SCHEMA {schema_name}")

            volume_comments = {
                'app_data': 'Application data including CSV uploads, configuration files, and artifacts',
                'working_data': 'Working data including temporary files, error logs, and processing outputs'
            }

            for volume_key, volume_name in volumes.items():
                comment = volume_comments.get(volume_key, f'Storage for {volume_key.replace("_", " ")}')
                self._execute_sql(f"""
                    CREATE VOLUME IF NOT EXISTS {volume_name}
                    COMMENT '{comment}'
                """)
                self.logger.info(f"✅ Volume created: {volume_name}")

            return True

        except Exception as e:
            self.logger.error(f"❌ Failed to create volumes: {str(e)}")
            return False

    def _replace_placeholders(self, sql: str) -> str:
        """
        Replace configuration placeholders in SQL

        Handles placeholders:
        - {catalog} -> catalog name
        - {use_cases_schema} -> use_cases schema name
        - {reports_schema} -> reports schema name
        - {orchestration_schema} -> orchestration schema name
        """
        replacements = {
            '{catalog}': self.catalog_name,
            '{use_cases_schema}': self.schemas.get('use_cases', 'use_cases'),
            '{reports_schema}': self.schemas.get('reports', 'reports'),
            '{orchestration_schema}': self.schemas.get('orchestration', 'orchestration'),
        }

        for placeholder, value in replacements.items():
            sql = sql.replace(placeholder, value)

        return sql

    def _split_sql_statements(self, sql: str) -> List[str]:
        """
        Split SQL file into individual statements

        Handles:
        - Single-line comments (--)
        - Multi-line comments (/* */)
        - MAGIC commands (-- MAGIC)
        - COMMAND separators (-- COMMAND ----------)
        """
        # Remove MAGIC lines and COMMAND separators
        lines = []
        for line in sql.split('\n'):
            stripped = line.strip()
            # Skip MAGIC lines
            if stripped.startswith('-- MAGIC'):
                continue
            # Skip COMMAND separators
            if stripped.startswith('-- COMMAND'):
                continue
            # Keep other lines (including regular comments)
            lines.append(line)

        sql_clean = '\n'.join(lines)

        # Remove multi-line comments
        sql_clean = re.sub(r'/\*.*?\*/', '', sql_clean, flags=re.DOTALL)

        # Remove single-line comments
        sql_clean = re.sub(r'--[^\n]*', '', sql_clean)

        # Split by semicolon and filter empty statements
        statements = []
        for stmt in sql_clean.split(';'):
            stmt = stmt.strip()
            if stmt and not stmt.isspace():
                statements.append(stmt)

        return statements

    def deploy_tables(self, ddl_file: str = None) -> bool:
        """
        Deploy table structures from DDL file

        Args:
            ddl_file: Path to SQL file containing table definitions
                     If None, uses schema_setup.schema_sql_path from config

        Returns:
            Success status
        """
        try:
            # Get DDL file path from config if not provided
            if ddl_file is None:
                ddl_file = self.config.get('schema_setup', {}).get('schema_sql_path', 'schema_databricks.sql')

            # Resolve any placeholders in the path
            ddl_file = self._resolve_path_placeholders(ddl_file)

            self.logger.info(f"📄 Reading DDL from: {ddl_file}")

            # Read DDL file
            with open(ddl_file, 'r') as f:
                ddl_content = f.read()

            # Replace placeholders
            ddl_content = self._replace_placeholders(ddl_content)

            # Split into statements
            statements = self._split_sql_statements(ddl_content)

            self.logger.info(f"📦 Executing {len(statements)} DDL statements...")

            # Execute each statement
            success_count = 0
            error_count = 0

            for i, statement in enumerate(statements, 1):
                try:
                    self._execute_sql(statement)
                    success_count += 1
                except Exception as stmt_error:
                    error_count += 1
                    error_msg = str(stmt_error)[:100]  # Truncate long errors
                    self.logger.error(f"  ❌ Statement {i} failed: {error_msg}")

            self.logger.info(f"✅ Deployed {success_count}/{len(statements)} DDL statements successfully")

            if error_count > 0:
                self.logger.warning(f"⚠️  {error_count} statements failed")

            return error_count == 0

        except FileNotFoundError:
            self.logger.error(f"❌ DDL file not found: {ddl_file}")
            return False
        except Exception as e:
            self.logger.error(f"❌ Failed to deploy tables: {str(e)}")
            return False

    def seed_reference_data(self, seed_file: str = None) -> bool:
        """
        Seed reference tables with initial data

        Uses MERGE statements from the seed file, or falls back to
        inline data if no seed file is provided.

        Args:
            seed_file: Path to SQL file with MERGE statements

        Returns:
            Success status
        """
        try:
            # Get seed file path from config if not provided
            if seed_file is None:
                seed_file = self.config.get('schema_setup', {}).get('seed_data_path')

            # Resolve any placeholders in the path
            if seed_file:
                seed_file = self._resolve_path_placeholders(seed_file)

            if seed_file:
                self.logger.info(f"📄 Loading seed data from: {seed_file}")
                return self._seed_from_file(seed_file)
            else:
                self.logger.info("📄 Seeding reference data inline...")
                return self._seed_inline()

        except Exception as e:
            self.logger.error(f"❌ Failed to seed reference data: {str(e)}")
            return False

    def _seed_from_file(self, seed_file: str) -> bool:
        """Seed data from SQL file"""
        try:
            with open(seed_file, 'r') as f:
                seed_content = f.read()

            # Replace placeholders
            seed_content = self._replace_placeholders(seed_content)

            # Split and execute statements
            statements = self._split_sql_statements(seed_content)

            success_count = 0
            for stmt in statements:
                try:
                    self._execute_sql(stmt)
                    success_count += 1
                except Exception as e:
                    self.logger.warning(f"  ⚠️  Seed statement failed: {str(e)[:80]}")

            self.logger.info(f"✅ Executed {success_count}/{len(statements)} seed statements")
            return True

        except FileNotFoundError:
            self.logger.warning(f"⚠️  Seed file not found: {seed_file}, using inline seeding")
            return self._seed_inline()

    def _seed_inline(self) -> bool:
        """Seed reference data using inline SQL"""
        # Set context
        self._execute_sql(f"USE CATALOG {self.catalog_name}")
        self._execute_sql(f"USE SCHEMA {self.schemas.get('use_cases', 'use_cases')}")

        # Seed priority levels
        self._seed_priority_levels()

        # Seed status types
        self._seed_status_types()

        # Seed complexity levels
        self._seed_complexity_levels()

        self.logger.info("✅ Reference data seeded successfully")
        return True

    def _seed_priority_levels(self):
        """Seed priority levels reference table"""
        try:
            self._execute_sql("""
                MERGE INTO ref_priority_levels AS target
                USING (
                    SELECT 'CRITICAL' AS priority_code, 'Critical' AS priority_name, 1 AS priority_order, 7 AS sla_days, TRUE AS is_active, '#FF0000' AS display_color, 'Immediate attention required' AS description
                    UNION ALL SELECT 'HIGH', 'High', 2, 14, TRUE, '#FFA500', 'High priority items'
                    UNION ALL SELECT 'MEDIUM', 'Medium', 3, 30, TRUE, '#FFFF00', 'Medium priority items'
                    UNION ALL SELECT 'LOW', 'Low', 4, 60, TRUE, '#00FF00', 'Low priority items'
                ) AS source
                ON target.priority_code = source.priority_code
                WHEN MATCHED THEN UPDATE SET *
                WHEN NOT MATCHED THEN INSERT *
            """)
            self.logger.info("  ✅ Priority levels seeded")
        except Exception as e:
            self.logger.warning(f"  ⚠️  Priority levels: {str(e)[:50]}")

    def _seed_status_types(self):
        """Seed status types reference table"""
        try:
            self._execute_sql("""
                MERGE INTO ref_status_types AS target
                USING (
                    SELECT 'DRAFT' AS status_code, 'Draft' AS status_name, 'WORKING' AS status_category, '["SUBMITTED"]' AS next_statuses, FALSE AS requires_approval, FALSE AS is_terminal, TRUE AS is_active, 1 AS sort_order, '#808080' AS display_color, 'Initial draft' AS description
                    UNION ALL SELECT 'SUBMITTED', 'Submitted', 'WORKING', '["IN_REVIEW","DRAFT"]', FALSE, FALSE, TRUE, 2, '#0000FF', 'Submitted for review'
                    UNION ALL SELECT 'IN_REVIEW', 'In Review', 'WORKING', '["APPROVED","DRAFT","CANCELLED"]', TRUE, FALSE, TRUE, 3, '#FFA500', 'Under review'
                    UNION ALL SELECT 'APPROVED', 'Approved', 'APPROVED', '["IN_DEVELOPMENT"]', TRUE, FALSE, TRUE, 4, '#00FF00', 'Approved'
                    UNION ALL SELECT 'IN_DEVELOPMENT', 'In Development', 'WORKING', '["TESTING"]', FALSE, FALSE, TRUE, 5, '#4169E1', 'Development in progress'
                    UNION ALL SELECT 'TESTING', 'Testing', 'WORKING', '["PRODUCTION","IN_DEVELOPMENT"]', FALSE, FALSE, TRUE, 6, '#9370DB', 'Testing phase'
                    UNION ALL SELECT 'PRODUCTION', 'Production', 'COMPLETED', '["ON_HOLD"]', FALSE, TRUE, TRUE, 7, '#008000', 'In production'
                    UNION ALL SELECT 'ON_HOLD', 'On Hold', 'PAUSED', '["IN_DEVELOPMENT","CANCELLED"]', FALSE, FALSE, TRUE, 8, '#FFD700', 'On hold'
                    UNION ALL SELECT 'CANCELLED', 'Cancelled', 'CANCELLED', '[]', FALSE, TRUE, TRUE, 9, '#FF0000', 'Cancelled'
                ) AS source
                ON target.status_code = source.status_code
                WHEN MATCHED THEN UPDATE SET *
                WHEN NOT MATCHED THEN INSERT *
            """)
            self.logger.info("  ✅ Status types seeded")
        except Exception as e:
            self.logger.warning(f"  ⚠️  Status types: {str(e)[:50]}")

    def _seed_complexity_levels(self):
        """Seed complexity levels reference table"""
        try:
            self._execute_sql("""
                MERGE INTO ref_complexity_levels AS target
                USING (
                    SELECT 'SIMPLE' AS complexity_code, 'Simple' AS complexity_name, 1 AS complexity_order, 1.0 AS effort_multiplier, 'Straightforward implementation' AS description, TRUE AS is_active
                    UNION ALL SELECT 'MODERATE', 'Moderate', 2, 1.5, 'Moderate complexity', TRUE
                    UNION ALL SELECT 'COMPLEX', 'Complex', 3, 2.0, 'High complexity', TRUE
                    UNION ALL SELECT 'VERY_COMPLEX', 'Very Complex', 4, 3.0, 'Very high complexity', TRUE
                ) AS source
                ON target.complexity_code = source.complexity_code
                WHEN MATCHED THEN UPDATE SET *
                WHEN NOT MATCHED THEN INSERT *
            """)
            self.logger.info("  ✅ Complexity levels seeded")
        except Exception as e:
            self.logger.warning(f"  ⚠️  Complexity levels: {str(e)[:50]}")

    def verify_deployment(self) -> Dict[str, bool]:
        """
        Verify that all schema components were deployed successfully

        Returns:
            Dictionary with verification results for each component
        """
        results = {
            'catalog_exists': False,
            'schemas_exist': False,
            'volumes_exist': False,
            'tables_exist': False,
            'reference_data_loaded': False
        }

        try:
            # Check catalog
            catalogs = self._execute_sql("SHOW CATALOGS").collect()
            catalog_names = [row[0] for row in catalogs]
            results['catalog_exists'] = self.catalog_name in catalog_names

            if results['catalog_exists']:
                self._execute_sql(f"USE CATALOG {self.catalog_name}")

                # Check schemas
                schemas = self._execute_sql("SHOW SCHEMAS").collect()
                schema_names = [row[0] for row in schemas]
                expected_schemas = set(self.schemas.values())
                results['schemas_exist'] = expected_schemas.issubset(set(schema_names))

                # Check tables (in use_cases schema)
                schema_name = self.schemas.get('use_cases', 'use_cases')
                self._execute_sql(f"USE SCHEMA {schema_name}")
                tables = self._execute_sql("SHOW TABLES").collect()
                results['tables_exist'] = len(tables) > 0

                # Check reference data
                if results['tables_exist']:
                    try:
                        count_result = self._execute_sql("SELECT COUNT(*) FROM ref_priority_levels").collect()
                        results['reference_data_loaded'] = count_result[0][0] > 0
                    except:
                        results['reference_data_loaded'] = False

                # Check volumes
                try:
                    volumes = self._execute_sql("SHOW VOLUMES").collect()
                    results['volumes_exist'] = len(volumes) > 0
                except:
                    results['volumes_exist'] = False

            return results

        except Exception as e:
            self.logger.error(f"Verification failed: {str(e)}")
            return results

    def full_deployment(self, drop_existing: bool = False, ddl_file: str = None) -> bool:
        """
        Execute full schema deployment

        Args:
            drop_existing: Whether to drop existing catalog (DANGEROUS!)
            ddl_file: Path to DDL file (uses config if not provided)

        Returns:
            Success status
        """
        self.logger.info("=" * 80)
        self.logger.info("STARTING NiData SCHEMA DEPLOYMENT")
        self.logger.info(f"Environment: {self.environment}")
        self.logger.info(f"Catalog: {self.catalog_name}")
        self.logger.info("=" * 80)

        steps = [
            ("Creating catalog", lambda: self.create_catalog(drop_existing)),
            ("Creating schemas", self.create_schemas),
            ("Creating volumes", self.create_volumes),
            ("Deploying tables", lambda: self.deploy_tables(ddl_file)),
            ("Seeding reference data", self.seed_reference_data)
        ]

        for step_name, step_func in steps:
            self.logger.info("")
            self.logger.info("=" * 80)
            self.logger.info(step_name.upper())
            self.logger.info("=" * 80)

            if not step_func():
                self.logger.error(f"❌ Deployment failed at: {step_name}")
                return False

        # Verify deployment
        self.logger.info("")
        self.logger.info("=" * 80)
        self.logger.info("VERIFYING DEPLOYMENT")
        self.logger.info("=" * 80)

        results = self.verify_deployment()

        for check, status in results.items():
            icon = "✅" if status else "❌"
            self.logger.info(f"  {icon} {check}: {status}")

        all_verified = all(results.values())

        if all_verified:
            self.logger.info("")
            self.logger.info("=" * 80)
            self.logger.info("✅ SCHEMA DEPLOYMENT SUCCESSFUL!")
            self.logger.info("=" * 80)
        else:
            self.logger.warning("")
            self.logger.warning("=" * 80)
            self.logger.warning("⚠️  DEPLOYMENT COMPLETED WITH WARNINGS")
            self.logger.warning("=" * 80)

        return all_verified


# Convenience function for notebook usage
def deploy_nidata_schema(
    config_path: str = None,
    environment: str = "dev",
    drop_existing: bool = False,
    ddl_file: str = None
) -> bool:
    """
    Deploy NiData schema to Databricks Unity Catalog

    Convenience function for use in Databricks notebooks.

    Args:
        config_path: Path to configuration file
        environment: Environment (dev, prod, staging)
        drop_existing: Whether to drop existing catalog
        ddl_file: Path to DDL file

    Returns:
        Success status

    Example usage in notebook:
        from schema_setup_databricks import deploy_nidata_schema

        success = deploy_nidata_schema(
            environment="dev",
            ddl_file="/Workspace/Users/you@example.com/NiData/databricks/sql/schema_databricks.sql"
        )
    """
    setup = DatabricksSchemaSetup(config_path=config_path, environment=environment)
    return setup.full_deployment(drop_existing=drop_existing, ddl_file=ddl_file)


if __name__ == "__main__":
    # This block runs when executed as a script
    import argparse

    parser = argparse.ArgumentParser(description='NiData Databricks Schema Setup')
    parser.add_argument('--config', help='Path to configuration file')
    parser.add_argument('--environment', default='dev', choices=['dev', 'staging', 'prod'])
    parser.add_argument('--ddl-file', help='Path to DDL SQL file')
    parser.add_argument('--drop-existing', action='store_true')
    parser.add_argument('--verify-only', action='store_true')

    args = parser.parse_args()

    setup = DatabricksSchemaSetup(config_path=args.config, environment=args.environment)

    if args.verify_only:
        results = setup.verify_deployment()
        print("\nVerification Results:")
        for check, status in results.items():
            icon = "✅" if status else "❌"
            print(f"  {icon} {check}: {status}")
    else:
        success = setup.full_deployment(
            drop_existing=args.drop_existing,
            ddl_file=args.ddl_file
        )
        exit(0 if success else 1)
