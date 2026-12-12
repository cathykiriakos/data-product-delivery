"""
NiData BI Database Connectors
Direct database connections for BI metadata discovery from Tableau and Power BI.

This module provides:
- Tableau PostgreSQL Repository connection for comprehensive metadata extraction
- Power BI XMLA/Analysis Services endpoint connection
- Power BI Azure SQL Database connection (for dataset metadata)
- Unified interface for BI metadata discovery across platforms

The direct database approach provides:
- Access to calculated field formulas and business logic
- Complete lineage information
- Usage statistics and access patterns
- Performance metrics and refresh history
"""

import os
import json
import logging
import uuid
from typing import Dict, List, Optional, Any, Tuple, Generator
from datetime import datetime
from dataclasses import dataclass, field, asdict
from enum import Enum
from abc import ABC, abstractmethod
from contextlib import contextmanager

logger = logging.getLogger(__name__)


class BIConnectionType(str, Enum):
    """Types of BI database connections."""
    TABLEAU_POSTGRES = "TABLEAU_POSTGRES"
    TABLEAU_REST_API = "TABLEAU_REST_API"
    POWERBI_XMLA = "POWERBI_XMLA"
    POWERBI_REST_API = "POWERBI_REST_API"
    POWERBI_AZURE_SQL = "POWERBI_AZURE_SQL"


@dataclass
class BIConnectionConfig:
    """Configuration for BI database connection."""
    connection_type: BIConnectionType
    host: str
    port: int
    database: str
    username: Optional[str] = None
    password: Optional[str] = None
    use_ssl: bool = True
    ssl_cert_path: Optional[str] = None
    timeout_seconds: int = 30
    # Tableau-specific
    tableau_site_id: Optional[str] = None
    # Power BI-specific
    workspace_id: Optional[str] = None
    tenant_id: Optional[str] = None
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    # Additional options
    extra_options: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TableauRepositoryMetadata:
    """Metadata extracted from Tableau PostgreSQL repository."""
    workbooks: List[Dict[str, Any]]
    datasources: List[Dict[str, Any]]
    calculated_fields: List[Dict[str, Any]]
    views: List[Dict[str, Any]]
    users: List[Dict[str, Any]]
    projects: List[Dict[str, Any]]
    data_connections: List[Dict[str, Any]]
    extract_refreshes: List[Dict[str, Any]]
    usage_stats: List[Dict[str, Any]]
    extraction_timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict:
        return {
            **asdict(self),
            'extraction_timestamp': self.extraction_timestamp.isoformat()
        }


@dataclass
class PowerBIRepositoryMetadata:
    """Metadata extracted from Power BI repository."""
    workspaces: List[Dict[str, Any]]
    reports: List[Dict[str, Any]]
    datasets: List[Dict[str, Any]]
    tables: List[Dict[str, Any]]
    measures: List[Dict[str, Any]]
    calculated_columns: List[Dict[str, Any]]
    relationships: List[Dict[str, Any]]
    refresh_history: List[Dict[str, Any]]
    usage_stats: List[Dict[str, Any]]
    extraction_timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict:
        return {
            **asdict(self),
            'extraction_timestamp': self.extraction_timestamp.isoformat()
        }


class BaseBIConnector(ABC):
    """Base class for BI database connectors."""

    def __init__(self, config: BIConnectionConfig):
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        self._connection = None

    @abstractmethod
    def connect(self) -> bool:
        """Establish connection to the BI database."""
        pass

    @abstractmethod
    def disconnect(self) -> bool:
        """Close the connection."""
        pass

    @abstractmethod
    def test_connection(self) -> Tuple[bool, str]:
        """Test the connection and return status."""
        pass

    @abstractmethod
    def extract_metadata(self) -> Any:
        """Extract all metadata from the BI platform."""
        pass

    @contextmanager
    def connection_context(self):
        """Context manager for connections."""
        try:
            self.connect()
            yield self
        finally:
            self.disconnect()


# =============================================================================
# TABLEAU POSTGRESQL REPOSITORY CONNECTOR
# =============================================================================

