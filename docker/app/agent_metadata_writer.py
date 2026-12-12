"""
NiData Agent Metadata Writer
Enables agents to write discovered metadata from Tableau, Power BI,
and other sources to Unity Catalog/database tables.

This module provides:
- Write capability for discovered reports, datasources, calculated fields
- Knowledge graph node and edge creation
- Audit logging for all agent writes
- Upsert logic to prevent duplicates
"""

import json
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field, asdict
import logging

logger = logging.getLogger(__name__)


@dataclass
class DiscoveredReport:
    """Represents a discovered report from Tableau/Power BI."""
    source_platform: str  # 'TABLEAU' or 'POWERBI'
    external_report_id: str
    report_name: str
    report_type: Optional[str] = None
    project_name: Optional[str] = None
    folder_path: Optional[str] = None
    owner_name: Optional[str] = None
    owner_email: Optional[str] = None
    created_date: Optional[datetime] = None
    modified_date: Optional[datetime] = None
    last_accessed_date: Optional[datetime] = None
    view_count: Optional[int] = None
    description: Optional[str] = None
    tags: Optional[List[str]] = None
    connection_details: Optional[Dict] = None
    raw_metadata: Optional[Dict] = None


@dataclass
class DiscoveredDatasource:
    """Represents a discovered datasource from Tableau/Power BI."""
    source_platform: str
    external_datasource_id: str
    datasource_name: str
    datasource_type: Optional[str] = None
    connection_type: Optional[str] = None
    database_server: Optional[str] = None
    database_name: Optional[str] = None
    schema_name: Optional[str] = None
    table_names: Optional[List[str]] = None
    is_certified: bool = False
    owner_name: Optional[str] = None
    created_date: Optional[datetime] = None
    modified_date: Optional[datetime] = None
    raw_metadata: Optional[Dict] = None


@dataclass
class DiscoveredCalculatedField:
    """Represents a discovered calculated field with business logic."""
    source_platform: str
    datasource_id: str
    field_name: str
    field_caption: Optional[str] = None
    data_type: Optional[str] = None
    field_role: Optional[str] = None
    calculation_formula: Optional[str] = None
    description: Optional[str] = None
    referenced_fields: Optional[List[str]] = None
    raw_metadata: Optional[Dict] = None


@dataclass
class DiscoveredLineage:
    """Represents a discovered lineage relationship."""
    source_platform: str
    upstream_object_type: str
    upstream_object_name: str
    downstream_object_type: str
    downstream_object_name: str
    upstream_object_id: Optional[str] = None
    downstream_object_id: Optional[str] = None
    relationship_type: Optional[str] = None
    transformation_type: Optional[str] = None
    transformation_details: Optional[str] = None
    raw_metadata: Optional[Dict] = None


@dataclass
class KnowledgeGraphNode:
    """Represents a node in the agent knowledge graph."""
    use_case_id: str
    node_type: str  # SOURCE_SYSTEM, SOURCE_TABLE, TARGET_TABLE, REPORT, STAKEHOLDER, etc.
    node_name: str
    node_attributes: Optional[Dict] = None
    related_nodes: Optional[List[str]] = None
    constraints_satisfied: Optional[List[str]] = None
    constraints_violated: Optional[List[str]] = None
    completeness_score: Optional[float] = None
    agent_source: Optional[str] = None


@dataclass
class KnowledgeGraphEdge:
    """Represents an edge in the agent knowledge graph."""
    use_case_id: str
    source_node_id: str
    target_node_id: str
    edge_type: str  # FEEDS_INTO, DERIVED_FROM, REFERENCES, OWNS, APPROVES, etc.
    edge_weight: float = 1.0
    edge_attributes: Optional[Dict] = None
    discovered_by: Optional[str] = None


