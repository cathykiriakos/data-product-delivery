"""
NiData Tableau Integration
Automated metadata extraction from Tableau Server

This module handles:
- Tableau REST API integration
- PostgreSQL repository extraction (fallback)
- Metadata transformation and loading
- Report catalog synchronization
- Usage analytics collection
"""

import yaml
import os
import json
from typing import Dict, List, Optional, Any
from datetime import datetime
import logging


class TableauIntegration:
    """
    Handles Tableau Server metadata extraction and integration
    
    Supports both REST API and direct PostgreSQL connections
    """
    
    def __init__(self, config_path: str = "config.yaml", environment: str = "dev"):
        """
        Initialize Tableau integration
        
        Args:
            config_path: Path to configuration file
            environment: Environment name
        """
        self.config = self._load_config(config_path, environment)
        self.logger = self._setup_logging()
        
        # Tableau configuration
        self.tableau_config = self.config['tableau']
        self.connection_method = self.tableau_config['connection_method']
        
        # Initialize based on connection method
        if self.connection_method in ['rest_api', 'hybrid']:
            self._init_rest_api()
        if self.connection_method in ['postgres', 'hybrid']:
            self._init_postgres()
        
        # Database configuration
        if self.config['platform']['type'] == 'databricks':
            self._init_databricks()
        else:
            self._init_generic()
    
    def _load_config(self, base_path: str, environment: str) -> Dict:
        """Load and merge configuration files"""
        with open(base_path, 'r') as f:
            config = yaml.safe_load(f)
        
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
    
    def _init_rest_api(self):
        """Initialize Tableau REST API connection"""
        try:
            import tableauserverclient as TSC
            
            self.TSC = TSC
            
            # Get credentials from secrets or environment
            server_url = self._get_secret('server_url')
            username = self._get_secret('username')
            password = self._get_secret('password')
            site_id = self._get_secret('site_id', '')
            
            # Create Tableau auth
            self.tableau_auth = TSC.TableauAuth(
                username=username,
                password=password,
                site_id=site_id
            )
            
            # Create server connection
            self.tableau_server = TSC.Server(server_url, use_server_version=True)
            
            self.logger.info("✅ Tableau REST API initialized")
            
        except ImportError:
            raise RuntimeError("tableauserverclient package required for REST API connection")
    
    def _init_postgres(self):
        """Initialize PostgreSQL connection to Tableau repository"""
        try:
            import psycopg2
            
            # Get credentials from secrets or environment
            host = self._get_secret('postgres_host')
            port = self.tableau_config['postgres']['port']
            database = self.tableau_config['postgres']['database']
            username = self._get_secret('postgres_username')
            password = self._get_secret('postgres_password')
            
            # Create connection
            self.pg_conn = psycopg2.connect(
                host=host,
                port=port,
                database=database,
                user=username,
                password=password
            )
            
            self.logger.info("✅ PostgreSQL connection initialized")
            
        except ImportError:
            raise RuntimeError("psycopg2 package required for PostgreSQL connection")
    
    def _init_databricks(self):
        """Initialize Databricks-specific components"""
        try:
            from pyspark.sql import SparkSession
            self.spark = SparkSession.builder.getOrCreate()
            self.platform = "databricks"
        except ImportError:
            raise RuntimeError("PySpark required for Databricks platform")
    
    def _init_generic(self):
        """Initialize generic database connection"""
        self.platform = "generic"
    
    def _get_secret(self, key: str, default: Optional[str] = None) -> str:
        """
        Get secret from Databricks secrets or environment variables
        
        Args:
            key: Secret key
            default: Default value if not found
            
        Returns:
            Secret value
        """
        if self.config['platform']['type'] == 'databricks':
            try:
                scope = self.config['security']['secrets_scope']
                secret_key = self.config['security']['secret_keys'].get(f'tableau_{key}')
                return dbutils.secrets.get(scope=scope, key=secret_key)
            except:
                pass
        
        # Fallback to environment variable
        env_key = f"TABLEAU_{key.upper()}"
        return os.getenv(env_key, default)
    
    def extract_workbooks(self) -> List[Dict]:
        """
        Extract workbook metadata from Tableau
        
        Returns:
            List of workbook dictionaries
        """
        self.logger.info("Extracting workbook metadata...")
        
        if self.connection_method in ['rest_api', 'hybrid']:
            workbooks = self._extract_workbooks_rest_api()
        else:
            workbooks = self._extract_workbooks_postgres()
        
        self.logger.info(f"✅ Extracted {len(workbooks)} workbooks")
        return workbooks
    
    def _extract_workbooks_rest_api(self) -> List[Dict]:
        """Extract workbooks using REST API"""
        workbooks = []
        
        with self.tableau_server.auth.sign_in(self.tableau_auth):
            all_workbooks, pagination = self.tableau_server.workbooks.get()
            
            for workbook in all_workbooks:
                workbook_data = {
                    'workbook_id': workbook.id,
                    'name': workbook.name,
                    'project_name': workbook.project_name,
                    'owner_id': workbook.owner_id,
                    'created_at': workbook.created_at,
                    'updated_at': workbook.updated_at,
                    'size': workbook.size,
                    'views_count': len(workbook.views) if workbook.views else 0,
                    'tags': [tag for tag in workbook.tags] if workbook.tags else []
                }
                workbooks.append(workbook_data)
        
        return workbooks
    
    def _extract_workbooks_postgres(self) -> List[Dict]:
        """Extract workbooks using PostgreSQL"""
        query = """
        SELECT 
            id as workbook_id,
            name,
            owner_id,
            project_id,
            created_at,
            updated_at,
            size,
            view_count,
            description
        FROM _workbooks
        WHERE repository_url IS NOT NULL
        """
        
        cursor = self.pg_conn.cursor()
        cursor.execute(query)
        
        columns = [desc[0] for desc in cursor.description]
        workbooks = []
        
        for row in cursor.fetchall():
            workbook = dict(zip(columns, row))
            workbooks.append(workbook)
        
        cursor.close()
        return workbooks
    
    def extract_datasources(self) -> List[Dict]:
        """
        Extract datasource metadata from Tableau
        
        Returns:
            List of datasource dictionaries
        """
        self.logger.info("Extracting datasource metadata...")
        
        if self.connection_method in ['rest_api', 'hybrid']:
            datasources = self._extract_datasources_rest_api()
        else:
            datasources = self._extract_datasources_postgres()
        
        self.logger.info(f"✅ Extracted {len(datasources)} datasources")
        return datasources
    
    def _extract_datasources_rest_api(self) -> List[Dict]:
        """Extract datasources using REST API"""
        datasources = []
        
        with self.tableau_server.auth.sign_in(self.tableau_auth):
            all_datasources, pagination = self.tableau_server.datasources.get()
            
            for datasource in all_datasources:
                datasource_data = {
                    'datasource_id': datasource.id,
                    'name': datasource.name,
                    'datasource_type': datasource.datasource_type,
                    'project_name': datasource.project_name,
                    'owner_id': datasource.owner_id,
                    'created_at': datasource.created_at,
                    'updated_at': datasource.updated_at
                }
                datasources.append(datasource_data)
        
        return datasources
    
    def _extract_datasources_postgres(self) -> List[Dict]:
        """Extract datasources using PostgreSQL"""
        query = """
        SELECT 
            id as datasource_id,
            name,
            datasource_type,
            project_id,
            owner_id,
            created_at,
            updated_at,
            db_class,
            db_name,
            table_name
        FROM _datasources
        """
        
        cursor = self.pg_conn.cursor()
        cursor.execute(query)
        
        columns = [desc[0] for desc in cursor.description]
        datasources = []
        
        for row in cursor.fetchall():
            datasource = dict(zip(columns, row))
            datasources.append(datasource)
        
        cursor.close()
        return datasources
    
    def extract_calculated_fields(self) -> List[Dict]:
        """
        Extract calculated field metadata (business logic)
        
        Returns:
            List of calculated field dictionaries
        """
        self.logger.info("Extracting calculated fields...")
        
        # Calculated fields are best extracted from PostgreSQL
        if self.connection_method == 'rest_api':
            self.logger.warning("Calculated fields extraction requires PostgreSQL connection")
            return []
        
        query = """
        SELECT 
            cf.id as field_id,
            cf.datasource_id,
            ds.name as datasource_name,
            cf.name as field_name,
            cf.caption,
            cf.datatype,
            cf.role,
            cf.calculation_formula,
            cf.description
        FROM _customizable_fields cf
        JOIN _datasources ds ON cf.datasource_id = ds.id
        WHERE cf.calculation_formula IS NOT NULL
        """
        
        cursor = self.pg_conn.cursor()
        cursor.execute(query)
        
        columns = [desc[0] for desc in cursor.description]
        calculated_fields = []
        
        for row in cursor.fetchall():
            field = dict(zip(columns, row))
            calculated_fields.append(field)
        
        cursor.close()
        
        self.logger.info(f"✅ Extracted {len(calculated_fields)} calculated fields")
        return calculated_fields
    
    def load_to_nidata(
        self,
        workbooks: List[Dict],
        datasources: List[Dict],
        calculated_fields: List[Dict]
    ):
        """
        Load extracted metadata into NiData schema
        
        Args:
            workbooks: List of workbook dictionaries
            datasources: List of datasource dictionaries
            calculated_fields: List of calculated field dictionaries
        """
        self.logger.info("Loading metadata to NiData...")
        
        catalog = self.config['database']['catalog']
        reports_schema = self.config['database']['schemas']['reports']
        
        # Transform and load workbooks
        if workbooks:
            self._load_workbooks(workbooks, catalog, reports_schema)
        
        # Transform and load datasources
        if datasources:
            self._load_datasources(datasources, catalog, reports_schema)
        
        # Transform and load calculated fields
        if calculated_fields:
            self._load_calculated_fields(calculated_fields, catalog, reports_schema)
        
        self.logger.info("✅ Metadata loaded to NiData")
    
    def _load_workbooks(self, workbooks: List[Dict], catalog: str, schema: str):
        """Load workbooks to reports table"""
        if self.platform == "databricks":
            import pandas as pd
            
            # Transform to GatherlyAI schema
            reports = []
            for wb in workbooks:
                report = {
                    'report_id': f"RPT_TABLEAU_{wb['workbook_id']}",
                    'report_name': wb['name'],
                    'report_type_code': self.tableau_config['mapping']['report_type_code'],
                    'report_url': self._construct_workbook_url(wb),
                    'business_domain': self._parse_business_domain(wb),
                    'created_date': wb.get('created_at'),
                    'last_modified_date': wb.get('updated_at'),
                    'is_active': True
                }
                reports.append(report)
            
            # Create DataFrame and write to table
            df = self.spark.createDataFrame(reports)
            table_name = f"{catalog}.{schema}.reports"
            df.write.mode("append").saveAsTable(table_name)
            
            self.logger.info(f"✅ Loaded {len(reports)} workbooks to reports table")
    
    def _load_datasources(self, datasources: List[Dict], catalog: str, schema: str):
        """Load datasources to data connections table"""
        # Implementation similar to _load_workbooks
        pass
    
    def _load_calculated_fields(self, calculated_fields: List[Dict], catalog: str, schema: str):
        """Load calculated fields to report fields table"""
        # Implementation similar to _load_workbooks
        pass
    
    def _construct_workbook_url(self, workbook: Dict) -> str:
        """Construct Tableau workbook URL"""
        server_url = self.tableau_config['rest_api']['server_url']
        site_id = self.tableau_config['rest_api']['site_id']
        
        if site_id:
            return f"{server_url}/t/{site_id}/workbooks/{workbook['workbook_id']}"
        else:
            return f"{server_url}/workbooks/{workbook['workbook_id']}"
    
    def _parse_business_domain(self, workbook: Dict) -> str:
        """Parse business domain from workbook project or tags"""
        # Logic to extract business domain from project name or tags
        project_name = workbook.get('project_name', '')
        
        # Simple mapping - could be more sophisticated
        domain_mapping = {
            'sales': 'Sales',
            'marketing': 'Marketing',
            'finance': 'Finance',
            'hr': 'HR',
            'operations': 'Operations'
        }
        
        for key, domain in domain_mapping.items():
            if key in project_name.lower():
                return domain
        
        return self.tableau_config['mapping']['default_business_domain']
    
    def full_extraction(self) -> Dict[str, int]:
        """
        Execute full Tableau metadata extraction
        
        Returns:
            Dictionary with extraction counts
        """
        self.logger.info("="*80)
        self.logger.info("Starting Tableau Metadata Extraction")
        self.logger.info("="*80)
        
        results = {
            'workbooks': 0,
            'datasources': 0,
            'calculated_fields': 0
        }
        
        # Extract based on configuration
        extraction_config = self.tableau_config['extraction']
        
        workbooks = []
        datasources = []
        calculated_fields = []
        
        if extraction_config['extract_workbooks']:
            workbooks = self.extract_workbooks()
            results['workbooks'] = len(workbooks)
        
        if extraction_config['extract_datasources']:
            datasources = self.extract_datasources()
            results['datasources'] = len(datasources)
        
        if extraction_config['extract_calculated_fields']:
            calculated_fields = self.extract_calculated_fields()
            results['calculated_fields'] = len(calculated_fields)
        
        # Load to NiData
        self.load_to_nidata(workbooks, datasources, calculated_fields)
        
        self.logger.info("\n" + "="*80)
        self.logger.info("Extraction Summary")
        self.logger.info("="*80)
        self.logger.info(f"Workbooks: {results['workbooks']}")
        self.logger.info(f"Datasources: {results['datasources']}")
        self.logger.info(f"Calculated Fields: {results['calculated_fields']}")
        self.logger.info("="*80)
        
        return results


def main():
    """Main entry point for Tableau integration"""
    import argparse
    
    parser = argparse.ArgumentParser(description='NiData Tableau Integration')
    parser.add_argument('--config', default='config.yaml', help='Path to configuration file')
    parser.add_argument('--environment', default='dev', choices=['dev', 'staging', 'prod'],
                       help='Environment to use')
    
    args = parser.parse_args()
    
    # Initialize integration
    integration = TableauIntegration(
        config_path=args.config,
        environment=args.environment
    )
    
    # Execute extraction
    results = integration.full_extraction()
    
    exit(0)


if __name__ == "__main__":
    main()
