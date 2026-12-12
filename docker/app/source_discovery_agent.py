"""
NiData Source Discovery Agent
Trigger-based agent that crawls submitted metadata and suggests source connections
or requests samples to fill gaps.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum
import json
import uuid
import logging

# Setup logging
logger = logging.getLogger(__name__)


class DiscoveryType(Enum):
    """Types of discovery operations."""
    AUTO_DISCOVER = "AUTO_DISCOVER"
    SAMPLE_REQUEST = "SAMPLE_REQUEST"
    MANUAL_UPLOAD = "MANUAL_UPLOAD"
    METADATA_CRAWL = "METADATA_CRAWL"


class SuggestionAction(Enum):
    """Actions suggested by the discovery agent."""
    ADD_AS_SOURCE = "ADD_AS_SOURCE"
    ADD_COLUMNS = "ADD_COLUMNS"
    DEFINE_PK = "DEFINE_PK"
    DEFINE_FK = "DEFINE_FK"
    REQUEST_SAMPLE = "REQUEST_SAMPLE"
    CONNECT_AND_SCAN = "CONNECT_AND_SCAN"
    REVIEW = "REVIEW"
    IGNORE = "IGNORE"


class DiscoveryStatus(Enum):
    """Status of a discovery operation."""
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    AWAITING_INPUT = "AWAITING_INPUT"


@dataclass
class DiscoveredObject:
    """A discovered metadata object."""
    object_type: str  # TABLE, COLUMN, RELATIONSHIP
    object_name: str
    metadata: Dict[str, Any]
    suggested_action: SuggestionAction
    confidence_score: float  # 0-100
    reasoning: str


@dataclass
class SampleRequest:
    """A request for sample data from the user."""
    request_id: str
    sample_type: str  # SQL_QUERY, DDL_EXPORT, SAMPLE_FILE
    title: str
    instruction: str
    template: Optional[str] = None
    system_name: Optional[str] = None
    table_name: Optional[str] = None


@dataclass
class Gap:
    """An identified gap in the metadata."""
    gap_type: str
    source_name: str
    description: str
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW
    suggested_fix: str


@dataclass
class DiscoveryResult:
    """Results from a discovery operation."""
    discovery_id: str
    status: DiscoveryStatus
    gaps: List[Gap]
    discovered_objects: List[DiscoveredObject]
    sample_requests: List[SampleRequest]
    suggestions: List[Dict]
    timestamp: datetime


class SourceDiscoveryAgent:
    """
    Trigger-based agent that analyzes submitted metadata and:
    1. Identifies gaps in source definitions
    2. Suggests source connections
    3. Requests samples when auto-discovery is not possible
    4. Crawls metadata from connected sources
    """

    # Supported connection types for auto-discovery
    DISCOVERABLE_SOURCES = {
        'SQL_SERVER': {
            'discovery_method': 'information_schema',
            'can_auto_discover': True
        },
        'POSTGRESQL': {
            'discovery_method': 'information_schema',
            'can_auto_discover': True
        },
        'MYSQL': {
            'discovery_method': 'information_schema',
            'can_auto_discover': True
        },
        'ORACLE': {
            'discovery_method': 'all_tables',
            'can_auto_discover': True
        },
        'SNOWFLAKE': {
            'discovery_method': 'information_schema',
            'can_auto_discover': True
        },
        'DATABRICKS': {
            'discovery_method': 'unity_catalog',
            'can_auto_discover': True
        },
        'TABLEAU': {
            'discovery_method': 'rest_api',
            'can_auto_discover': True
        },
        'POWERBI': {
            'discovery_method': 'rest_api',
            'can_auto_discover': True
        },
        'API': {
            'discovery_method': 'schema_endpoint',
            'can_auto_discover': False
        },
        'FILE_SYSTEM': {
            'discovery_method': 'file_scan',
            'can_auto_discover': False
        }
    }

    # Gap detection rules
    GAP_RULES = [
        {
            'name': 'no_tables_defined',
            'check': lambda s: len(s.get('tables', [])) == 0,
            'severity': 'HIGH',
            'description': 'No tables defined for source system',
            'fix': 'Connect to source or upload sample data to discover tables'
        },
        {
            'name': 'no_columns_defined',
            'check': lambda t: len(t.get('columns', [])) == 0,
            'severity': 'HIGH',
            'description': 'No columns defined for table',
            'fix': 'Upload DDL or sample data to discover column definitions'
        },
        {
            'name': 'no_primary_key',
            'check': lambda t: not any(c.get('is_primary_key') for c in t.get('columns', [])),
            'severity': 'CRITICAL',
            'description': 'No primary key defined',
            'fix': 'Identify and mark primary key column(s)'
        },
        {
            'name': 'missing_data_types',
            'check': lambda c: not c.get('data_type'),
            'severity': 'MEDIUM',
            'description': 'Data type not specified for column',
            'fix': 'Specify data type for column'
        }
    ]

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize the Source Discovery Agent.

        Args:
            config: Optional configuration dictionary
        """
        self.config = config or {}
        self.llm_client = None  # Would be initialized with LLM config

        # Try to import LLM client
        try:
            from agent_orchestration import BaseAgent
            self.base_agent_available = True
        except ImportError:
            self.base_agent_available = False
            logger.warning("Agent orchestration module not available")

    def analyze_metadata(self, use_case_data: Dict[str, Any]) -> DiscoveryResult:
        """
        Analyze submitted metadata and identify gaps/suggestions.

        Args:
            use_case_data: Dictionary containing all use case form data

        Returns:
            DiscoveryResult with gaps, suggestions, and sample requests
        """
        discovery_id = str(uuid.uuid4())
        gaps = []
        discovered_objects = []
        sample_requests = []
        suggestions = []

        source_systems = use_case_data.get('source_systems', [])

        # Analyze each source system
        for source in source_systems:
            # Check for gaps
            source_gaps = self._check_source_gaps(source)
            gaps.extend(source_gaps)

            # Determine if we can auto-discover
            connection_type = source.get('connection_type', 'UNKNOWN').upper()
            source_config = self.DISCOVERABLE_SOURCES.get(connection_type, {})

            if source_config.get('can_auto_discover', False):
                # Generate auto-discovery suggestion
                suggestions.append({
                    'type': 'AUTO_DISCOVER',
                    'source': source.get('system_name'),
                    'action': SuggestionAction.CONNECT_AND_SCAN.value,
                    'description': f"Auto-discover tables from {source.get('system_name')}",
                    'method': source_config.get('discovery_method')
                })
            else:
                # Generate sample request
                sample_req = self._create_sample_request(source)
                sample_requests.append(sample_req)

        # Use LLM to suggest additional sources based on use case description
        if self.base_agent_available and use_case_data.get('description'):
            llm_suggestions = self._get_llm_suggestions(use_case_data)
            suggestions.extend(llm_suggestions)

        # Check for relationship gaps
        relationship_gaps = self._check_relationship_gaps(source_systems)
        gaps.extend(relationship_gaps)

        return DiscoveryResult(
            discovery_id=discovery_id,
            status=DiscoveryStatus.COMPLETED,
            gaps=gaps,
            discovered_objects=discovered_objects,
            sample_requests=sample_requests,
            suggestions=suggestions,
            timestamp=datetime.now()
        )

    def _check_source_gaps(self, source: Dict) -> List[Gap]:
        """Check a source system for gaps."""
        gaps = []
        system_name = source.get('system_name', 'Unknown')

        # Check system-level gaps
        if not source.get('tables', []):
            gaps.append(Gap(
                gap_type='no_tables_defined',
                source_name=system_name,
                description=f'No tables defined for {system_name}',
                severity='HIGH',
                suggested_fix='Connect to source or upload sample data to discover tables'
            ))
            return gaps  # Can't check further without tables

        # Check table-level gaps
        for table in source.get('tables', []):
            table_name = table.get('table_name', 'Unknown')

            # No columns
            if not table.get('columns', []):
                gaps.append(Gap(
                    gap_type='no_columns_defined',
                    source_name=f"{system_name}.{table_name}",
                    description=f'No columns defined for {table_name}',
                    severity='HIGH',
                    suggested_fix='Upload DDL or sample data to discover columns'
                ))
                continue

            # No primary key
            pk_columns = [c for c in table.get('columns', []) if c.get('is_primary_key')]
            if not pk_columns:
                gaps.append(Gap(
                    gap_type='no_primary_key',
                    source_name=f"{system_name}.{table_name}",
                    description=f'No primary key defined for {table_name}',
                    severity='CRITICAL',
                    suggested_fix='Identify and mark primary key column(s)'
                ))

            # Check column-level gaps
            for column in table.get('columns', []):
                if not column.get('data_type'):
                    gaps.append(Gap(
                        gap_type='missing_data_type',
                        source_name=f"{system_name}.{table_name}.{column.get('column_name', 'Unknown')}",
                        description=f'Data type not specified',
                        severity='MEDIUM',
                        suggested_fix='Specify data type for column'
                    ))

        return gaps

    def _check_relationship_gaps(self, source_systems: List[Dict]) -> List[Gap]:
        """Check for relationship gaps across source systems."""
        gaps = []
        all_tables = {}
        all_fks = []

        # Collect all tables and FKs
        for source in source_systems:
            for table in source.get('tables', []):
                table_name = table.get('table_name', '')
                all_tables[table_name.lower()] = {
                    'source': source.get('system_name'),
                    'table': table_name
                }

                for column in table.get('columns', []):
                    if column.get('is_foreign_key'):
                        all_fks.append({
                            'source_table': table_name,
                            'column': column.get('column_name'),
                            'references_table': column.get('references_table'),
                            'references_column': column.get('references_column')
                        })

        # Check FK references
        for fk in all_fks:
            ref_table = fk.get('references_table', '').lower()
            if ref_table and ref_table not in all_tables:
                gaps.append(Gap(
                    gap_type='fk_reference_missing',
                    source_name=f"{fk['source_table']}.{fk['column']}",
                    description=f"FK references table '{fk['references_table']}' which is not defined",
                    severity='HIGH',
                    suggested_fix=f"Add table '{fk['references_table']}' to source systems or correct the reference"
                ))

        return gaps

    def _create_sample_request(self, source: Dict) -> SampleRequest:
        """Create a sample data request for a source system."""
        system_name = source.get('system_name', 'Unknown')
        connection_type = source.get('connection_type', 'UNKNOWN').upper()

        if connection_type in ['SQL_SERVER', 'POSTGRESQL', 'MYSQL', 'ORACLE']:
            return SampleRequest(
                request_id=str(uuid.uuid4()),
                sample_type='SQL_QUERY',
                title=f'SQL Query Output for {system_name}',
                instruction=f"Please run the following query on {system_name} and upload the results (CSV/Excel):",
                template=f"""-- Replace 'your_table' with actual table name
SELECT TOP 100 *
FROM {source.get('database_name', 'your_database')}.{source.get('schema_name', 'dbo')}.your_table

-- Or get table structure:
SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_DEFAULT
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME = 'your_table'
""",
                system_name=system_name
            )

        elif connection_type == 'FILE_SYSTEM':
            return SampleRequest(
                request_id=str(uuid.uuid4()),
                sample_type='SAMPLE_FILE',
                title=f'Sample File for {system_name}',
                instruction='Please upload a sample file with headers (CSV, Excel, or JSON):',
                template=None,
                system_name=system_name
            )

        elif connection_type in ['API', 'REST']:
            return SampleRequest(
                request_id=str(uuid.uuid4()),
                sample_type='API_SCHEMA',
                title=f'API Schema for {system_name}',
                instruction='Please provide the API response schema (OpenAPI/Swagger JSON or sample response):',
                template="""-- Provide one of:
-- 1. OpenAPI/Swagger specification URL
-- 2. Sample API response (JSON)
-- 3. API documentation link
""",
                system_name=system_name
            )

        else:
            return SampleRequest(
                request_id=str(uuid.uuid4()),
                sample_type='DDL_EXPORT',
                title=f'DDL Export for {system_name}',
                instruction=f'Please export the table DDL from {system_name}:',
                template="""-- Provide CREATE TABLE statements or equivalent schema definition
CREATE TABLE your_table (
    column1 VARCHAR(100),
    column2 INT,
    PRIMARY KEY (column1)
);
""",
                system_name=system_name
            )

    def _get_llm_suggestions(self, use_case_data: Dict) -> List[Dict]:
        """Use LLM to suggest additional sources based on use case description."""
        suggestions = []

        # This would integrate with the agent_orchestration module
        # For now, return rule-based suggestions

        description = use_case_data.get('description', '').lower()
        domain = use_case_data.get('business_domain_code', '').upper()

        # Rule-based suggestions based on common patterns
        if 'customer' in description:
            suggestions.append({
                'type': 'POTENTIAL_SOURCE',
                'action': SuggestionAction.REVIEW.value,
                'description': 'Consider including CRM system for customer data',
                'confidence': 0.7
            })

        if 'transaction' in description or 'payment' in description:
            suggestions.append({
                'type': 'POTENTIAL_SOURCE',
                'action': SuggestionAction.REVIEW.value,
                'description': 'Consider including core banking/payment system',
                'confidence': 0.8
            })

        if domain in ['FINANCE', 'TREASURY']:
            suggestions.append({
                'type': 'POTENTIAL_SOURCE',
                'action': SuggestionAction.REVIEW.value,
                'description': 'Consider including GL/ERP system for financial data',
                'confidence': 0.75
            })

        if 'report' in description or 'dashboard' in description:
            suggestions.append({
                'type': 'POTENTIAL_SOURCE',
                'action': SuggestionAction.REVIEW.value,
                'description': 'Consider extracting metadata from existing Tableau/PowerBI reports',
                'confidence': 0.6
            })

        return suggestions

    def discover_from_connection(
        self,
        connection_params: Dict[str, Any]
    ) -> List[DiscoveredObject]:
        """
        Attempt to discover metadata from a database connection.

        Args:
            connection_params: Connection parameters (host, port, database, etc.)

        Returns:
            List of discovered objects
        """
        discovered = []
        connection_type = connection_params.get('type', '').upper()

        if connection_type in ['SQL_SERVER', 'POSTGRESQL', 'MYSQL']:
            discovered = self._discover_from_rdbms(connection_params)
        elif connection_type == 'TABLEAU':
            discovered = self._discover_from_tableau(connection_params)
        elif connection_type == 'DATABRICKS':
            discovered = self._discover_from_databricks(connection_params)

        return discovered

    def _discover_from_rdbms(self, params: Dict) -> List[DiscoveredObject]:
        """Discover tables and columns from RDBMS using INFORMATION_SCHEMA."""
        discovered = []

        # This would actually connect to the database
        # For now, return placeholder showing the structure

        query = """
        SELECT
            TABLE_SCHEMA,
            TABLE_NAME,
            COLUMN_NAME,
            DATA_TYPE,
            IS_NULLABLE,
            COLUMN_DEFAULT,
            CHARACTER_MAXIMUM_LENGTH
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA NOT IN ('information_schema', 'pg_catalog', 'sys')
        ORDER BY TABLE_SCHEMA, TABLE_NAME, ORDINAL_POSITION
        """

        # Placeholder - would execute query and parse results
        logger.info(f"Would execute: {query}")

        return discovered

    def _discover_from_tableau(self, params: Dict) -> List[DiscoveredObject]:
        """Discover metadata from Tableau server."""
        discovered = []

        # Would use tableau_integration module
        try:
            from tableau_integration import TableauIntegration
            tableau = TableauIntegration(params)

            workbooks = tableau.get_workbooks()
            for wb in workbooks:
                discovered.append(DiscoveredObject(
                    object_type='WORKBOOK',
                    object_name=wb.get('name'),
                    metadata=wb,
                    suggested_action=SuggestionAction.REVIEW,
                    confidence_score=0.9,
                    reasoning='Discovered from Tableau server'
                ))

        except ImportError:
            logger.warning("Tableau integration module not available")

        return discovered

    def _discover_from_databricks(self, params: Dict) -> List[DiscoveredObject]:
        """Discover tables from Databricks Unity Catalog."""
        discovered = []

        # Would use Databricks SDK
        query = """
        SELECT
            table_catalog,
            table_schema,
            table_name,
            table_type,
            comment
        FROM system.information_schema.tables
        WHERE table_schema NOT IN ('information_schema')
        """

        logger.info(f"Would execute in Databricks: {query}")

        return discovered

    def parse_uploaded_sample(
        self,
        file_content: bytes,
        file_type: str
    ) -> List[DiscoveredObject]:
        """
        Parse uploaded sample file to discover schema.

        Args:
            file_content: Raw file bytes
            file_type: Type of file (csv, excel, json, ddl)

        Returns:
            List of discovered objects from the file
        """
        discovered = []

        if file_type in ['csv', 'excel']:
            discovered = self._parse_tabular_sample(file_content, file_type)
        elif file_type == 'json':
            discovered = self._parse_json_sample(file_content)
        elif file_type == 'ddl':
            discovered = self._parse_ddl(file_content)

        return discovered

    def _parse_tabular_sample(
        self,
        content: bytes,
        file_type: str
    ) -> List[DiscoveredObject]:
        """Parse CSV or Excel file to infer schema."""
        discovered = []

        try:
            import pandas as pd
            import io

            if file_type == 'csv':
                df = pd.read_csv(io.BytesIO(content), nrows=100)
            else:
                df = pd.read_excel(io.BytesIO(content), nrows=100)

            # Discover columns
            for col in df.columns:
                dtype = str(df[col].dtype)

                # Map pandas dtype to SQL type
                sql_type = self._map_dtype_to_sql(dtype)

                discovered.append(DiscoveredObject(
                    object_type='COLUMN',
                    object_name=col,
                    metadata={
                        'data_type': sql_type,
                        'pandas_dtype': dtype,
                        'nullable': df[col].isna().any(),
                        'sample_values': df[col].dropna().head(3).tolist()
                    },
                    suggested_action=SuggestionAction.ADD_COLUMNS,
                    confidence_score=0.85,
                    reasoning=f'Inferred from sample data ({dtype})'
                ))

            # Try to identify potential PK
            for col in df.columns:
                if df[col].is_unique and not df[col].isna().any():
                    # Update the discovered object to suggest as PK
                    for obj in discovered:
                        if obj.object_name == col:
                            obj.suggested_action = SuggestionAction.DEFINE_PK
                            obj.confidence_score = 0.7
                            obj.reasoning = 'Column has unique values - potential primary key'

        except Exception as e:
            logger.error(f"Error parsing tabular file: {e}")

        return discovered

    def _parse_json_sample(self, content: bytes) -> List[DiscoveredObject]:
        """Parse JSON sample to infer schema."""
        discovered = []

        try:
            data = json.loads(content.decode('utf-8'))

            if isinstance(data, list) and len(data) > 0:
                sample = data[0]
            elif isinstance(data, dict):
                sample = data
            else:
                return discovered

            # Discover fields from JSON structure
            discovered.extend(self._extract_json_fields(sample, ''))

        except Exception as e:
            logger.error(f"Error parsing JSON: {e}")

        return discovered

    def _extract_json_fields(self, obj: Any, prefix: str) -> List[DiscoveredObject]:
        """Recursively extract fields from JSON object."""
        discovered = []

        if isinstance(obj, dict):
            for key, value in obj.items():
                field_name = f"{prefix}.{key}" if prefix else key

                if isinstance(value, dict):
                    discovered.extend(self._extract_json_fields(value, field_name))
                elif isinstance(value, list):
                    if len(value) > 0 and isinstance(value[0], dict):
                        discovered.extend(self._extract_json_fields(value[0], field_name))
                    else:
                        discovered.append(DiscoveredObject(
                            object_type='COLUMN',
                            object_name=field_name,
                            metadata={'data_type': 'ARRAY', 'json_type': type(value).__name__},
                            suggested_action=SuggestionAction.ADD_COLUMNS,
                            confidence_score=0.8,
                            reasoning='Inferred from JSON structure'
                        ))
                else:
                    sql_type = self._infer_sql_type_from_value(value)
                    discovered.append(DiscoveredObject(
                        object_type='COLUMN',
                        object_name=field_name,
                        metadata={'data_type': sql_type, 'json_type': type(value).__name__},
                        suggested_action=SuggestionAction.ADD_COLUMNS,
                        confidence_score=0.8,
                        reasoning='Inferred from JSON structure'
                    ))

        return discovered

    def _parse_ddl(self, content: bytes) -> List[DiscoveredObject]:
        """Parse DDL statements to extract schema."""
        discovered = []
        ddl_text = content.decode('utf-8')

        # Simple regex-based DDL parsing
        import re

        # Find CREATE TABLE statements
        table_pattern = r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`"\[]?(\w+)[`"\]]?\s*\((.*?)\)'
        matches = re.findall(table_pattern, ddl_text, re.IGNORECASE | re.DOTALL)

        for table_name, columns_str in matches:
            discovered.append(DiscoveredObject(
                object_type='TABLE',
                object_name=table_name,
                metadata={'raw_ddl': columns_str},
                suggested_action=SuggestionAction.ADD_AS_SOURCE,
                confidence_score=0.95,
                reasoning='Parsed from DDL statement'
            ))

            # Parse column definitions
            column_pattern = r'[`"\[]?(\w+)[`"\]]?\s+(\w+(?:\(\d+(?:,\s*\d+)?\))?)'
            col_matches = re.findall(column_pattern, columns_str)

            for col_name, col_type in col_matches:
                if col_name.upper() not in ['PRIMARY', 'FOREIGN', 'UNIQUE', 'KEY', 'CONSTRAINT']:
                    discovered.append(DiscoveredObject(
                        object_type='COLUMN',
                        object_name=f"{table_name}.{col_name}",
                        metadata={'data_type': col_type},
                        suggested_action=SuggestionAction.ADD_COLUMNS,
                        confidence_score=0.95,
                        reasoning='Parsed from DDL statement'
                    ))

        return discovered

    def _map_dtype_to_sql(self, dtype: str) -> str:
        """Map pandas dtype to SQL type."""
        dtype_mapping = {
            'int64': 'BIGINT',
            'int32': 'INT',
            'float64': 'DOUBLE',
            'float32': 'FLOAT',
            'object': 'STRING',
            'bool': 'BOOLEAN',
            'datetime64': 'TIMESTAMP',
            'timedelta64': 'INTERVAL',
            'category': 'STRING'
        }
        return dtype_mapping.get(dtype, 'STRING')

    def _infer_sql_type_from_value(self, value: Any) -> str:
        """Infer SQL type from a Python value."""
        if isinstance(value, bool):
            return 'BOOLEAN'
        elif isinstance(value, int):
            return 'BIGINT'
        elif isinstance(value, float):
            return 'DOUBLE'
        elif isinstance(value, str):
            return 'STRING'
        else:
            return 'STRING'

    def to_dict(self, result: DiscoveryResult) -> Dict:
        """Convert DiscoveryResult to dictionary."""
        return {
            'discovery_id': result.discovery_id,
            'status': result.status.value,
            'timestamp': result.timestamp.isoformat(),
            'gaps': [
                {
                    'gap_type': g.gap_type,
                    'source_name': g.source_name,
                    'description': g.description,
                    'severity': g.severity,
                    'suggested_fix': g.suggested_fix
                }
                for g in result.gaps
            ],
            'discovered_objects': [
                {
                    'object_type': obj.object_type,
                    'object_name': obj.object_name,
                    'metadata': obj.metadata,
                    'suggested_action': obj.suggested_action.value,
                    'confidence_score': obj.confidence_score,
                    'reasoning': obj.reasoning
                }
                for obj in result.discovered_objects
            ],
            'sample_requests': [
                {
                    'request_id': req.request_id,
                    'sample_type': req.sample_type,
                    'title': req.title,
                    'instruction': req.instruction,
                    'template': req.template,
                    'system_name': req.system_name
                }
                for req in result.sample_requests
            ],
            'suggestions': result.suggestions
        }


# Convenience function
def discover_sources(use_case_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run source discovery on use case data.

    Args:
        use_case_data: Dictionary containing all form data

    Returns:
        Discovery results dictionary
    """
    agent = SourceDiscoveryAgent()
    result = agent.analyze_metadata(use_case_data)
    return agent.to_dict(result)
