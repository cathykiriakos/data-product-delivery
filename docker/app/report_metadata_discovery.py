"""
NiData Report Metadata Discovery Module
Integrates with Tableau, Power BI, and Unity Catalog to discover
report metadata for comprehensive source discovery.

This module enables:
- Tableau PostgreSQL Repository deep integration
- Power BI REST API metadata extraction (placeholder)
- Unity Catalog source_systems, source_tables, source_columns integration
- Report lineage discovery
- Cross-platform metadata correlation
"""

import os
import json
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import logging

logger = logging.getLogger(__name__)

# Import config manager
try:
    from intake_gate_config import get_config_manager, SourceDiscoveryConfig
    CONFIG_AVAILABLE = True
except ImportError:
    CONFIG_AVAILABLE = False


class MetadataSource(Enum):
    """Sources of metadata."""
    UNITY_CATALOG = "UNITY_CATALOG"
    TABLEAU = "TABLEAU"
    POWERBI = "POWERBI"
    MANUAL = "MANUAL"


@dataclass
class DiscoveredTable:
    """A discovered table from any metadata source."""
    source: MetadataSource
    catalog: Optional[str]
    schema: str
    table_name: str
    table_type: str  # TABLE, VIEW, EXTERNAL
    columns: List[Dict[str, Any]]
    primary_keys: List[str]
    foreign_keys: List[Dict[str, Any]]
    description: Optional[str]
    row_count: Optional[int]
    last_modified: Optional[datetime]
    discovered_from: str  # Specific source (e.g., "Tableau: Sales Dashboard")
    confidence: float  # 0-1 confidence in the discovery


@dataclass
class DiscoveredReport:
    """A discovered report from BI tools."""
    source: MetadataSource
    report_id: str
    report_name: str
    report_type: str  # WORKBOOK, DASHBOARD, REPORT
    project_or_workspace: str
    owner: Optional[str]
    datasources: List[str]
    tables_used: List[str]
    calculated_fields: List[Dict[str, Any]]
    url: Optional[str]
    last_modified: Optional[datetime]
    usage_count: Optional[int]


@dataclass
class DiscoveredLineage:
    """Discovered lineage relationship."""
    source_type: str  # TABLE, COLUMN, REPORT
    source_name: str
    target_type: str
    target_name: str
    relationship_type: str  # DIRECT, DERIVED, AGGREGATED
    transformation: Optional[str]
    confidence: float