class AgentMetadataWriter:
    """
    Handles writing discovered metadata to database tables.
    Supports both Databricks (Spark SQL) and PostgreSQL backends.
    """

    def __init__(self, db_connection=None, spark_session=None, platform: str = "databricks"):
        """
        Initialize the metadata writer.

        Args:
            db_connection: Database connection for PostgreSQL
            spark_session: SparkSession for Databricks
            platform: 'databricks' or 'postgres'
        """
        self.platform = platform
        self.db_connection = db_connection
        self.spark = spark_session
        self._initialized = False

        if platform == "databricks" and spark_session:
            self._initialized = True
        elif platform == "postgres" and db_connection:
            self._initialized = True

    def _generate_id(self) -> str:
        """Generate a unique ID for records."""
        return f"DISC_{uuid.uuid4().hex[:12].upper()}"

    def _to_json_str(self, obj: Any) -> Optional[str]:
        """Convert object to JSON string."""
        if obj is None:
            return None
        if isinstance(obj, dict) or isinstance(obj, list):
            return json.dumps(obj)
        return str(obj)

    def _format_timestamp(self, dt: Optional[datetime]) -> Optional[str]:
        """Format datetime for SQL."""
        if dt is None:
            return None
        return dt.strftime('%Y-%m-%d %H:%M:%S')

    # -------------------------------------------------------------------------
    # DISCOVERED REPORTS
    # -------------------------------------------------------------------------

    def write_discovered_report(
        self,
        report: DiscoveredReport,
        discovered_by: str = "AGENT"
    ) -> Tuple[bool, str]:
        """
        Write a discovered report to the database.
        Uses upsert logic to update existing records.

        Args:
            report: DiscoveredReport object
            discovered_by: Agent or user who discovered this

        Returns:
            Tuple of (success, discovery_id or error message)
        """
        discovery_id = self._generate_id()

        try:
            if self.platform == "databricks":
                return self._write_report_databricks(report, discovery_id, discovered_by)
            else:
                return self._write_report_postgres(report, discovery_id, discovered_by)
        except Exception as e:
            logger.error(f"Failed to write discovered report: {e}")
            return False, str(e)

    def _write_report_databricks(
        self,
        report: DiscoveredReport,
        discovery_id: str,
        discovered_by: str
    ) -> Tuple[bool, str]:
        """Write report using Spark SQL with MERGE."""
        merge_sql = f"""
        MERGE INTO discovered_reports AS target
        USING (SELECT
            '{discovery_id}' as discovery_id,
            '{report.source_platform}' as source_platform,
            '{report.external_report_id}' as external_report_id,
            '{report.report_name.replace("'", "''")}' as report_name,
            {f"'{report.report_type}'" if report.report_type else 'NULL'} as report_type,
            {f"'{report.project_name}'" if report.project_name else 'NULL'} as project_name,
            {f"'{report.folder_path}'" if report.folder_path else 'NULL'} as folder_path,
            {f"'{report.owner_name}'" if report.owner_name else 'NULL'} as owner_name,
            {f"'{report.owner_email}'" if report.owner_email else 'NULL'} as owner_email,
            {f"TIMESTAMP'{self._format_timestamp(report.created_date)}'" if report.created_date else 'NULL'} as created_date,
            {f"TIMESTAMP'{self._format_timestamp(report.modified_date)}'" if report.modified_date else 'NULL'} as modified_date,
            {f"TIMESTAMP'{self._format_timestamp(report.last_accessed_date)}'" if report.last_accessed_date else 'NULL'} as last_accessed_date,
            {report.view_count if report.view_count else 'NULL'} as view_count,
            {f"'{report.description}'" if report.description else 'NULL'} as description,
            {f"'{self._to_json_str(report.tags)}'" if report.tags else 'NULL'} as tags,
            {f"'{self._to_json_str(report.connection_details)}'" if report.connection_details else 'NULL'} as connection_details,
            {f"'{self._to_json_str(report.raw_metadata)}'" if report.raw_metadata else 'NULL'} as raw_metadata,
            CURRENT_TIMESTAMP() as discovery_timestamp,
            '{discovered_by}' as discovered_by
        ) AS source
        ON target.source_platform = source.source_platform
           AND target.external_report_id = source.external_report_id
        WHEN MATCHED THEN UPDATE SET
            report_name = source.report_name,
            report_type = source.report_type,
            project_name = source.project_name,
            owner_name = source.owner_name,
            modified_date = source.modified_date,
            view_count = source.view_count,
            raw_metadata = source.raw_metadata,
            discovery_timestamp = source.discovery_timestamp,
            updated_at = CURRENT_TIMESTAMP()
        WHEN NOT MATCHED THEN INSERT *
        """

        self.spark.sql(merge_sql)
        logger.info(f"Wrote discovered report: {report.report_name} [{discovery_id}]")
        return True, discovery_id

    def _write_report_postgres(
        self,
        report: DiscoveredReport,
        discovery_id: str,
        discovered_by: str
    ) -> Tuple[bool, str]:
        """Write report using PostgreSQL with ON CONFLICT upsert."""
        sql = """
        INSERT INTO discovered_reports (
            discovery_id, source_platform, external_report_id, report_name,
            report_type, project_name, folder_path, owner_name, owner_email,
            created_date, modified_date, last_accessed_date, view_count,
            description, tags, connection_details, raw_metadata,
            discovery_timestamp, discovered_by
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (source_platform, external_report_id)
        DO UPDATE SET
            report_name = EXCLUDED.report_name,
            report_type = EXCLUDED.report_type,
            project_name = EXCLUDED.project_name,
            owner_name = EXCLUDED.owner_name,
            modified_date = EXCLUDED.modified_date,
            view_count = EXCLUDED.view_count,
            raw_metadata = EXCLUDED.raw_metadata,
            discovery_timestamp = EXCLUDED.discovery_timestamp,
            updated_at = CURRENT_TIMESTAMP
        RETURNING discovery_id
        """

        cursor = self.db_connection.cursor()
        cursor.execute(sql, (
            discovery_id, report.source_platform, report.external_report_id,
            report.report_name, report.report_type, report.project_name,
            report.folder_path, report.owner_name, report.owner_email,
            report.created_date, report.modified_date, report.last_accessed_date,
            report.view_count, report.description, self._to_json_str(report.tags),
            self._to_json_str(report.connection_details),
            self._to_json_str(report.raw_metadata),
            datetime.now(), discovered_by
        ))

        result = cursor.fetchone()
        self.db_connection.commit()
        cursor.close()

        return True, result[0] if result else discovery_id

    # -------------------------------------------------------------------------
    # DISCOVERED DATASOURCES
    # -------------------------------------------------------------------------

    def write_discovered_datasource(
        self,
        datasource: DiscoveredDatasource,
        discovered_by: str = "AGENT"
    ) -> Tuple[bool, str]:
        """
        Write a discovered datasource to the database.

        Args:
            datasource: DiscoveredDatasource object
            discovered_by: Agent or user who discovered this

        Returns:
            Tuple of (success, discovery_id or error message)
        """
        discovery_id = self._generate_id()

        try:
            if self.platform == "databricks":
                return self._write_datasource_databricks(datasource, discovery_id, discovered_by)
            else:
                return self._write_datasource_postgres(datasource, discovery_id, discovered_by)
        except Exception as e:
            logger.error(f"Failed to write discovered datasource: {e}")
            return False, str(e)

    def _write_datasource_databricks(
        self,
        ds: DiscoveredDatasource,
        discovery_id: str,
        discovered_by: str
    ) -> Tuple[bool, str]:
        """Write datasource using Spark SQL."""
        merge_sql = f"""
        MERGE INTO discovered_datasources AS target
        USING (SELECT
            '{discovery_id}' as discovery_id,
            '{ds.source_platform}' as source_platform,
            '{ds.external_datasource_id}' as external_datasource_id,
            '{ds.datasource_name.replace("'", "''")}' as datasource_name,
            {f"'{ds.datasource_type}'" if ds.datasource_type else 'NULL'} as datasource_type,
            {f"'{ds.connection_type}'" if ds.connection_type else 'NULL'} as connection_type,
            {f"'{ds.database_server}'" if ds.database_server else 'NULL'} as database_server,
            {f"'{ds.database_name}'" if ds.database_name else 'NULL'} as database_name,
            {f"'{ds.schema_name}'" if ds.schema_name else 'NULL'} as schema_name,
            {f"'{self._to_json_str(ds.table_names)}'" if ds.table_names else 'NULL'} as table_names,
            {str(ds.is_certified).lower()} as is_certified,
            {f"'{ds.owner_name}'" if ds.owner_name else 'NULL'} as owner_name,
            {f"TIMESTAMP'{self._format_timestamp(ds.created_date)}'" if ds.created_date else 'NULL'} as created_date,
            {f"TIMESTAMP'{self._format_timestamp(ds.modified_date)}'" if ds.modified_date else 'NULL'} as modified_date,
            {f"'{self._to_json_str(ds.raw_metadata)}'" if ds.raw_metadata else 'NULL'} as raw_metadata,
            CURRENT_TIMESTAMP() as discovery_timestamp,
            '{discovered_by}' as discovered_by
        ) AS source
        ON target.source_platform = source.source_platform
           AND target.external_datasource_id = source.external_datasource_id
        WHEN MATCHED THEN UPDATE SET
            datasource_name = source.datasource_name,
            datasource_type = source.datasource_type,
            database_server = source.database_server,
            database_name = source.database_name,
            table_names = source.table_names,
            is_certified = source.is_certified,
            raw_metadata = source.raw_metadata,
            discovery_timestamp = source.discovery_timestamp,
            updated_at = CURRENT_TIMESTAMP()
        WHEN NOT MATCHED THEN INSERT *
        """

        self.spark.sql(merge_sql)
        logger.info(f"Wrote discovered datasource: {ds.datasource_name} [{discovery_id}]")
        return True, discovery_id

    def _write_datasource_postgres(
        self,
        ds: DiscoveredDatasource,
        discovery_id: str,
        discovered_by: str
    ) -> Tuple[bool, str]:
        """Write datasource using PostgreSQL."""
        sql = """
        INSERT INTO discovered_datasources (
            discovery_id, source_platform, external_datasource_id, datasource_name,
            datasource_type, connection_type, database_server, database_name,
            schema_name, table_names, is_certified, owner_name,
            created_date, modified_date, raw_metadata, discovery_timestamp, discovered_by
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (source_platform, external_datasource_id)
        DO UPDATE SET
            datasource_name = EXCLUDED.datasource_name,
            database_server = EXCLUDED.database_server,
            database_name = EXCLUDED.database_name,
            table_names = EXCLUDED.table_names,
            raw_metadata = EXCLUDED.raw_metadata,
            discovery_timestamp = EXCLUDED.discovery_timestamp,
            updated_at = CURRENT_TIMESTAMP
        """

        cursor = self.db_connection.cursor()
        cursor.execute(sql, (
            discovery_id, ds.source_platform, ds.external_datasource_id,
            ds.datasource_name, ds.datasource_type, ds.connection_type,
            ds.database_server, ds.database_name, ds.schema_name,
            self._to_json_str(ds.table_names), ds.is_certified, ds.owner_name,
            ds.created_date, ds.modified_date, self._to_json_str(ds.raw_metadata),
            datetime.now(), discovered_by
        ))

        self.db_connection.commit()
        cursor.close()
        return True, discovery_id

    # -------------------------------------------------------------------------
    # DISCOVERED CALCULATED FIELDS
    # -------------------------------------------------------------------------

    def write_discovered_calculated_field(
        self,
        field: DiscoveredCalculatedField,
        discovered_by: str = "AGENT"
    ) -> Tuple[bool, str]:
        """Write a discovered calculated field to the database."""
        discovery_id = self._generate_id()

        try:
            if self.platform == "databricks":
                sql = f"""
                INSERT INTO discovered_calculated_fields (
                    discovery_id, source_platform, datasource_id, field_name,
                    field_caption, data_type, field_role, calculation_formula,
                    description, referenced_fields, raw_metadata,
                    discovery_timestamp, discovered_by
                ) VALUES (
                    '{discovery_id}', '{field.source_platform}', '{field.datasource_id}',
                    '{field.field_name.replace("'", "''")}',
                    {f"'{field.field_caption}'" if field.field_caption else 'NULL'},
                    {f"'{field.data_type}'" if field.data_type else 'NULL'},
                    {f"'{field.field_role}'" if field.field_role else 'NULL'},
                    {f"'{field.calculation_formula.replace(chr(39), chr(39)+chr(39))}'" if field.calculation_formula else 'NULL'},
                    {f"'{field.description}'" if field.description else 'NULL'},
                    {f"'{self._to_json_str(field.referenced_fields)}'" if field.referenced_fields else 'NULL'},
                    {f"'{self._to_json_str(field.raw_metadata)}'" if field.raw_metadata else 'NULL'},
                    CURRENT_TIMESTAMP(), '{discovered_by}'
                )
                """
                self.spark.sql(sql)
            else:
                cursor = self.db_connection.cursor()
                cursor.execute("""
                    INSERT INTO discovered_calculated_fields (
                        discovery_id, source_platform, datasource_id, field_name,
                        field_caption, data_type, field_role, calculation_formula,
                        description, referenced_fields, raw_metadata,
                        discovery_timestamp, discovered_by
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    discovery_id, field.source_platform, field.datasource_id,
                    field.field_name, field.field_caption, field.data_type,
                    field.field_role, field.calculation_formula, field.description,
                    self._to_json_str(field.referenced_fields),
                    self._to_json_str(field.raw_metadata),
                    datetime.now(), discovered_by
                ))
                self.db_connection.commit()
                cursor.close()

            logger.info(f"Wrote discovered calculated field: {field.field_name} [{discovery_id}]")
            return True, discovery_id

        except Exception as e:
            logger.error(f"Failed to write calculated field: {e}")
            return False, str(e)

    # -------------------------------------------------------------------------
    # DISCOVERED LINEAGE
    # -------------------------------------------------------------------------

    def write_discovered_lineage(
        self,
        lineage: DiscoveredLineage,
        discovered_by: str = "AGENT"
    ) -> Tuple[bool, str]:
        """Write a discovered lineage relationship to the database."""
        discovery_id = self._generate_id()

        try:
            if self.platform == "databricks":
                sql = f"""
                INSERT INTO discovered_lineage (
                    discovery_id, source_platform, upstream_object_type,
                    upstream_object_name, upstream_object_id,
                    downstream_object_type, downstream_object_name, downstream_object_id,
                    relationship_type, transformation_type, transformation_details,
                    raw_metadata, discovery_timestamp, discovered_by
                ) VALUES (
                    '{discovery_id}', '{lineage.source_platform}',
                    '{lineage.upstream_object_type}', '{lineage.upstream_object_name}',
                    {f"'{lineage.upstream_object_id}'" if lineage.upstream_object_id else 'NULL'},
                    '{lineage.downstream_object_type}', '{lineage.downstream_object_name}',
                    {f"'{lineage.downstream_object_id}'" if lineage.downstream_object_id else 'NULL'},
                    {f"'{lineage.relationship_type}'" if lineage.relationship_type else 'NULL'},
                    {f"'{lineage.transformation_type}'" if lineage.transformation_type else 'NULL'},
                    {f"'{lineage.transformation_details}'" if lineage.transformation_details else 'NULL'},
                    {f"'{self._to_json_str(lineage.raw_metadata)}'" if lineage.raw_metadata else 'NULL'},
                    CURRENT_TIMESTAMP(), '{discovered_by}'
                )
                """
                self.spark.sql(sql)
            else:
                cursor = self.db_connection.cursor()
                cursor.execute("""
                    INSERT INTO discovered_lineage (
                        discovery_id, source_platform, upstream_object_type,
                        upstream_object_name, upstream_object_id,
                        downstream_object_type, downstream_object_name, downstream_object_id,
                        relationship_type, transformation_type, transformation_details,
                        raw_metadata, discovery_timestamp, discovered_by
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    discovery_id, lineage.source_platform, lineage.upstream_object_type,
                    lineage.upstream_object_name, lineage.upstream_object_id,
                    lineage.downstream_object_type, lineage.downstream_object_name,
                    lineage.downstream_object_id, lineage.relationship_type,
                    lineage.transformation_type, lineage.transformation_details,
                    self._to_json_str(lineage.raw_metadata),
                    datetime.now(), discovered_by
                ))
                self.db_connection.commit()
                cursor.close()

            logger.info(f"Wrote discovered lineage: {lineage.upstream_object_name} -> {lineage.downstream_object_name}")
            return True, discovery_id

        except Exception as e:
            logger.error(f"Failed to write lineage: {e}")
            return False, str(e)

    # -------------------------------------------------------------------------
    # KNOWLEDGE GRAPH OPERATIONS
    # -------------------------------------------------------------------------

    def write_knowledge_node(
        self,
        node: KnowledgeGraphNode
    ) -> Tuple[bool, str]:
        """Write a knowledge graph node to the database."""
        node_id = self._generate_id()

        try:
            if self.platform == "databricks":
                sql = f"""
                INSERT INTO agent_knowledge_graph (
                    node_id, use_case_id, node_type, node_name,
                    node_attributes, related_nodes, constraints_satisfied,
                    constraints_violated, completeness_score, agent_source
                ) VALUES (
                    '{node_id}', '{node.use_case_id}', '{node.node_type}',
                    '{node.node_name.replace("'", "''")}',
                    {f"'{self._to_json_str(node.node_attributes)}'" if node.node_attributes else 'NULL'},
                    {f"'{self._to_json_str(node.related_nodes)}'" if node.related_nodes else 'NULL'},
                    {f"'{self._to_json_str(node.constraints_satisfied)}'" if node.constraints_satisfied else 'NULL'},
                    {f"'{self._to_json_str(node.constraints_violated)}'" if node.constraints_violated else 'NULL'},
                    {node.completeness_score if node.completeness_score else 'NULL'},
                    {f"'{node.agent_source}'" if node.agent_source else 'NULL'}
                )
                """
                self.spark.sql(sql)
            else:
                cursor = self.db_connection.cursor()
                cursor.execute("""
                    INSERT INTO agent_knowledge_graph (
                        node_id, use_case_id, node_type, node_name,
                        node_attributes, related_nodes, constraints_satisfied,
                        constraints_violated, completeness_score, agent_source
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    node_id, node.use_case_id, node.node_type, node.node_name,
                    self._to_json_str(node.node_attributes),
                    self._to_json_str(node.related_nodes),
                    self._to_json_str(node.constraints_satisfied),
                    self._to_json_str(node.constraints_violated),
                    node.completeness_score, node.agent_source
                ))
                self.db_connection.commit()
                cursor.close()

            logger.info(f"Wrote knowledge node: {node.node_type}/{node.node_name} [{node_id}]")
            return True, node_id

        except Exception as e:
            logger.error(f"Failed to write knowledge node: {e}")
            return False, str(e)

    def write_knowledge_edge(
        self,
        edge: KnowledgeGraphEdge
    ) -> Tuple[bool, str]:
        """Write a knowledge graph edge to the database."""
        edge_id = self._generate_id()

        try:
            if self.platform == "databricks":
                sql = f"""
                INSERT INTO agent_knowledge_edges (
                    edge_id, use_case_id, source_node_id, target_node_id,
                    edge_type, edge_weight, edge_attributes, discovered_by
                ) VALUES (
                    '{edge_id}', '{edge.use_case_id}', '{edge.source_node_id}',
                    '{edge.target_node_id}', '{edge.edge_type}', {edge.edge_weight},
                    {f"'{self._to_json_str(edge.edge_attributes)}'" if edge.edge_attributes else 'NULL'},
                    {f"'{edge.discovered_by}'" if edge.discovered_by else 'NULL'}
                )
                """
                self.spark.sql(sql)
            else:
                cursor = self.db_connection.cursor()
                cursor.execute("""
                    INSERT INTO agent_knowledge_edges (
                        edge_id, use_case_id, source_node_id, target_node_id,
                        edge_type, edge_weight, edge_attributes, discovered_by
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    edge_id, edge.use_case_id, edge.source_node_id,
                    edge.target_node_id, edge.edge_type, edge.edge_weight,
                    self._to_json_str(edge.edge_attributes), edge.discovered_by
                ))
                self.db_connection.commit()
                cursor.close()

            logger.info(f"Wrote knowledge edge: {edge.source_node_id} -[{edge.edge_type}]-> {edge.target_node_id}")
            return True, edge_id

        except Exception as e:
            logger.error(f"Failed to write knowledge edge: {e}")
            return False, str(e)

    # -------------------------------------------------------------------------
    # BATCH OPERATIONS
    # -------------------------------------------------------------------------

    def write_batch_reports(
        self,
        reports: List[DiscoveredReport],
        discovered_by: str = "AGENT"
    ) -> Dict[str, Any]:
        """Write multiple reports in batch."""
        results = {
            'total': len(reports),
            'succeeded': 0,
            'failed': 0,
            'ids': [],
            'errors': []
        }

        for report in reports:
            success, result = self.write_discovered_report(report, discovered_by)
            if success:
                results['succeeded'] += 1
                results['ids'].append(result)
            else:
                results['failed'] += 1
                results['errors'].append(result)

        logger.info(f"Batch report write: {results['succeeded']}/{results['total']} succeeded")
        return results

    def write_batch_datasources(
        self,
        datasources: List[DiscoveredDatasource],
        discovered_by: str = "AGENT"
    ) -> Dict[str, Any]:
        """Write multiple datasources in batch."""
        results = {
            'total': len(datasources),
            'succeeded': 0,
            'failed': 0,
            'ids': [],
            'errors': []
        }

        for ds in datasources:
            success, result = self.write_discovered_datasource(ds, discovered_by)
            if success:
                results['succeeded'] += 1
                results['ids'].append(result)
            else:
                results['failed'] += 1
                results['errors'].append(result)

        logger.info(f"Batch datasource write: {results['succeeded']}/{results['total']} succeeded")
        return results

    # -------------------------------------------------------------------------
    # MATCHING TO USE CASES
    # -------------------------------------------------------------------------

    def match_report_to_use_case(
        self,
        discovery_id: str,
        use_case_id: str
    ) -> bool:
        """Mark a discovered report as matched to a use case."""
        try:
            if self.platform == "databricks":
                sql = f"""
                UPDATE discovered_reports
                SET is_matched = TRUE,
                    matched_use_case_id = '{use_case_id}',
                    updated_at = CURRENT_TIMESTAMP()
                WHERE discovery_id = '{discovery_id}'
                """
                self.spark.sql(sql)
            else:
                cursor = self.db_connection.cursor()
                cursor.execute("""
                    UPDATE discovered_reports
                    SET is_matched = TRUE,
                        matched_use_case_id = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE discovery_id = %s
                """, (use_case_id, discovery_id))
                self.db_connection.commit()
                cursor.close()

            return True
        except Exception as e:
            logger.error(f"Failed to match report: {e}")
            return False

    def match_datasource_to_system(
        self,
        discovery_id: str,
        system_id: str
    ) -> bool:
        """Mark a discovered datasource as matched to a source system."""
        try:
            if self.platform == "databricks":
                sql = f"""
                UPDATE discovered_datasources
                SET is_matched = TRUE,
                    matched_system_id = '{system_id}',
                    updated_at = CURRENT_TIMESTAMP()
                WHERE discovery_id = '{discovery_id}'
                """
                self.spark.sql(sql)
            else:
                cursor = self.db_connection.cursor()
                cursor.execute("""
                    UPDATE discovered_datasources
                    SET is_matched = TRUE,
                        matched_system_id = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE discovery_id = %s
                """, (system_id, discovery_id))
                self.db_connection.commit()
                cursor.close()

            return True
        except Exception as e:
            logger.error(f"Failed to match datasource: {e}")
            return False


# Convenience function for getting a writer instance
def get_metadata_writer(
    db_connection=None,
    spark_session=None,
    platform: str = None
) -> AgentMetadataWriter:
    """
    Get a metadata writer instance.

    Automatically detects platform if not specified.
    """
    if platform is None:
        # Try to detect platform
        try:
            from pyspark.sql import SparkSession
            spark = SparkSession.builder.getOrCreate()
            return AgentMetadataWriter(spark_session=spark, platform="databricks")
        except:
            pass

        if db_connection:
            return AgentMetadataWriter(db_connection=db_connection, platform="postgres")

        raise ValueError("Could not determine platform. Provide db_connection or spark_session.")

    return AgentMetadataWriter(
        db_connection=db_connection,
        spark_session=spark_session,
        platform=platform
    )