class TableauPostgresConnector(BaseBIConnector):
    """
    Connector for Tableau Server's internal PostgreSQL repository.

    Tableau Server stores all metadata in a PostgreSQL database including:
    - Workbooks and views
    - Datasources and connections
    - Calculated fields and formulas
    - User permissions and access
    - Usage statistics and performance metrics
    - Extract refresh history

    Typical connection details:
    - Host: tableau-server-hostname
    - Port: 8060 (default for Tableau repository)
    - Database: workgroup
    - User: readonly (or tableau_internal_user)
    """

    # Tableau repository table prefixes
    # Tables starting with _ are internal metadata tables
    WORKBOOKS_TABLE = "_workbooks"
    DATASOURCES_TABLE = "_datasources"
    VIEWS_TABLE = "_views"
    USERS_TABLE = "_users"
    PROJECTS_TABLE = "_projects"
    CUSTOMIZABLE_FIELDS_TABLE = "_customizable_fields"
    DATA_CONNECTIONS_TABLE = "_data_connections"
    HIST_VIEWS_TABLE = "historical_events"
    BACKGROUND_JOBS_TABLE = "background_jobs"

    def __init__(self, config: BIConnectionConfig):
        super().__init__(config)
        self._cursor = None

    def connect(self) -> bool:
        """Connect to Tableau PostgreSQL repository."""
        try:
            import psycopg2
            from psycopg2.extras import RealDictCursor

            conn_params = {
                'host': self.config.host,
                'port': self.config.port,
                'database': self.config.database,
                'user': self.config.username,
                'password': self.config.password,
                'connect_timeout': self.config.timeout_seconds
            }

            if self.config.use_ssl:
                conn_params['sslmode'] = 'require'
                if self.config.ssl_cert_path:
                    conn_params['sslrootcert'] = self.config.ssl_cert_path

            self._connection = psycopg2.connect(**conn_params)
            self._cursor = self._connection.cursor(cursor_factory=RealDictCursor)

            self.logger.info(f"Connected to Tableau PostgreSQL at {self.config.host}:{self.config.port}")
            return True

        except ImportError:
            self.logger.error("psycopg2 package required. Install with: pip install psycopg2-binary")
            return False
        except Exception as e:
            self.logger.error(f"Failed to connect to Tableau PostgreSQL: {e}")
            return False

    def disconnect(self) -> bool:
        """Disconnect from Tableau PostgreSQL."""
        try:
            if self._cursor:
                self._cursor.close()
            if self._connection:
                self._connection.close()
            self.logger.info("Disconnected from Tableau PostgreSQL")
            return True
        except Exception as e:
            self.logger.error(f"Error disconnecting: {e}")
            return False

    def test_connection(self) -> Tuple[bool, str]:
        """Test the PostgreSQL connection."""
        try:
            self._cursor.execute("SELECT version();")
            version = self._cursor.fetchone()
            return True, f"Connected to PostgreSQL: {version['version'][:50]}..."
        except Exception as e:
            return False, str(e)

    def extract_metadata(self) -> TableauRepositoryMetadata:
        """Extract all metadata from Tableau repository."""
        self.logger.info("Starting Tableau metadata extraction from PostgreSQL...")

        metadata = TableauRepositoryMetadata(
            workbooks=self._extract_workbooks(),
            datasources=self._extract_datasources(),
            calculated_fields=self._extract_calculated_fields(),
            views=self._extract_views(),
            users=self._extract_users(),
            projects=self._extract_projects(),
            data_connections=self._extract_data_connections(),
            extract_refreshes=self._extract_refresh_history(),
            usage_stats=self._extract_usage_stats()
        )

        self.logger.info(f"Extracted: {len(metadata.workbooks)} workbooks, "
                        f"{len(metadata.datasources)} datasources, "
                        f"{len(metadata.calculated_fields)} calculated fields")

        return metadata

    def _execute_query(self, query: str, params: Optional[tuple] = None) -> List[Dict]:
        """Execute a query and return results as list of dicts."""
        try:
            self._cursor.execute(query, params)
            return [dict(row) for row in self._cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Query execution failed: {e}")
            return []

    def _extract_workbooks(self) -> List[Dict]:
        """Extract workbook metadata."""
        query = """
        SELECT
            w.id AS workbook_id,
            w.name AS workbook_name,
            w.repository_url,
            w.description,
            w.created_at,
            w.updated_at,
            w.size,
            w.view_count,
            w.owner_id,
            u.name AS owner_name,
            u.email AS owner_email,
            p.name AS project_name,
            p.id AS project_id,
            s.name AS site_name,
            w.data_engine_extracts,
            w.incrementable_extracts,
            w.refreshable_extracts
        FROM _workbooks w
        LEFT JOIN _users u ON w.owner_id = u.id
        LEFT JOIN _projects p ON w.project_id = p.id
        LEFT JOIN _sites s ON w.site_id = s.id
        WHERE w.name IS NOT NULL
        ORDER BY w.updated_at DESC
        """
        return self._execute_query(query)

    def _extract_datasources(self) -> List[Dict]:
        """Extract datasource metadata with connection details."""
        query = """
        SELECT
            ds.id AS datasource_id,
            ds.name AS datasource_name,
            ds.created_at,
            ds.updated_at,
            ds.owner_id,
            u.name AS owner_name,
            p.name AS project_name,
            ds.db_class,
            ds.db_name,
            ds.table_name AS source_table,
            ds.server,
            ds.port,
            ds.is_certified,
            ds.certification_note,
            ds.datasource_type,
            ds.content_version,
            ds.size
        FROM _datasources ds
        LEFT JOIN _users u ON ds.owner_id = u.id
        LEFT JOIN _projects p ON ds.project_id = p.id
        WHERE ds.name IS NOT NULL
        ORDER BY ds.updated_at DESC
        """
        return self._execute_query(query)

    def _extract_calculated_fields(self) -> List[Dict]:
        """Extract calculated field formulas - THE KEY BUSINESS LOGIC."""
        query = """
        SELECT
            cf.id AS field_id,
            cf.name AS field_name,
            cf.caption,
            cf.datatype,
            cf.role,
            cf.type AS field_type,
            cf.calculation_formula AS formula,
            cf.description,
            cf.default_format,
            cf.datasource_id,
            ds.name AS datasource_name,
            cf.folder_name,
            cf.hidden,
            cf.created_at,
            cf.updated_at,
            -- Identify LOD expressions
            CASE
                WHEN cf.calculation_formula ILIKE '%{FIXED%' THEN 'LOD_FIXED'
                WHEN cf.calculation_formula ILIKE '%{INCLUDE%' THEN 'LOD_INCLUDE'
                WHEN cf.calculation_formula ILIKE '%{EXCLUDE%' THEN 'LOD_EXCLUDE'
                WHEN cf.calculation_formula ILIKE '%RUNNING_%'
                     OR cf.calculation_formula ILIKE '%WINDOW_%'
                     OR cf.calculation_formula ILIKE '%LOOKUP%' THEN 'TABLE_CALC'
                WHEN cf.calculation_formula ILIKE '%SUM(%'
                     OR cf.calculation_formula ILIKE '%AVG(%'
                     OR cf.calculation_formula ILIKE '%COUNT(%' THEN 'AGGREGATE'
                ELSE 'SIMPLE'
            END AS calculation_type
        FROM _customizable_fields cf
        LEFT JOIN _datasources ds ON cf.datasource_id = ds.id
        WHERE cf.calculation_formula IS NOT NULL
          AND cf.calculation_formula != ''
        ORDER BY ds.name, cf.name
        """
        return self._execute_query(query)

    def _extract_views(self) -> List[Dict]:
        """Extract view (sheet/dashboard) metadata."""
        query = """
        SELECT
            v.id AS view_id,
            v.name AS view_name,
            v.title,
            v.workbook_id,
            w.name AS workbook_name,
            v.created_at,
            v.updated_at,
            v.view_count,
            v.index AS sheet_index,
            v.sheet_type
        FROM _views v
        LEFT JOIN _workbooks w ON v.workbook_id = w.id
        WHERE v.name IS NOT NULL
        ORDER BY w.name, v.index
        """
        return self._execute_query(query)

    def _extract_users(self) -> List[Dict]:
        """Extract user metadata for ownership tracking."""
        query = """
        SELECT
            u.id AS user_id,
            u.name AS username,
            u.friendly_name,
            u.email,
            u.domain_name,
            u.site_role,
            u.created_at,
            u.last_login
        FROM _users u
        WHERE u.name IS NOT NULL
        ORDER BY u.name
        """
        return self._execute_query(query)

    def _extract_projects(self) -> List[Dict]:
        """Extract project hierarchy."""
        query = """
        SELECT
            p.id AS project_id,
            p.name AS project_name,
            p.description,
            p.parent_project_id,
            parent.name AS parent_project_name,
            p.created_at,
            u.name AS owner_name
        FROM _projects p
        LEFT JOIN _projects parent ON p.parent_project_id = parent.id
        LEFT JOIN _users u ON p.owner_id = u.id
        ORDER BY p.name
        """
        return self._execute_query(query)

    def _extract_data_connections(self) -> List[Dict]:
        """Extract underlying data connection details."""
        query = """
        SELECT
            dc.id AS connection_id,
            dc.name AS connection_name,
            dc.dbclass,
            dc.server,
            dc.port,
            dc.dbname AS database_name,
            dc.tablename AS table_name,
            dc.username,
            dc.created_at,
            dc.updated_at,
            dc.owner_id,
            ds.name AS datasource_name
        FROM _data_connections dc
        LEFT JOIN _datasources ds ON dc.datasource_id = ds.id
        ORDER BY dc.server, dc.dbname
        """
        return self._execute_query(query)

    def _extract_refresh_history(self) -> List[Dict]:
        """Extract extract refresh history."""
        query = """
        SELECT
            bj.id AS job_id,
            bj.job_type,
            bj.job_name,
            bj.started_at,
            bj.completed_at,
            bj.finish_code,
            bj.notes,
            ds.name AS datasource_name,
            w.name AS workbook_name
        FROM background_jobs bj
        LEFT JOIN _datasources ds ON bj.datasource_id = ds.id
        LEFT JOIN _workbooks w ON bj.workbook_id = w.id
        WHERE bj.job_type IN ('refresh_extracts', 'increment_extracts')
        ORDER BY bj.started_at DESC
        LIMIT 1000
        """
        return self._execute_query(query)

    def _extract_usage_stats(self) -> List[Dict]:
        """Extract usage statistics."""
        query = """
        SELECT
            he.id AS event_id,
            he.event_type,
            he.created_at AS event_time,
            he.actor_user_id,
            u.name AS user_name,
            he.target_type,
            he.target_id,
            CASE
                WHEN he.target_type = 'Workbook' THEN w.name
                WHEN he.target_type = 'View' THEN v.name
                ELSE NULL
            END AS target_name
        FROM historical_events he
        LEFT JOIN _users u ON he.actor_user_id = u.id
        LEFT JOIN _workbooks w ON he.target_type = 'Workbook' AND he.target_id = w.id
        LEFT JOIN _views v ON he.target_type = 'View' AND he.target_id = v.id
        WHERE he.event_type IN ('view', 'access_view', 'access_workbook')
        ORDER BY he.created_at DESC
        LIMIT 5000
        """
        return self._execute_query(query)

    def extract_calculated_fields_for_datasource(self, datasource_id: str) -> List[Dict]:
        """Extract calculated fields for a specific datasource."""
        query = """
        SELECT
            cf.id AS field_id,
            cf.name AS field_name,
            cf.caption,
            cf.datatype,
            cf.role,
            cf.calculation_formula AS formula,
            cf.description,
            cf.folder_name
        FROM _customizable_fields cf
        WHERE cf.datasource_id = %s
          AND cf.calculation_formula IS NOT NULL
        ORDER BY cf.name
        """
        return self._execute_query(query, (datasource_id,))

    def extract_lineage(self) -> List[Dict]:
        """Extract data lineage relationships."""
        query = """
        SELECT
            'datasource_to_workbook' AS lineage_type,
            ds.id AS source_id,
            ds.name AS source_name,
            'DATASOURCE' AS source_type,
            w.id AS target_id,
            w.name AS target_name,
            'WORKBOOK' AS target_type
        FROM _datasources ds
        JOIN _workbooks w ON ds.id = ANY(
            SELECT DISTINCT datasource_id FROM _data_connections
            WHERE workbook_id = w.id
        )

        UNION ALL

        SELECT
            'connection_to_datasource' AS lineage_type,
            dc.id::text AS source_id,
            CONCAT(dc.server, '.', dc.dbname, '.', dc.tablename) AS source_name,
            'DATABASE_TABLE' AS source_type,
            ds.id AS target_id,
            ds.name AS target_name,
            'DATASOURCE' AS target_type
        FROM _data_connections dc
        JOIN _datasources ds ON dc.datasource_id = ds.id
        WHERE dc.tablename IS NOT NULL
        """
        return self._execute_query(query)


# =============================================================================
# POWER BI XMLA / ANALYSIS SERVICES CONNECTOR
# =============================================================================

class PowerBIXMLAConnector(BaseBIConnector):
    """
    Connector for Power BI XMLA endpoint (Analysis Services).

    Power BI Premium/Premium Per User workspaces expose an XMLA endpoint
    that allows direct connection to the underlying Analysis Services model.

    This enables extraction of:
    - Table and column metadata
    - DAX measures and calculated columns
    - Relationships between tables
    - Data model properties

    Connection requires:
    - Power BI Premium or Premium Per User capacity
    - XMLA read (or read/write) enabled on the workspace
    - Service principal or user authentication
    """

    def __init__(self, config: BIConnectionConfig):
        super().__init__(config)
        self._adomd_connection = None

    def connect(self) -> bool:
        """Connect to Power BI XMLA endpoint."""
        try:
            # Try using pyadomd for XMLA connection
            from pyadomd import Pyadomd

            # Build connection string for Power BI
            # Format: powerbi://api.powerbi.com/v1.0/myorg/WorkspaceName
            connection_string = self._build_connection_string()

            self._adomd_connection = Pyadomd(connection_string)
            self._adomd_connection.open()

            self.logger.info(f"Connected to Power BI XMLA endpoint")
            return True

        except ImportError:
            self.logger.warning("pyadomd not available, trying alternative connection method")
            return self._connect_via_rest_api()
        except Exception as e:
            self.logger.error(f"Failed to connect to Power BI XMLA: {e}")
            return False

    def _build_connection_string(self) -> str:
        """Build XMLA connection string for Power BI."""
        # Power BI XMLA endpoint format
        workspace_connection = f"powerbi://api.powerbi.com/v1.0/myorg/{self.config.database}"

        if self.config.client_id and self.config.client_secret:
            # Service principal authentication
            return (
                f"Provider=MSOLAP;Data Source={workspace_connection};"
                f"User ID=app:{self.config.client_id}@{self.config.tenant_id};"
                f"Password={self.config.client_secret};"
            )
        else:
            # Interactive authentication (for development)
            return (
                f"Provider=MSOLAP;Data Source={workspace_connection};"
                f"Integrated Security=ClaimsToken;"
            )

    def _connect_via_rest_api(self) -> bool:
        """Fallback connection via Power BI REST API."""
        try:
            import msal
            import requests

            # Authenticate using MSAL
            authority = f"https://login.microsoftonline.com/{self.config.tenant_id}"

            if self.config.client_id and self.config.client_secret:
                app = msal.ConfidentialClientApplication(
                    self.config.client_id,
                    authority=authority,
                    client_credential=self.config.client_secret
                )
                scopes = ["https://analysis.windows.net/powerbi/api/.default"]
                result = app.acquire_token_for_client(scopes=scopes)
            else:
                self.logger.error("Service principal credentials required for REST API")
                return False

            if "access_token" in result:
                self._access_token = result["access_token"]
                self._connection = "REST_API"
                self.logger.info("Connected to Power BI via REST API")
                return True
            else:
                self.logger.error(f"Authentication failed: {result.get('error_description')}")
                return False

        except ImportError:
            self.logger.error("msal package required. Install with: pip install msal")
            return False
        except Exception as e:
            self.logger.error(f"REST API connection failed: {e}")
            return False

    def disconnect(self) -> bool:
        """Disconnect from Power BI."""
        try:
            if self._adomd_connection:
                self._adomd_connection.close()
            self._connection = None
            self.logger.info("Disconnected from Power BI")
            return True
        except Exception as e:
            self.logger.error(f"Error disconnecting: {e}")
            return False

    def test_connection(self) -> Tuple[bool, str]:
        """Test the Power BI connection."""
        try:
            if self._adomd_connection:
                # Execute a simple DMV query
                result = self._execute_dmv("SELECT * FROM $SYSTEM.DISCOVER_SCHEMA_ROWSETS")
                return True, f"Connected via XMLA - {len(result)} schema rowsets available"
            elif self._connection == "REST_API":
                return True, "Connected via REST API"
            else:
                return False, "No active connection"
        except Exception as e:
            return False, str(e)

    def _execute_dmv(self, query: str) -> List[Dict]:
        """Execute a DMV (Dynamic Management View) query."""
        if not self._adomd_connection:
            return []

        try:
            cursor = self._adomd_connection.cursor()
            cursor.execute(query)
            columns = [col[0] for col in cursor.description]
            results = []
            for row in cursor.fetchall():
                results.append(dict(zip(columns, row)))
            return results
        except Exception as e:
            self.logger.error(f"DMV query failed: {e}")
            return []

    def extract_metadata(self) -> PowerBIRepositoryMetadata:
        """Extract all metadata from Power BI."""
        self.logger.info("Starting Power BI metadata extraction...")

        if self._adomd_connection:
            metadata = self._extract_via_xmla()
        elif self._connection == "REST_API":
            metadata = self._extract_via_rest_api()
        else:
            raise RuntimeError("No active connection")

        self.logger.info(f"Extracted: {len(metadata.datasets)} datasets, "
                        f"{len(metadata.measures)} measures")

        return metadata

    def _extract_via_xmla(self) -> PowerBIRepositoryMetadata:
        """Extract metadata using XMLA/DMV queries."""
        return PowerBIRepositoryMetadata(
            workspaces=[],  # Not available via XMLA
            reports=[],  # Not available via XMLA
            datasets=self._extract_datasets_xmla(),
            tables=self._extract_tables_xmla(),
            measures=self._extract_measures_xmla(),
            calculated_columns=self._extract_calculated_columns_xmla(),
            relationships=self._extract_relationships_xmla(),
            refresh_history=[],  # Not available via XMLA
            usage_stats=[]  # Not available via XMLA
        )

    def _extract_datasets_xmla(self) -> List[Dict]:
        """Extract dataset (model) metadata via XMLA."""
        query = """
        SELECT
            [CATALOG_NAME] AS dataset_name,
            [DESCRIPTION],
            [DATE_MODIFIED]
        FROM $SYSTEM.DBSCHEMA_CATALOGS
        """
        return self._execute_dmv(query)

    def _extract_tables_xmla(self) -> List[Dict]:
        """Extract table metadata via XMLA."""
        query = """
        SELECT
            [TABLE_CATALOG] AS dataset_name,
            [TABLE_SCHEMA],
            [TABLE_NAME],
            [TABLE_TYPE],
            [DESCRIPTION]
        FROM $SYSTEM.DBSCHEMA_TABLES
        WHERE [TABLE_TYPE] = 'TABLE'
        """
        return self._execute_dmv(query)

    def _extract_measures_xmla(self) -> List[Dict]:
        """Extract DAX measure definitions via XMLA."""
        query = """
        SELECT
            [CATALOG_NAME] AS dataset_name,
            [MEASUREGROUP_NAME] AS table_name,
            [MEASURE_NAME],
            [MEASURE_CAPTION],
            [DATA_TYPE],
            [EXPRESSION],
            [MEASURE_IS_VISIBLE],
            [DESCRIPTION]
        FROM $SYSTEM.MDSCHEMA_MEASURES
        WHERE [MEASURE_IS_VISIBLE] = true
        """
        return self._execute_dmv(query)

    def _extract_calculated_columns_xmla(self) -> List[Dict]:
        """Extract calculated column definitions via XMLA."""
        # Calculated columns appear in MDSCHEMA_HIERARCHIES or MDSCHEMA_LEVELS
        query = """
        SELECT
            [CATALOG_NAME] AS dataset_name,
            [DIMENSION_UNIQUE_NAME],
            [HIERARCHY_NAME] AS column_name,
            [HIERARCHY_CAPTION],
            [DIMENSION_TYPE],
            [HIERARCHY_IS_VISIBLE]
        FROM $SYSTEM.MDSCHEMA_HIERARCHIES
        """
        return self._execute_dmv(query)

    def _extract_relationships_xmla(self) -> List[Dict]:
        """Extract table relationships via XMLA."""
        # Relationships can be inferred from dimension usage
        query = """
        SELECT
            [CATALOG_NAME] AS dataset_name,
            [CUBE_NAME],
            [MEASUREGROUP_NAME],
            [MEASUREGROUP_CARDINALITY],
            [DIMENSION_UNIQUE_NAME],
            [DIMENSION_CARDINALITY],
            [DIMENSION_IS_VISIBLE]
        FROM $SYSTEM.MDSCHEMA_MEASUREGROUP_DIMENSIONS
        """
        return self._execute_dmv(query)

    def _extract_via_rest_api(self) -> PowerBIRepositoryMetadata:
        """Extract metadata using Power BI REST API."""
        import requests

        headers = {
            "Authorization": f"Bearer {self._access_token}",
            "Content-Type": "application/json"
        }

        base_url = "https://api.powerbi.com/v1.0/myorg"

        # Get workspaces
        workspaces = self._api_get(f"{base_url}/groups", headers)

        # Get datasets from each workspace
        all_datasets = []
        all_tables = []
        all_measures = []

        for ws in workspaces.get('value', []):
            ws_id = ws['id']

            # Get datasets
            datasets = self._api_get(f"{base_url}/groups/{ws_id}/datasets", headers)
            for ds in datasets.get('value', []):
                ds['workspace_id'] = ws_id
                ds['workspace_name'] = ws['name']
                all_datasets.append(ds)

                # Get tables for each dataset (requires enhanced metadata)
                if ds.get('isRefreshable'):
                    tables = self._api_get(
                        f"{base_url}/groups/{ws_id}/datasets/{ds['id']}/tables",
                        headers
                    )
                    for tbl in tables.get('value', []):
                        tbl['dataset_id'] = ds['id']
                        all_tables.append(tbl)

        return PowerBIRepositoryMetadata(
            workspaces=workspaces.get('value', []),
            reports=self._extract_reports_api(workspaces.get('value', []), headers, base_url),
            datasets=all_datasets,
            tables=all_tables,
            measures=all_measures,
            calculated_columns=[],
            relationships=[],
            refresh_history=self._extract_refresh_history_api(all_datasets, headers, base_url),
            usage_stats=[]
        )

    def _api_get(self, url: str, headers: Dict) -> Dict:
        """Make a GET request to Power BI API."""
        import requests
        try:
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            self.logger.error(f"API request failed: {e}")
            return {}

    def _extract_reports_api(self, workspaces: List[Dict], headers: Dict, base_url: str) -> List[Dict]:
        """Extract reports from all workspaces."""
        all_reports = []
        for ws in workspaces:
            reports = self._api_get(f"{base_url}/groups/{ws['id']}/reports", headers)
            for report in reports.get('value', []):
                report['workspace_id'] = ws['id']
                report['workspace_name'] = ws['name']
                all_reports.append(report)
        return all_reports

    def _extract_refresh_history_api(self, datasets: List[Dict], headers: Dict, base_url: str) -> List[Dict]:
        """Extract refresh history for datasets."""
        all_history = []
        for ds in datasets:
            if ds.get('isRefreshable'):
                history = self._api_get(
                    f"{base_url}/groups/{ds['workspace_id']}/datasets/{ds['id']}/refreshes",
                    headers
                )
                for entry in history.get('value', []):
                    entry['dataset_id'] = ds['id']
                    entry['dataset_name'] = ds.get('name')
                    all_history.append(entry)
        return all_history


# =============================================================================
# POWER BI AZURE SQL DATABASE CONNECTOR
# =============================================================================

class PowerBIAzureSQLConnector(BaseBIConnector):
    """
    Connector for Power BI metadata stored in Azure SQL Database.

    Some organizations store Power BI metadata in Azure SQL for:
    - Custom metadata catalog
    - Extended lineage tracking
    - Governance and compliance
    - Integration with other tools

    This connector queries that metadata store.
    """

    def __init__(self, config: BIConnectionConfig):
        super().__init__(config)
        self._cursor = None

    def connect(self) -> bool:
        """Connect to Azure SQL Database."""
        try:
            import pyodbc

            # Build connection string for Azure SQL
            conn_str = (
                f"DRIVER={{ODBC Driver 18 for SQL Server}};"
                f"SERVER={self.config.host};"
                f"DATABASE={self.config.database};"
                f"UID={self.config.username};"
                f"PWD={self.config.password};"
                f"Encrypt=yes;TrustServerCertificate=no;"
            )

            self._connection = pyodbc.connect(conn_str, timeout=self.config.timeout_seconds)
            self._cursor = self._connection.cursor()

            self.logger.info(f"Connected to Azure SQL at {self.config.host}")
            return True

        except ImportError:
            self.logger.error("pyodbc package required. Install with: pip install pyodbc")
            return False
        except Exception as e:
            self.logger.error(f"Failed to connect to Azure SQL: {e}")
            return False

    def disconnect(self) -> bool:
        """Disconnect from Azure SQL."""
        try:
            if self._cursor:
                self._cursor.close()
            if self._connection:
                self._connection.close()
            self.logger.info("Disconnected from Azure SQL")
            return True
        except Exception as e:
            self.logger.error(f"Error disconnecting: {e}")
            return False

    def test_connection(self) -> Tuple[bool, str]:
        """Test the Azure SQL connection."""
        try:
            self._cursor.execute("SELECT @@VERSION")
            version = self._cursor.fetchone()
            return True, f"Connected to SQL Server: {version[0][:50]}..."
        except Exception as e:
            return False, str(e)

    def extract_metadata(self) -> PowerBIRepositoryMetadata:
        """Extract metadata from Azure SQL (custom schema)."""
        # This would depend on the specific schema used by the organization
        # Providing a generic implementation
        self.logger.info("Starting Power BI metadata extraction from Azure SQL...")

        return PowerBIRepositoryMetadata(
            workspaces=self._extract_workspaces(),
            reports=self._extract_reports(),
            datasets=self._extract_datasets(),
            tables=self._extract_tables(),
            measures=self._extract_measures(),
            calculated_columns=self._extract_calculated_columns(),
            relationships=self._extract_relationships(),
            refresh_history=self._extract_refresh_history(),
            usage_stats=self._extract_usage_stats()
        )

    def _execute_query(self, query: str) -> List[Dict]:
        """Execute a query and return results."""
        try:
            self._cursor.execute(query)
            columns = [col[0] for col in self._cursor.description]
            return [dict(zip(columns, row)) for row in self._cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Query failed: {e}")
            return []

    def _extract_workspaces(self) -> List[Dict]:
        """Extract workspace metadata (if table exists)."""
        query = """
        SELECT TOP 1 * FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_NAME = 'pbi_workspaces'
        """
        if self._execute_query(query):
            return self._execute_query("SELECT * FROM pbi_workspaces")
        return []

    def _extract_reports(self) -> List[Dict]:
        """Extract report metadata."""
        query = """
        SELECT TOP 1 * FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_NAME = 'pbi_reports'
        """
        if self._execute_query(query):
            return self._execute_query("SELECT * FROM pbi_reports")
        return []

    def _extract_datasets(self) -> List[Dict]:
        """Extract dataset metadata."""
        query = """
        SELECT TOP 1 * FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_NAME = 'pbi_datasets'
        """
        if self._execute_query(query):
            return self._execute_query("SELECT * FROM pbi_datasets")
        return []

    def _extract_tables(self) -> List[Dict]:
        """Extract table metadata."""
        query = """
        SELECT TOP 1 * FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_NAME = 'pbi_tables'
        """
        if self._execute_query(query):
            return self._execute_query("SELECT * FROM pbi_tables")
        return []

    def _extract_measures(self) -> List[Dict]:
        """Extract DAX measure definitions."""
        query = """
        SELECT TOP 1 * FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_NAME = 'pbi_measures'
        """
        if self._execute_query(query):
            return self._execute_query("""
                SELECT
                    measure_id,
                    measure_name,
                    table_name,
                    expression AS formula,
                    description,
                    format_string,
                    is_hidden,
                    created_at,
                    updated_at
                FROM pbi_measures
            """)
        return []

    def _extract_calculated_columns(self) -> List[Dict]:
        """Extract calculated column definitions."""
        query = """
        SELECT TOP 1 * FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_NAME = 'pbi_calculated_columns'
        """
        if self._execute_query(query):
            return self._execute_query("SELECT * FROM pbi_calculated_columns")
        return []

    def _extract_relationships(self) -> List[Dict]:
        """Extract relationships."""
        query = """
        SELECT TOP 1 * FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_NAME = 'pbi_relationships'
        """
        if self._execute_query(query):
            return self._execute_query("SELECT * FROM pbi_relationships")
        return []

    def _extract_refresh_history(self) -> List[Dict]:
        """Extract refresh history."""
        query = """
        SELECT TOP 1 * FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_NAME = 'pbi_refresh_history'
        """
        if self._execute_query(query):
            return self._execute_query("SELECT TOP 1000 * FROM pbi_refresh_history ORDER BY refresh_date DESC")
        return []

    def _extract_usage_stats(self) -> List[Dict]:
        """Extract usage statistics."""
        query = """
        SELECT TOP 1 * FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_NAME = 'pbi_usage_stats'
        """
        if self._execute_query(query):
            return self._execute_query("SELECT TOP 5000 * FROM pbi_usage_stats ORDER BY event_date DESC")
        return []


# =============================================================================
# UNIFIED BI METADATA DISCOVERY
# =============================================================================

class BIMetadataDiscoveryService:
    """
    Unified service for BI metadata discovery across platforms.

    Supports multiple connection methods:
    - Tableau: PostgreSQL repository or REST API
    - Power BI: XMLA endpoint, REST API, or Azure SQL

    Provides a consistent interface for the BI Parser Utility.
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.logger = logging.getLogger(f"{__name__}.BIMetadataDiscoveryService")
        self._connectors: Dict[str, BaseBIConnector] = {}

    def register_connector(self, name: str, connector: BaseBIConnector):
        """Register a BI connector."""
        self._connectors[name] = connector
        self.logger.info(f"Registered connector: {name}")

    def discover_from_tableau_postgres(
        self,
        host: str,
        port: int = 8060,
        database: str = "workgroup",
        username: str = "readonly",
        password: str = "",
        **kwargs
    ) -> TableauRepositoryMetadata:
        """
        Discover metadata from Tableau PostgreSQL repository.

        Args:
            host: Tableau Server hostname
            port: PostgreSQL port (default 8060)
            database: Database name (default 'workgroup')
            username: Database username
            password: Database password

        Returns:
            TableauRepositoryMetadata with all discovered metadata
        """
        config = BIConnectionConfig(
            connection_type=BIConnectionType.TABLEAU_POSTGRES,
            host=host,
            port=port,
            database=database,
            username=username,
            password=password,
            **kwargs
        )

        connector = TableauPostgresConnector(config)

        with connector.connection_context():
            success, message = connector.test_connection()
            if not success:
                raise ConnectionError(f"Tableau PostgreSQL connection failed: {message}")

            return connector.extract_metadata()

    def discover_from_powerbi_xmla(
        self,
        workspace_name: str,
        tenant_id: str,
        client_id: str,
        client_secret: str,
        **kwargs
    ) -> PowerBIRepositoryMetadata:
        """
        Discover metadata from Power BI XMLA endpoint.

        Args:
            workspace_name: Power BI workspace name
            tenant_id: Azure AD tenant ID
            client_id: Service principal client ID
            client_secret: Service principal client secret

        Returns:
            PowerBIRepositoryMetadata with all discovered metadata
        """
        config = BIConnectionConfig(
            connection_type=BIConnectionType.POWERBI_XMLA,
            host="api.powerbi.com",
            port=443,
            database=workspace_name,
            tenant_id=tenant_id,
            client_id=client_id,
            client_secret=client_secret,
            **kwargs
        )

        connector = PowerBIXMLAConnector(config)

        with connector.connection_context():
            success, message = connector.test_connection()
            if not success:
                raise ConnectionError(f"Power BI XMLA connection failed: {message}")

            return connector.extract_metadata()

    def discover_from_powerbi_azure_sql(
        self,
        host: str,
        database: str,
        username: str,
        password: str,
        **kwargs
    ) -> PowerBIRepositoryMetadata:
        """
        Discover metadata from Power BI Azure SQL Database.

        Args:
            host: Azure SQL server hostname
            database: Database name
            username: Database username
            password: Database password

        Returns:
            PowerBIRepositoryMetadata with all discovered metadata
        """
        config = BIConnectionConfig(
            connection_type=BIConnectionType.POWERBI_AZURE_SQL,
            host=host,
            port=1433,
            database=database,
            username=username,
            password=password,
            **kwargs
        )

        connector = PowerBIAzureSQLConnector(config)

        with connector.connection_context():
            success, message = connector.test_connection()
            if not success:
                raise ConnectionError(f"Power BI Azure SQL connection failed: {message}")

            return connector.extract_metadata()

    def convert_to_bi_parser_format(
        self,
        metadata: Any
    ) -> Dict[str, Any]:
        """
        Convert repository metadata to BI Parser format.

        This allows direct integration with the BIParserUtility.
        """
        if isinstance(metadata, TableauRepositoryMetadata):
            return self._convert_tableau_metadata(metadata)
        elif isinstance(metadata, PowerBIRepositoryMetadata):
            return self._convert_powerbi_metadata(metadata)
        else:
            raise ValueError(f"Unknown metadata type: {type(metadata)}")

    def _convert_tableau_metadata(self, metadata: TableauRepositoryMetadata) -> Dict[str, Any]:
        """Convert Tableau repository metadata to BI Parser format."""
        workbooks = []
        for wb in metadata.workbooks:
            workbooks.append({
                'id': wb.get('workbook_id'),
                'name': wb.get('workbook_name'),
                'owner': {'name': wb.get('owner_name'), 'email': wb.get('owner_email')},
                'project_name': wb.get('project_name'),
                'created_at': wb.get('created_at'),
                'updated_at': wb.get('updated_at')
            })

        datasets = []
        for ds in metadata.datasources:
            datasets.append({
                'id': ds.get('datasource_id'),
                'name': ds.get('datasource_name'),
                'tables': [{'name': ds.get('source_table')}] if ds.get('source_table') else []
            })

        # Convert calculated fields to the format expected by BI Parser
        calculated_fields = []
        for cf in metadata.calculated_fields:
            calculated_fields.append({
                'field_id': cf.get('field_id'),
                'field_name': cf.get('field_name'),
                'field_caption': cf.get('caption'),
                'calculation_type': cf.get('calculation_type', 'SIMPLE'),
                'formula': cf.get('formula'),
                'data_type': cf.get('datatype'),
                'referenced_fields': self._extract_field_references(cf.get('formula', '')),
                'datasource': cf.get('datasource_name'),
                'source_platform': 'TABLEAU'
            })

        return {
            'platform': 'TABLEAU',
            'workbooks': workbooks,
            'datasets': datasets,
            'calculated_fields': calculated_fields,
            'extraction_timestamp': metadata.extraction_timestamp.isoformat()
        }

    def _convert_powerbi_metadata(self, metadata: PowerBIRepositoryMetadata) -> Dict[str, Any]:
        """Convert Power BI repository metadata to BI Parser format."""
        reports = []
        for rpt in metadata.reports:
            reports.append({
                'id': rpt.get('id'),
                'name': rpt.get('name'),
                'workspace_id': rpt.get('workspace_id'),
                'workspace_name': rpt.get('workspace_name')
            })

        datasets = []
        for ds in metadata.datasets:
            datasets.append({
                'id': ds.get('id'),
                'name': ds.get('name'),
                'workspace_id': ds.get('workspace_id'),
                'tables': [{'name': t.get('name')} for t in metadata.tables if t.get('dataset_id') == ds.get('id')]
            })

        # Convert measures to calculated fields format
        calculated_fields = []
        for m in metadata.measures:
            calculated_fields.append({
                'field_id': f"DAX_{m.get('MEASURE_NAME', '')}",
                'field_name': m.get('MEASURE_NAME'),
                'field_caption': m.get('MEASURE_CAPTION'),
                'calculation_type': 'DAX_MEASURE',
                'formula': m.get('EXPRESSION'),
                'data_type': m.get('DATA_TYPE'),
                'referenced_fields': self._extract_dax_references(m.get('EXPRESSION', '')),
                'datasource': m.get('dataset_name'),
                'source_platform': 'POWER_BI'
            })

        return {
            'platform': 'POWER_BI',
            'reports': reports,
            'datasets': datasets,
            'calculated_fields': calculated_fields,
            'extraction_timestamp': metadata.extraction_timestamp.isoformat()
        }

    def _extract_field_references(self, formula: str) -> List[str]:
        """Extract field references from Tableau formula."""
        import re
        if not formula:
            return []
        pattern = r'\[([^\]]+)\]'
        return list(set(re.findall(pattern, formula)))

    def _extract_dax_references(self, formula: str) -> List[str]:
        """Extract field references from DAX formula."""
        import re
        if not formula:
            return []
        # Match 'Table'[Column] or [Column] patterns
        pattern = r"'([^']+)'\[([^\]]+)\]|\[([^\]]+)\]"
        matches = re.findall(pattern, formula)
        refs = []
        for match in matches:
            if match[0] and match[1]:
                refs.append(f"{match[0]}[{match[1]}]")
            elif match[2]:
                refs.append(match[2])
        return list(set(refs))


# Factory functions for easy instantiation
def create_tableau_postgres_connector(
    host: str,
    port: int = 8060,
    database: str = "workgroup",
    username: str = "readonly",
    password: str = "",
    **kwargs
) -> TableauPostgresConnector:
    """Create a Tableau PostgreSQL connector."""
    config = BIConnectionConfig(
        connection_type=BIConnectionType.TABLEAU_POSTGRES,
        host=host,
        port=port,
        database=database,
        username=username,
        password=password,
        **kwargs
    )
    return TableauPostgresConnector(config)


def create_powerbi_xmla_connector(
    workspace_name: str,
    tenant_id: str,
    client_id: str,
    client_secret: str,
    **kwargs
) -> PowerBIXMLAConnector:
    """Create a Power BI XMLA connector."""
    config = BIConnectionConfig(
        connection_type=BIConnectionType.POWERBI_XMLA,
        host="api.powerbi.com",
        port=443,
        database=workspace_name,
        tenant_id=tenant_id,
        client_id=client_id,
        client_secret=client_secret,
        **kwargs
    )
    return PowerBIXMLAConnector(config)


def create_powerbi_azure_sql_connector(
    host: str,
    database: str,
    username: str,
    password: str,
    **kwargs
) -> PowerBIAzureSQLConnector:
    """Create a Power BI Azure SQL connector."""
    config = BIConnectionConfig(
        connection_type=BIConnectionType.POWERBI_AZURE_SQL,
        host=host,
        port=1433,
        database=database,
        username=username,
        password=password,
        **kwargs
    )
    return PowerBIAzureSQLConnector(config)