class UnityCAtalogDiscovery:
    """
    Discovers metadata from Unity Catalog tables:
    - source_systems
    - source_tables
    - source_columns
    - report_catalog
    - report_lineage
    """

    def __init__(self, spark=None, catalog: str = "nidata", schema: str = "use_cases"):
        """
        Initialize Unity Catalog discovery.

        Args:
            spark: SparkSession (optional, will create if not provided)
            catalog: Unity Catalog name
            schema: Schema name
        """
        self.spark = spark
        self.catalog = catalog
        self.schema = schema

        if self.spark is None:
            self._init_spark()

    def _init_spark(self):
        """Initialize Spark session."""
        try:
            from pyspark.sql import SparkSession
            self.spark = SparkSession.builder.getOrCreate()
        except ImportError:
            logger.warning("PySpark not available")
            self.spark = None

    def discover_source_systems(self) -> List[Dict[str, Any]]:
        """
        Query source_systems table for existing source definitions.

        Returns:
            List of source system records
        """
        if not self.spark:
            return []

        try:
            query = f"""
                SELECT
                    system_id,
                    system_name,
                    system_type,
                    connection_type,
                    host_name,
                    port_number,
                    database_name,
                    schema_name,
                    description,
                    is_active,
                    created_at,
                    updated_at
                FROM {self.catalog}.{self.schema}.source_systems
                WHERE is_active = TRUE
            """

            df = self.spark.sql(query)
            return df.toPandas().to_dict('records')

        except Exception as e:
            logger.error(f"Error querying source_systems: {e}")
            return []

    def discover_source_tables(self, system_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Query source_tables for table definitions.

        Args:
            system_id: Optional filter by system

        Returns:
            List of table records
        """
        if not self.spark:
            return []

        try:
            where_clause = f"WHERE system_id = '{system_id}'" if system_id else ""

            query = f"""
                SELECT
                    table_id,
                    system_id,
                    table_name,
                    schema_name,
                    table_type,
                    description,
                    primary_key_columns,
                    estimated_row_count,
                    last_analyzed_at,
                    is_active
                FROM {self.catalog}.{self.schema}.source_tables
                {where_clause}
            """

            df = self.spark.sql(query)
            return df.toPandas().to_dict('records')

        except Exception as e:
            logger.error(f"Error querying source_tables: {e}")
            return []

    def discover_source_columns(self, table_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Query source_columns for column definitions.

        Args:
            table_id: Optional filter by table

        Returns:
            List of column records
        """
        if not self.spark:
            return []

        try:
            where_clause = f"WHERE table_id = '{table_id}'" if table_id else ""

            query = f"""
                SELECT
                    column_id,
                    table_id,
                    column_name,
                    data_type,
                    is_nullable,
                    is_primary_key,
                    is_foreign_key,
                    references_table,
                    references_column,
                    description,
                    sample_values
                FROM {self.catalog}.{self.schema}.source_columns
                {where_clause}
            """

            df = self.spark.sql(query)
            return df.toPandas().to_dict('records')

        except Exception as e:
            logger.error(f"Error querying source_columns: {e}")
            return []

    def discover_reports(self) -> List[Dict[str, Any]]:
        """
        Query report_catalog for existing report definitions.

        Returns:
            List of report records
        """
        if not self.spark:
            return []

        try:
            query = f"""
                SELECT
                    report_id,
                    report_name,
                    report_type_code,
                    report_url,
                    business_domain,
                    description,
                    owner_user,
                    source_platform,
                    created_date,
                    last_modified_date,
                    is_active
                FROM {self.catalog}.reports.report_catalog
                WHERE is_active = TRUE
            """

            df = self.spark.sql(query)
            return df.toPandas().to_dict('records')

        except Exception as e:
            logger.error(f"Error querying report_catalog: {e}")
            return []

    def discover_report_lineage(self, report_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Query report_lineage for lineage relationships.

        Args:
            report_id: Optional filter by report

        Returns:
            List of lineage records
        """
        if not self.spark:
            return []

        try:
            where_clause = f"WHERE report_id = '{report_id}'" if report_id else ""

            query = f"""
                SELECT
                    lineage_id,
                    report_id,
                    source_type,
                    source_system,
                    source_schema,
                    source_table,
                    source_column,
                    transformation_type,
                    transformation_logic,
                    confidence_score
                FROM {self.catalog}.reports.report_lineage
                {where_clause}
            """

            df = self.spark.sql(query)
            return df.toPandas().to_dict('records')

        except Exception as e:
            logger.error(f"Error querying report_lineage: {e}")
            return []


class TableauPostgresDiscovery:
    """
    Full Tableau PostgreSQL Repository integration.
    Extracts comprehensive metadata from Tableau's internal PostgreSQL database.
    """

    # Tableau Repository table queries
    QUERIES = {
        'workbooks': """
            SELECT
                w.id AS workbook_id,
                w.name AS workbook_name,
                w.description,
                w.created_at,
                w.updated_at,
                w.size,
                w.view_count,
                w.repository_url,
                p.name AS project_name,
                u.name AS owner_name,
                u.email AS owner_email,
                s.name AS site_name
            FROM _workbooks w
            LEFT JOIN _projects p ON w.project_id = p.id
            LEFT JOIN _users u ON w.owner_id = u.id
            LEFT JOIN _sites s ON w.site_id = s.id
            WHERE w.name IS NOT NULL
            ORDER BY w.updated_at DESC
        """,

        'datasources': """
            SELECT
                d.id AS datasource_id,
                d.name AS datasource_name,
                d.description,
                d.created_at,
                d.updated_at,
                d.db_class,
                d.db_name,
                d.table_name AS datasource_table,
                d.has_extract,
                d.extracts_refreshed_at,
                p.name AS project_name,
                u.name AS owner_name,
                dc.server AS connection_server,
                dc.port AS connection_port,
                dc.dbname AS connection_database
            FROM _datasources d
            LEFT JOIN _projects p ON d.project_id = p.id
            LEFT JOIN _users u ON d.owner_id = u.id
            LEFT JOIN _data_connections dc ON d.id = dc.datasource_id
            WHERE d.name IS NOT NULL
        """,

        'connections': """
            SELECT
                dc.id AS connection_id,
                dc.datasource_id,
                d.name AS datasource_name,
                dc.connection_type,
                dc.server,
                dc.port,
                dc.username,
                dc.dbname AS database_name,
                dc.tablename AS table_name,
                dc.schema AS schema_name,
                dc.caption,
                dc.created_at,
                dc.updated_at
            FROM _data_connections dc
            LEFT JOIN _datasources d ON dc.datasource_id = d.id
            WHERE dc.connection_type IS NOT NULL
        """,

        'calculated_fields': """
            SELECT
                cf.id AS field_id,
                cf.name AS field_name,
                cf.caption,
                cf.datasource_id,
                d.name AS datasource_name,
                cf.datatype,
                cf.role,
                cf.type AS field_type,
                cf.calculation_formula,
                cf.description,
                cf.hidden
            FROM _customized_fields cf
            LEFT JOIN _datasources d ON cf.datasource_id = d.id
            WHERE cf.calculation_formula IS NOT NULL
        """,

        'table_columns': """
            SELECT
                tc.id AS column_id,
                tc.datasource_id,
                d.name AS datasource_name,
                tc.name AS column_name,
                tc.remote_name,
                tc.datatype,
                tc.role,
                tc.ordinal,
                tc.hidden
            FROM _datasource_columns tc
            LEFT JOIN _datasources d ON tc.datasource_id = d.id
            WHERE tc.name IS NOT NULL
        """,

        'views': """
            SELECT
                v.id AS view_id,
                v.name AS view_name,
                v.title AS view_title,
                v.workbook_id,
                w.name AS workbook_name,
                v.created_at,
                v.updated_at,
                v.index AS view_index,
                v.sheet_id
            FROM _views v
            LEFT JOIN _workbooks w ON v.workbook_id = w.id
            WHERE v.name IS NOT NULL
        """,

        'usage_stats': """
            SELECT
                hs.view_id,
                v.name AS view_name,
                w.name AS workbook_name,
                COUNT(*) AS access_count,
                MAX(hs.viewed_at) AS last_accessed,
                COUNT(DISTINCT hs.user_id) AS unique_users
            FROM _http_requests hs
            LEFT JOIN _views v ON hs.view_id = v.id
            LEFT JOIN _workbooks w ON v.workbook_id = w.id
            WHERE hs.view_id IS NOT NULL
              AND hs.viewed_at > CURRENT_DATE - INTERVAL '90 days'
            GROUP BY hs.view_id, v.name, w.name
            ORDER BY access_count DESC
        """
    }

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize Tableau PostgreSQL discovery.

        Args:
            config: Connection configuration
        """
        self.config = config or {}
        self.conn = None
        self._connected = False

    def connect(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        database: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None
    ) -> bool:
        """
        Connect to Tableau PostgreSQL repository.

        Args:
            host: PostgreSQL host
            port: PostgreSQL port (default 8060 for Tableau)
            database: Database name (default 'workgroup')
            username: Username
            password: Password

        Returns:
            True if connection successful
        """
        try:
            import psycopg2

            host = host or self.config.get('host') or os.getenv('TABLEAU_POSTGRES_HOST')
            port = port or self.config.get('port', 8060)
            database = database or self.config.get('database', 'workgroup')
            username = username or self.config.get('username') or os.getenv('TABLEAU_POSTGRES_USER')
            password = password or self.config.get('password') or os.getenv('TABLEAU_POSTGRES_PASSWORD')

            if not all([host, username, password]):
                logger.warning("Tableau PostgreSQL connection parameters not configured")
                return False

            self.conn = psycopg2.connect(
                host=host,
                port=port,
                database=database,
                user=username,
                password=password
            )

            self._connected = True
            logger.info(f"Connected to Tableau PostgreSQL at {host}:{port}")
            return True

        except ImportError:
            logger.error("psycopg2 not installed")
            return False
        except Exception as e:
            logger.error(f"Failed to connect to Tableau PostgreSQL: {e}")
            return False

    def is_connected(self) -> bool:
        """Check if connected."""
        return self._connected and self.conn is not None

    def _execute_query(self, query_name: str) -> List[Dict[str, Any]]:
        """
        Execute a named query.

        Args:
            query_name: Name of the query from QUERIES

        Returns:
            List of result dictionaries
        """
        if not self.is_connected():
            logger.warning("Not connected to Tableau PostgreSQL")
            return []

        query = self.QUERIES.get(query_name)
        if not query:
            logger.error(f"Unknown query: {query_name}")
            return []

        try:
            cursor = self.conn.cursor()
            cursor.execute(query)

            columns = [desc[0] for desc in cursor.description]
            results = []

            for row in cursor.fetchall():
                results.append(dict(zip(columns, row)))

            cursor.close()
            return results

        except Exception as e:
            logger.error(f"Error executing query {query_name}: {e}")
            return []

    def discover_workbooks(self) -> List[DiscoveredReport]:
        """Discover all Tableau workbooks."""
        results = self._execute_query('workbooks')

        reports = []
        for row in results:
            report = DiscoveredReport(
                source=MetadataSource.TABLEAU,
                report_id=f"TABLEAU_WB_{row['workbook_id']}",
                report_name=row['workbook_name'],
                report_type='WORKBOOK',
                project_or_workspace=row.get('project_name', ''),
                owner=row.get('owner_name'),
                datasources=[],  # Populated separately
                tables_used=[],  # Populated separately
                calculated_fields=[],  # Populated separately
                url=row.get('repository_url'),
                last_modified=row.get('updated_at'),
                usage_count=row.get('view_count')
            )
            reports.append(report)

        return reports

    def discover_datasources(self) -> List[Dict[str, Any]]:
        """Discover all Tableau datasources with connection details."""
        return self._execute_query('datasources')

    def discover_connections(self) -> List[DiscoveredTable]:
        """
        Discover database connections from Tableau.
        These represent tables that Tableau connects to.
        """
        results = self._execute_query('connections')

        tables = []
        for row in results:
            if row.get('table_name'):
                table = DiscoveredTable(
                    source=MetadataSource.TABLEAU,
                    catalog=row.get('database_name'),
                    schema=row.get('schema_name', 'default'),
                    table_name=row['table_name'],
                    table_type='TABLE',
                    columns=[],  # Populated separately
                    primary_keys=[],  # Would need to be discovered
                    foreign_keys=[],
                    description=row.get('caption'),
                    row_count=None,
                    last_modified=row.get('updated_at'),
                    discovered_from=f"Tableau: {row.get('datasource_name', 'Unknown')}",
                    confidence=0.85
                )
                tables.append(table)

        return tables

    def discover_calculated_fields(self) -> List[Dict[str, Any]]:
        """Discover calculated fields (business logic)."""
        return self._execute_query('calculated_fields')

    def discover_columns(self) -> List[Dict[str, Any]]:
        """Discover datasource columns."""
        return self._execute_query('table_columns')

    def discover_views(self) -> List[Dict[str, Any]]:
        """Discover workbook views/sheets."""
        return self._execute_query('views')

    def discover_usage_stats(self) -> List[Dict[str, Any]]:
        """Discover usage statistics."""
        return self._execute_query('usage_stats')

    def get_full_discovery(self) -> Dict[str, Any]:
        """
        Perform full metadata discovery from Tableau.

        Returns:
            Dictionary with all discovered metadata
        """
        return {
            'workbooks': self.discover_workbooks(),
            'datasources': self.discover_datasources(),
            'connections': self.discover_connections(),
            'calculated_fields': self.discover_calculated_fields(),
            'columns': self.discover_columns(),
            'views': self.discover_views(),
            'usage_stats': self.discover_usage_stats()
        }

    def close(self):
        """Close the connection."""
        if self.conn:
            self.conn.close()
            self._connected = False


class PowerBIDiscovery:
    """
    Power BI REST API integration for metadata discovery.
    This is a placeholder implementation - full implementation requires
    Azure AD authentication and Power BI API access.
    """

    # Power BI API endpoints
    API_ENDPOINTS = {
        'workspaces': '/groups',
        'datasets': '/groups/{workspace_id}/datasets',
        'reports': '/groups/{workspace_id}/reports',
        'dataflows': '/groups/{workspace_id}/dataflows',
        'refresh_history': '/groups/{workspace_id}/datasets/{dataset_id}/refreshes',
        'tables': '/groups/{workspace_id}/datasets/{dataset_id}/tables',
        'datasources': '/groups/{workspace_id}/datasets/{dataset_id}/datasources'
    }

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize Power BI discovery.

        Args:
            config: Configuration including tenant_id, client_id, etc.
        """
        self.config = config or {}
        self.access_token = None
        self.api_base = "https://api.powerbi.com/v1.0/myorg"

    def authenticate(
        self,
        tenant_id: Optional[str] = None,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None
    ) -> bool:
        """
        Authenticate with Azure AD to get Power BI access token.

        Args:
            tenant_id: Azure AD tenant ID
            client_id: Application client ID
            client_secret: Application client secret

        Returns:
            True if authentication successful
        """
        tenant_id = tenant_id or self.config.get('tenant_id') or os.getenv('POWERBI_TENANT_ID')
        client_id = client_id or self.config.get('client_id') or os.getenv('POWERBI_CLIENT_ID')
        client_secret = client_secret or self.config.get('client_secret') or os.getenv('POWERBI_CLIENT_SECRET')

        if not all([tenant_id, client_id, client_secret]):
            logger.warning("Power BI authentication parameters not configured")
            return False

        try:
            import requests

            # Azure AD token endpoint
            token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"

            data = {
                'grant_type': 'client_credentials',
                'client_id': client_id,
                'client_secret': client_secret,
                'scope': 'https://analysis.windows.net/powerbi/api/.default'
            }

            response = requests.post(token_url, data=data)

            if response.status_code == 200:
                self.access_token = response.json().get('access_token')
                logger.info("Power BI authentication successful")
                return True
            else:
                logger.error(f"Power BI authentication failed: {response.text}")
                return False

        except ImportError:
            logger.error("requests library not installed")
            return False
        except Exception as e:
            logger.error(f"Power BI authentication error: {e}")
            return False

    def is_authenticated(self) -> bool:
        """Check if authenticated."""
        return self.access_token is not None

    def _api_request(self, endpoint: str, params: Dict = None) -> Optional[Dict]:
        """
        Make an API request to Power BI.

        Args:
            endpoint: API endpoint path
            params: Optional query parameters

        Returns:
            Response JSON or None
        """
        if not self.is_authenticated():
            logger.warning("Not authenticated with Power BI")
            return None

        try:
            import requests

            headers = {
                'Authorization': f'Bearer {self.access_token}',
                'Content-Type': 'application/json'
            }

            url = f"{self.api_base}{endpoint}"
            response = requests.get(url, headers=headers, params=params)

            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Power BI API error: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            logger.error(f"Power BI API request error: {e}")
            return None

    def discover_workspaces(self) -> List[Dict[str, Any]]:
        """Discover Power BI workspaces."""
        response = self._api_request('/groups')
        if response:
            return response.get('value', [])
        return []

    def discover_datasets(self, workspace_id: str) -> List[Dict[str, Any]]:
        """Discover datasets in a workspace."""
        response = self._api_request(f'/groups/{workspace_id}/datasets')
        if response:
            return response.get('value', [])
        return []

    def discover_reports(self, workspace_id: str) -> List[DiscoveredReport]:
        """Discover reports in a workspace."""
        response = self._api_request(f'/groups/{workspace_id}/reports')
        if not response:
            return []

        reports = []
        for row in response.get('value', []):
            report = DiscoveredReport(
                source=MetadataSource.POWERBI,
                report_id=f"POWERBI_RPT_{row.get('id')}",
                report_name=row.get('name', ''),
                report_type='REPORT',
                project_or_workspace=workspace_id,
                owner=None,  # Would need additional API call
                datasources=[row.get('datasetId', '')],
                tables_used=[],  # Would need additional API call
                calculated_fields=[],
                url=row.get('webUrl'),
                last_modified=None,  # Parse from response if available
                usage_count=None
            )
            reports.append(report)

        return reports

    def discover_dataflows(self, workspace_id: str) -> List[Dict[str, Any]]:
        """Discover dataflows in a workspace."""
        response = self._api_request(f'/groups/{workspace_id}/dataflows')
        if response:
            return response.get('value', [])
        return []

    def discover_tables(self, workspace_id: str, dataset_id: str) -> List[Dict[str, Any]]:
        """Discover tables in a dataset."""
        response = self._api_request(f'/groups/{workspace_id}/datasets/{dataset_id}/tables')
        if response:
            return response.get('value', [])
        return []

    def discover_datasources(self, workspace_id: str, dataset_id: str) -> List[Dict[str, Any]]:
        """Discover datasources for a dataset."""
        response = self._api_request(f'/groups/{workspace_id}/datasets/{dataset_id}/datasources')
        if response:
            return response.get('value', [])
        return []

    def get_full_discovery(self) -> Dict[str, Any]:
        """
        Perform full metadata discovery from Power BI.

        Returns:
            Dictionary with all discovered metadata
        """
        results = {
            'workspaces': [],
            'datasets': [],
            'reports': [],
            'dataflows': [],
            'tables': [],
            'datasources': []
        }

        # Discover workspaces first
        workspaces = self.discover_workspaces()
        results['workspaces'] = workspaces

        # For each workspace, discover contents
        for workspace in workspaces:
            workspace_id = workspace.get('id')
            if not workspace_id:
                continue

            # Discover datasets
            datasets = self.discover_datasets(workspace_id)
            results['datasets'].extend(datasets)

            # Discover reports
            reports = self.discover_reports(workspace_id)
            results['reports'].extend(reports)

            # Discover dataflows
            dataflows = self.discover_dataflows(workspace_id)
            results['dataflows'].extend(dataflows)

            # For each dataset, discover tables and datasources
            for dataset in datasets:
                dataset_id = dataset.get('id')
                if dataset_id:
                    tables = self.discover_tables(workspace_id, dataset_id)
                    results['tables'].extend(tables)

                    datasources = self.discover_datasources(workspace_id, dataset_id)
                    results['datasources'].extend(datasources)

        return results


class ReportMetadataDiscoveryService:
    """
    Unified service for report metadata discovery across all platforms.
    Integrates Unity Catalog, Tableau, and Power BI discoveries.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize the discovery service.

        Args:
            config: Configuration dictionary
        """
        self.config = config or {}

        # Load config from config manager if available
        if CONFIG_AVAILABLE:
            config_mgr = get_config_manager()
            discovery_config = config_mgr.get_source_discovery_config()
            self.unity_enabled = discovery_config.unity_catalog_enabled
            self.tableau_enabled = discovery_config.tableau_enabled
            self.powerbi_enabled = discovery_config.powerbi_enabled
            self.tableau_config = discovery_config.tableau_config
            self.powerbi_config = discovery_config.powerbi_config
        else:
            self.unity_enabled = True
            self.tableau_enabled = False
            self.powerbi_enabled = False
            self.tableau_config = {}
            self.powerbi_config = {}

        # Initialize discovery clients
        self.unity_discovery = None
        self.tableau_discovery = None
        self.powerbi_discovery = None

    def initialize(self) -> Dict[str, bool]:
        """
        Initialize all configured discovery sources.

        Returns:
            Dictionary of source -> success status
        """
        status = {}

        # Unity Catalog
        if self.unity_enabled:
            try:
                self.unity_discovery = UnityCAtalogDiscovery()
                status['unity_catalog'] = True
                logger.info("Unity Catalog discovery initialized")
            except Exception as e:
                logger.error(f"Failed to initialize Unity Catalog discovery: {e}")
                status['unity_catalog'] = False

        # Tableau
        if self.tableau_enabled:
            try:
                self.tableau_discovery = TableauPostgresDiscovery(
                    self.tableau_config.get('postgres_repository', {})
                )
                if self.tableau_discovery.connect():
                    status['tableau'] = True
                    logger.info("Tableau discovery initialized")
                else:
                    status['tableau'] = False
            except Exception as e:
                logger.error(f"Failed to initialize Tableau discovery: {e}")
                status['tableau'] = False

        # Power BI
        if self.powerbi_enabled:
            try:
                self.powerbi_discovery = PowerBIDiscovery(
                    self.powerbi_config.get('rest_api', {})
                )
                if self.powerbi_discovery.authenticate():
                    status['powerbi'] = True
                    logger.info("Power BI discovery initialized")
                else:
                    status['powerbi'] = False
            except Exception as e:
                logger.error(f"Failed to initialize Power BI discovery: {e}")
                status['powerbi'] = False

        return status

    def discover_all(self) -> Dict[str, Any]:
        """
        Perform discovery across all initialized sources.

        Returns:
            Unified discovery results
        """
        results = {
            'unity_catalog': {},
            'tableau': {},
            'powerbi': {},
            'unified_tables': [],
            'unified_reports': [],
            'unified_lineage': [],
            'discovery_timestamp': datetime.now().isoformat()
        }

        # Unity Catalog discovery
        if self.unity_discovery:
            results['unity_catalog'] = {
                'source_systems': self.unity_discovery.discover_source_systems(),
                'source_tables': self.unity_discovery.discover_source_tables(),
                'source_columns': self.unity_discovery.discover_source_columns(),
                'reports': self.unity_discovery.discover_reports(),
                'lineage': self.unity_discovery.discover_report_lineage()
            }

        # Tableau discovery
        if self.tableau_discovery and self.tableau_discovery.is_connected():
            results['tableau'] = self.tableau_discovery.get_full_discovery()

        # Power BI discovery
        if self.powerbi_discovery and self.powerbi_discovery.is_authenticated():
            results['powerbi'] = self.powerbi_discovery.get_full_discovery()

        # Unify and correlate results
        results['unified_tables'] = self._unify_tables(results)
        results['unified_reports'] = self._unify_reports(results)
        results['unified_lineage'] = self._correlate_lineage(results)

        return results

    def _unify_tables(self, results: Dict) -> List[Dict]:
        """Unify table discoveries from all sources."""
        unified = []

        # Tables from Unity Catalog
        for table in results.get('unity_catalog', {}).get('source_tables', []):
            unified.append({
                'source': 'UNITY_CATALOG',
                'table_name': table.get('table_name'),
                'schema': table.get('schema_name'),
                'description': table.get('description'),
                'pk_columns': table.get('primary_key_columns'),
                'discovered_from': 'Unity Catalog'
            })

        # Tables from Tableau connections
        for table in results.get('tableau', {}).get('connections', []):
            if isinstance(table, DiscoveredTable):
                unified.append({
                    'source': 'TABLEAU',
                    'table_name': table.table_name,
                    'schema': table.schema,
                    'description': table.description,
                    'discovered_from': table.discovered_from
                })

        return unified

    def _unify_reports(self, results: Dict) -> List[Dict]:
        """Unify report discoveries from all sources."""
        unified = []

        # Reports from Unity Catalog
        for report in results.get('unity_catalog', {}).get('reports', []):
            unified.append({
                'source': 'UNITY_CATALOG',
                'report_id': report.get('report_id'),
                'report_name': report.get('report_name'),
                'report_type': report.get('report_type_code'),
                'url': report.get('report_url')
            })

        # Reports from Tableau
        for report in results.get('tableau', {}).get('workbooks', []):
            if isinstance(report, DiscoveredReport):
                unified.append({
                    'source': 'TABLEAU',
                    'report_id': report.report_id,
                    'report_name': report.report_name,
                    'report_type': report.report_type,
                    'url': report.url
                })

        # Reports from Power BI
        for report in results.get('powerbi', {}).get('reports', []):
            if isinstance(report, DiscoveredReport):
                unified.append({
                    'source': 'POWERBI',
                    'report_id': report.report_id,
                    'report_name': report.report_name,
                    'report_type': report.report_type,
                    'url': report.url
                })

        return unified

    def _correlate_lineage(self, results: Dict) -> List[Dict]:
        """Correlate lineage across sources."""
        lineage = []

        # Lineage from Unity Catalog
        for lin in results.get('unity_catalog', {}).get('lineage', []):
            lineage.append({
                'source': 'UNITY_CATALOG',
                'source_table': lin.get('source_table'),
                'source_column': lin.get('source_column'),
                'report_id': lin.get('report_id'),
                'transformation': lin.get('transformation_type')
            })

        # Infer lineage from Tableau calculated fields
        for field in results.get('tableau', {}).get('calculated_fields', []):
            if field.get('calculation_formula'):
                lineage.append({
                    'source': 'TABLEAU',
                    'source_table': field.get('datasource_name'),
                    'calculated_field': field.get('field_name'),
                    'formula': field.get('calculation_formula'),
                    'transformation': 'CALCULATED'
                })

        return lineage

    def close(self):
        """Close all connections."""
        if self.tableau_discovery:
            self.tableau_discovery.close()


# Convenience function
def discover_report_metadata(
    include_unity: bool = True,
    include_tableau: bool = False,
    include_powerbi: bool = False
) -> Dict[str, Any]:
    """
    Convenience function to perform report metadata discovery.

    Args:
        include_unity: Include Unity Catalog discovery
        include_tableau: Include Tableau discovery
        include_powerbi: Include Power BI discovery

    Returns:
        Discovery results
    """
    config = {
        'unity_catalog': {'enabled': include_unity},
        'tableau': {'enabled': include_tableau},
        'powerbi': {'enabled': include_powerbi}
    }

    service = ReportMetadataDiscoveryService(config)
    service.initialize()

    try:
        return service.discover_all()
    finally:
        service.close()
