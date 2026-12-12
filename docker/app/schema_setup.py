"""
NiData Schema Setup
Automated Unity Catalog schema deployment with configuration management

This module handles:
- Catalog and schema creation
- Table structure deployment
- Reference data seeding
- Volume creation
- View and function deployment
"""

import yaml
import os
from typing import Dict, List, Optional
from datetime import datetime
import logging


class SchemaSetup:
    """
    Handles Unity Catalog schema deployment for NiData
    
    Supports both Databricks and platform-agnostic deployments
    """
    
    def __init__(self, config_path: str = "config.yaml", environment: str = "dev"):
        """
        Initialize schema setup
        
        Args:
            config_path: Path to base configuration file
            environment: Environment name (dev, prod, staging)
        """
        self.config = self._load_config(config_path, environment)
        self.logger = self._setup_logging()
        
        # Platform-specific initialization
        if self.config['platform']['type'] == 'databricks':
            self._init_databricks()
        else:
            self._init_generic()
    
    def _load_config(self, base_path: str, environment: str) -> Dict:
        """Load and merge configuration files"""
        # Load base config
        with open(base_path, 'r') as f:
            config = yaml.safe_load(f)
        
        # Load environment config if exists
        env_config_path = base_path.replace('.yaml', f'.{environment}.yaml')
        if os.path.exists(env_config_path):
            with open(env_config_path, 'r') as f:
                env_config = yaml.safe_load(f)
                config = self._deep_merge(config, env_config)
        
        return config
    
    def _deep_merge(self, base: Dict, override: Dict) -> Dict:
        """Deep merge two dictionaries"""
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result
    
    def _setup_logging(self) -> logging.Logger:
        """Setup logging configuration"""
        log_level = getattr(logging, self.config['logging']['level'])
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        
        logging.basicConfig(level=log_level, format=log_format)
        return logging.getLogger(__name__)
    
    def _init_databricks(self):
        """Initialize Databricks-specific components"""
        try:
            from pyspark.sql import SparkSession
            self.spark = SparkSession.builder.getOrCreate()
            self.platform = "databricks"
            self.logger.info("Databricks platform initialized")
        except ImportError:
            raise RuntimeError("Databricks environment required but PySpark not available")
    
    def _init_generic(self):
        """Initialize generic database connection"""
        self.platform = "generic"
        self.logger.info("Generic platform initialized - database connection required")
    
    def create_catalog(self, drop_existing: bool = False) -> bool:
        """
        Create Unity Catalog
        
        Args:
            drop_existing: Whether to drop existing catalog before creation
            
        Returns:
            Success status
        """
        catalog_name = self.config['database']['catalog']
        
        try:
            if drop_existing:
                self.logger.warning(f"Dropping catalog: {catalog_name}")
                self._execute_sql(f"DROP CATALOG IF EXISTS {catalog_name} CASCADE")
            
            self.logger.info(f"Creating catalog: {catalog_name}")
            sql = f"""
            CREATE CATALOG IF NOT EXISTS {catalog_name}
            COMMENT 'NiData platform for data ingestion use case management and AI-powered automation'
            """
            self._execute_sql(sql)
            
            self.logger.info(f"✅ Catalog created: {catalog_name}")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Failed to create catalog: {str(e)}")
            return False
    
    def create_schemas(self) -> bool:
        """Create all schemas defined in configuration"""
        catalog_name = self.config['database']['catalog']
        schemas = self.config['database']['schemas']
        
        try:
            self._execute_sql(f"USE CATALOG {catalog_name}")
            
            for schema_key, schema_name in schemas.items():
                comment = f"Schema for {schema_key.replace('_', ' ')}"
                sql = f"""
                CREATE SCHEMA IF NOT EXISTS {schema_name}
                COMMENT '{comment}'
                """
                self._execute_sql(sql)
                self.logger.info(f"✅ Schema created: {schema_name}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Failed to create schemas: {str(e)}")
            return False
    
    def create_volumes(self) -> bool:
        """Create Unity Catalog volumes for file storage"""
        if self.platform != "databricks":
            self.logger.info("Volumes skipped - Databricks-only feature")
            return True
        
        catalog_name = self.config['database']['catalog']
        schema_name = self.config['database']['schemas']['use_cases']
        volumes = self.config['database']['volumes']
        
        try:
            self._execute_sql(f"USE CATALOG {catalog_name}")
            self._execute_sql(f"USE SCHEMA {schema_name}")
            
            for volume_key, volume_name in volumes.items():
                comment = f"Storage for {volume_key.replace('_', ' ')}"
                sql = f"""
                CREATE VOLUME IF NOT EXISTS {volume_name}
                COMMENT '{comment}'
                """
                self._execute_sql(sql)
                self.logger.info(f"✅ Volume created: {volume_name}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Failed to create volumes: {str(e)}")
            return False
    
    def deploy_tables(self, ddl_file: str = "schema.sql") -> bool:
        """
        Deploy table structures from DDL file
        
        Args:
            ddl_file: Path to SQL file containing table definitions
            
        Returns:
            Success status
        """
        try:
            # Read DDL file
            with open(ddl_file, 'r') as f:
                ddl_content = f.read()
            
            # Replace configuration placeholders
            ddl_content = self._replace_placeholders(ddl_content)
            
            # Split into individual statements
            statements = self._split_sql_statements(ddl_content)
            
            # Execute each statement
            for i, statement in enumerate(statements, 1):
                if statement.strip():
                    self.logger.debug(f"Executing statement {i}/{len(statements)}")
                    self._execute_sql(statement)
            
            self.logger.info(f"✅ Deployed {len(statements)} DDL statements")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Failed to deploy tables: {str(e)}")
            return False
    
    def seed_reference_data(self) -> bool:
        """Seed reference tables with initial data"""
        catalog_name = self.config['database']['catalog']
        schema_name = self.config['database']['schemas']['use_cases']
        
        try:
            self._execute_sql(f"USE CATALOG {catalog_name}")
            self._execute_sql(f"USE SCHEMA {schema_name}")
            
            # Seed priority levels
            self._seed_priority_levels()
            
            # Seed status types
            self._seed_status_types()
            
            # Seed use case types
            self._seed_use_case_types()
            
            # Seed other reference data
            self._seed_other_reference_data()
            
            self.logger.info("✅ Reference data seeded successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Failed to seed reference data: {str(e)}")
            return False
    
    def _seed_priority_levels(self):
        """Seed priority levels reference table"""
        priorities = [
            ("CRITICAL", "Critical", 1, 7, True, "#FF0000", "Immediate attention required"),
            ("HIGH", "High", 2, 14, True, "#FFA500", "High priority items"),
            ("MEDIUM", "Medium", 3, 30, True, "#FFFF00", "Medium priority items"),
            ("LOW", "Low", 4, 60, True, "#00FF00", "Low priority items")
        ]
        
        for priority in priorities:
            sql = f"""
            INSERT INTO ref_priority_levels 
            (priority_code, priority_name, priority_order, sla_days, is_active, display_color, description)
            VALUES {priority}
            """
            try:
                self._execute_sql(sql)
            except:
                pass  # Already exists
    
    def _seed_status_types(self):
        """Seed status types reference table"""
        statuses = [
            ("DRAFT", "Draft", "WORKING", "['SUBMITTED']", False, False, True, 1, "#808080"),
            ("SUBMITTED", "Submitted", "WORKING", "['IN_REVIEW', 'DRAFT']", False, False, True, 2, "#0000FF"),
            ("IN_REVIEW", "In Review", "WORKING", "['APPROVED', 'DRAFT', 'CANCELLED']", True, False, True, 3, "#FFA500"),
            ("APPROVED", "Approved", "APPROVED", "['IN_DEVELOPMENT']", True, False, True, 4, "#00FF00"),
            ("IN_DEVELOPMENT", "In Development", "WORKING", "['TESTING']", False, False, True, 5, "#4169E1"),
            ("TESTING", "Testing", "WORKING", "['PRODUCTION', 'IN_DEVELOPMENT']", False, False, True, 6, "#9370DB"),
            ("PRODUCTION", "Production", "COMPLETED", "['ON_HOLD']", False, True, True, 7, "#008000"),
            ("ON_HOLD", "On Hold", "PAUSED", "['IN_DEVELOPMENT', 'CANCELLED']", False, False, True, 8, "#FFD700"),
            ("CANCELLED", "Cancelled", "CANCELLED", "[]", False, True, True, 9, "#FF0000")
        ]
        
        for status in statuses:
            code, name, category, next_statuses, requires_approval, is_terminal, is_active, sort_order, color = status
            sql = f"""
            INSERT INTO ref_status_types 
            (status_code, status_name, status_category, next_valid_statuses, 
             requires_approval, is_terminal, is_active, sort_order, display_color)
            VALUES ('{code}', '{name}', '{category}', {next_statuses}, 
                    {requires_approval}, {is_terminal}, {is_active}, {sort_order}, '{color}')
            """
            try:
                self._execute_sql(sql)
            except:
                pass  # Already exists
    
    def _seed_use_case_types(self):
        """Seed use case types reference table"""
        types = [
            ("NEW_INGESTION", "New Data Ingestion", "New source system integration", True),
            ("ENHANCEMENT", "Enhancement", "Modification to existing ingestion", True),
            ("MIGRATION", "Migration", "Data migration project", True),
            ("INTEGRATION", "Integration", "System integration project", True),
            ("REPLICATION", "Replication", "Data replication setup", True),
            ("STREAMING", "Streaming", "Real-time streaming ingestion", True),
            ("BATCH", "Batch", "Batch data load", True),
            ("CDC", "Change Data Capture", "CDC implementation", True)
        ]
        
        for uc_type in types:
            sql = f"""
            INSERT INTO ref_use_case_types 
            (type_code, type_name, type_description, is_active)
            VALUES {uc_type}
            """
            try:
                self._execute_sql(sql)
            except:
                pass  # Already exists
    
    def _seed_other_reference_data(self):
        """Seed other reference tables"""
        # Add more reference data seeding as needed
        pass
    
    def verify_deployment(self) -> Dict[str, bool]:
        """
        Verify that all schema components were deployed successfully
        
        Returns:
            Dictionary with verification results
        """
        catalog_name = self.config['database']['catalog']
        results = {
            'catalog_exists': False,
            'schemas_exist': False,
            'volumes_exist': False,
            'tables_exist': False,
            'reference_data_loaded': False
        }
        
        try:
            # Check catalog
            catalogs = self._execute_sql("SHOW CATALOGS")
            results['catalog_exists'] = any(catalog_name in str(row) for row in catalogs)
            
            if results['catalog_exists']:
                self._execute_sql(f"USE CATALOG {catalog_name}")
                
                # Check schemas
                schemas = self._execute_sql("SHOW SCHEMAS")
                expected_schemas = set(self.config['database']['schemas'].values())
                actual_schemas = {str(row).split('.')[1] for row in schemas if '.' in str(row)}
                results['schemas_exist'] = expected_schemas.issubset(actual_schemas)
                
                # Check tables (in use_cases schema)
                schema_name = self.config['database']['schemas']['use_cases']
                self._execute_sql(f"USE SCHEMA {schema_name}")
                tables = self._execute_sql("SHOW TABLES")
                results['tables_exist'] = len(list(tables)) > 0
                
                # Check reference data
                if results['tables_exist']:
                    priority_count = self._execute_sql("SELECT COUNT(*) FROM ref_priority_levels")
                    results['reference_data_loaded'] = list(priority_count)[0][0] > 0
            
            return results
            
        except Exception as e:
            self.logger.error(f"Verification failed: {str(e)}")
            return results
    
    def _replace_placeholders(self, sql: str) -> str:
        """Replace configuration placeholders in SQL"""
        replacements = {
            '{catalog}': self.config['database']['catalog'],
            '{use_cases_schema}': self.config['database']['schemas']['use_cases'],
            '{reports_schema}': self.config['database']['schemas']['reports'],
            '{orchestration_schema}': self.config['database']['schemas']['orchestration']
        }
        
        for placeholder, value in replacements.items():
            sql = sql.replace(placeholder, value)
        
        return sql
    
    def _split_sql_statements(self, sql: str) -> List[str]:
        """Split SQL file into individual statements"""
        # Remove comments
        lines = []
        for line in sql.split('\n'):
            if not line.strip().startswith('--'):
                lines.append(line)
        
        # Split by semicolon
        sql_clean = '\n'.join(lines)
        statements = [s.strip() for s in sql_clean.split(';') if s.strip()]
        
        return statements
    
    def _execute_sql(self, sql: str):
        """Execute SQL statement based on platform"""
        if self.platform == "databricks":
            return self.spark.sql(sql)
        else:
            raise NotImplementedError("Generic SQL execution not implemented")
    
    def full_deployment(self, drop_existing: bool = False, ddl_file: str = "schema.sql") -> bool:
        """
        Execute full schema deployment
        
        Args:
            drop_existing: Whether to drop existing catalog
            ddl_file: Path to DDL file
            
        Returns:
            Success status
        """
        self.logger.info("="*80)
        self.logger.info("Starting NiData Schema Deployment")
        self.logger.info("="*80)
        
        steps = [
            ("Creating catalog", lambda: self.create_catalog(drop_existing)),
            ("Creating schemas", self.create_schemas),
            ("Creating volumes", self.create_volumes),
            ("Deploying tables", lambda: self.deploy_tables(ddl_file)),
            ("Seeding reference data", self.seed_reference_data)
        ]
        
        for step_name, step_func in steps:
            self.logger.info(f"\n{'='*80}")
            self.logger.info(f"Step: {step_name}")
            self.logger.info(f"{'='*80}")
            
            if not step_func():
                self.logger.error(f"❌ Deployment failed at: {step_name}")
                return False
        
        # Verify deployment
        self.logger.info(f"\n{'='*80}")
        self.logger.info("Verifying deployment")
        self.logger.info(f"{'='*80}")
        
        results = self.verify_deployment()
        all_verified = all(results.values())
        
        if all_verified:
            self.logger.info("\n✅ Schema deployment completed successfully!")
        else:
            self.logger.warning(f"\n⚠️  Deployment completed with warnings: {results}")
        
        return all_verified


def main():
    """Main entry point for schema setup"""
    import argparse
    
    parser = argparse.ArgumentParser(description='NiData Schema Setup')
    parser.add_argument('--config', default='config.yaml', help='Path to configuration file')
    parser.add_argument('--environment', default='dev', choices=['dev', 'staging', 'prod'], 
                       help='Environment to deploy')
    parser.add_argument('--ddl-file', default='schema.sql', help='Path to DDL SQL file')
    parser.add_argument('--drop-existing', action='store_true', 
                       help='Drop existing catalog before deployment')
    parser.add_argument('--verify-only', action='store_true', 
                       help='Only verify existing deployment')
    
    args = parser.parse_args()
    
    # Initialize setup
    setup = SchemaSetup(config_path=args.config, environment=args.environment)
    
    if args.verify_only:
        results = setup.verify_deployment()
        print("\nVerification Results:")
        for check, status in results.items():
            status_icon = "✅" if status else "❌"
            print(f"{status_icon} {check}: {status}")
    else:
        success = setup.full_deployment(
            drop_existing=args.drop_existing,
            ddl_file=args.ddl_file
        )
        
        exit(0 if success else 1)


if __name__ == "__main__":
    main()
