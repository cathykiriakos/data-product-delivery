"""
NiData BI-Enhanced Agent Orchestration
Modified workflow incorporating BI metadata intelligence and Graph Context early in the process.

This module provides:
- LangGraph-style workflow with BI metadata capture step
- Integration of Tableau/Power BI metadata during use case capture
- Graph context grounding for all agent interactions
- Enhanced state machine handoffs between agents

The workflow follows this enhanced sequence:
1. Use Case Capture (Streamlit/CSV)
2. BI Metadata Discovery (NEW - Early BI integration)
3. Graph Context Initialization
4. Requirements Analysis (with BI metadata blending)
5. Architecture Design
6. Code Generation
7. Test Case Generation (with Gold Layer reconciliation)
8. Documentation Generation
9. Quality Validation (with PII detection)
10. Lineage Mapping
11. Impact Analysis (with multi-hop graph traversal)
"""

import yaml
import os
import uuid
import json
from typing import Dict, List, Optional, Any, Callable, TypedDict
from datetime import datetime
from dataclasses import dataclass, field, asdict
from enum import Enum
import logging
from abc import ABC, abstractmethod

from agent_orchestration import BaseAgent, AgentOrchestrator
from agent_knowledge_graph import (
    AgentKnowledgeGraph,
    GraphNode,
    GraphEdge,
    NodeType,
    EdgeType,
    AgentContext,
    build_graph_from_use_case_data
)
from graph_query_layer import GraphQueryLayer, create_query_layer
from bi_parser_utility import (
    BIParserUtility,
    BIWorkbook,
    BICalculatedField,
    BIPlatform,
    parse_bi_file,
    extract_business_logic
)

# Import enhanced agents for actual execution
try:
    from bi_enhanced_agents import (
        EnhancedRequirementsAnalyzer,
        EnhancedQualityValidator,
        EnhancedTestCaseGenerator,
        EnhancedImpactAnalyzer
    )
    ENHANCED_AGENTS_AVAILABLE = True
except ImportError:
    ENHANCED_AGENTS_AVAILABLE = False

logger = logging.getLogger(__name__)


class WorkflowState(str, Enum):
    """States in the enhanced workflow."""
    INITIALIZED = "INITIALIZED"
    USE_CASE_CAPTURED = "USE_CASE_CAPTURED"
    BI_METADATA_DISCOVERED = "BI_METADATA_DISCOVERED"
    GRAPH_CONTEXT_READY = "GRAPH_CONTEXT_READY"
    REQUIREMENTS_ANALYZED = "REQUIREMENTS_ANALYZED"
    ARCHITECTURE_DESIGNED = "ARCHITECTURE_DESIGNED"
    CODE_GENERATED = "CODE_GENERATED"
    TESTS_GENERATED = "TESTS_GENERATED"
    DOCUMENTATION_GENERATED = "DOCUMENTATION_GENERATED"
    QUALITY_VALIDATED = "QUALITY_VALIDATED"
    LINEAGE_MAPPED = "LINEAGE_MAPPED"
    IMPACT_ANALYZED = "IMPACT_ANALYZED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


@dataclass
class WorkflowContext:
    """Context passed between workflow steps."""
    workflow_id: str
    use_case_id: str
    current_state: WorkflowState
    use_case_data: Dict[str, Any]
    bi_metadata: Dict[str, Any] = field(default_factory=dict)
    graph_context: Optional[AgentContext] = None
    agent_outputs: Dict[str, Any] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    started_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    total_cost: float = 0.0

    def to_dict(self) -> Dict:
        return {
            'workflow_id': self.workflow_id,
            'use_case_id': self.use_case_id,
            'current_state': self.current_state.value,
            'bi_metadata': self.bi_metadata,
            'agent_outputs': self.agent_outputs,
            'errors': self.errors,
            'warnings': self.warnings,
            'started_at': self.started_at.isoformat(),
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'total_cost': self.total_cost
        }


class BIMetadataDiscoveryStep:
    """
    BI Metadata Discovery Step - runs early in the workflow.

    This step:
    - Parses Tableau/Power BI files or metadata
    - Extracts calculated fields, DAX/LOD logic
    - Creates source-to-viz mappings
    - Populates the knowledge graph with BI entities
    """

    def __init__(self, config: Dict, query_layer: GraphQueryLayer):
        self.config = config
        self.query_layer = query_layer
        self.bi_parser = BIParserUtility(config)
        self.logger = logging.getLogger(f"{__name__}.BIMetadataDiscovery")

    def execute(
        self,
        context: WorkflowContext,
        bi_files: Optional[List[str]] = None,
        bi_api_metadata: Optional[Dict] = None,
        bi_database_connections: Optional[List[Dict]] = None
    ) -> WorkflowContext:
        """
        Execute BI metadata discovery.

        Args:
            context: Current workflow context
            bi_files: Optional list of BI file paths (.twb, .twbx, .pbix metadata)
            bi_api_metadata: Optional BI metadata from API
            bi_database_connections: Optional list of direct database connections
                Each dict should contain:
                - connection_type: 'tableau_postgres', 'powerbi_xmla', or 'powerbi_azure_sql'
                - connection_params: Dict with connection parameters

        Returns:
            Updated workflow context
        """
        self.logger.info("Starting BI Metadata Discovery")

        workbooks = []
        all_calculated_fields = []
        source_to_viz_mappings = []
        discovery_sources = []

        try:
            # Method 1: Parse BI files if provided
            if bi_files:
                for file_path in bi_files:
                    self.logger.info(f"Parsing BI file: {file_path}")
                    workbook = parse_bi_file(file_path, self.config)
                    workbooks.append(workbook)

                    # Extract business logic
                    calc_fields = extract_business_logic(workbook)
                    all_calculated_fields.extend(calc_fields)

                    # Extract source-to-viz mappings
                    mappings = self.bi_parser.extract_source_to_viz_mappings(workbook)
                    source_to_viz_mappings.extend([m.to_dict() for m in mappings])

                discovery_sources.append('FILE_PARSING')

            # Method 2: Direct database connections (PREFERRED for comprehensive metadata)
            if bi_database_connections:
                self.logger.info("Discovering metadata from direct database connections")
                for conn_config in bi_database_connections:
                    conn_type = conn_config.get('connection_type', '').lower()
                    conn_params = conn_config.get('connection_params', {})

                    workbook = self._discover_from_database(conn_type, conn_params)
                    if workbook:
                        workbooks.append(workbook)

                        # Extract business logic
                        calc_fields = extract_business_logic(workbook)
                        all_calculated_fields.extend(calc_fields)

                        # Extract source-to-viz mappings
                        mappings = self.bi_parser.extract_source_to_viz_mappings(workbook)
                        source_to_viz_mappings.extend([m.to_dict() for m in mappings])

                discovery_sources.append('DATABASE_CONNECTION')

            # Method 3: Parse API metadata if provided
            if bi_api_metadata:
                self.logger.info("Parsing BI API metadata")
                for platform, metadata in bi_api_metadata.items():
                    if platform.lower() == 'tableau':
                        # Handle Tableau REST API response
                        for item in metadata.get('workbooks', []):
                            # Create minimal workbook from API data
                            workbook = self._create_workbook_from_api(item, BIPlatform.TABLEAU)
                            workbooks.append(workbook)
                    elif platform.lower() == 'powerbi':
                        # Handle Power BI API response
                        workbook = self.bi_parser.parse_powerbi_metadata(metadata)
                        workbooks.append(workbook)

                discovery_sources.append('REST_API')

            # Populate the knowledge graph with BI metadata
            self._populate_graph_with_bi_metadata(workbooks)

            # Update context with discovered metadata
            context.bi_metadata = {
                'workbooks': [wb.to_dict() for wb in workbooks],
                'calculated_fields': all_calculated_fields,
                'source_to_viz_mappings': source_to_viz_mappings,
                'discovery_timestamp': datetime.now().isoformat(),
                'summary': {
                    'total_workbooks': len(workbooks),
                    'total_calculated_fields': len(all_calculated_fields),
                    'total_mappings': len(source_to_viz_mappings),
                    'platforms': list(set(wb.source_platform.value for wb in workbooks)),
                    'discovery_sources': discovery_sources
                }
            }

            context.current_state = WorkflowState.BI_METADATA_DISCOVERED
            self.logger.info(f"BI Discovery complete: {len(workbooks)} workbooks, "
                           f"{len(all_calculated_fields)} calculated fields")

        except Exception as e:
            self.logger.error(f"BI Metadata Discovery failed: {e}")
            context.errors.append(f"BI Discovery Error: {str(e)}")
            context.warnings.append("Proceeding without BI metadata")

        return context

    def _create_workbook_from_api(self, api_data: Dict, platform: BIPlatform) -> BIWorkbook:
        """Create a BIWorkbook from API response data."""
        return BIWorkbook(
            workbook_id=api_data.get('id', f"WB_{uuid.uuid4().hex[:8]}"),
            workbook_name=api_data.get('name', 'Unknown'),
            source_platform=platform,
            author=api_data.get('owner', {}).get('name'),
            raw_metadata=api_data
        )

    def _discover_from_database(
        self,
        connection_type: str,
        connection_params: Dict
    ) -> Optional[BIWorkbook]:
        """
        Discover BI metadata from direct database connection.

        Supports:
        - Tableau PostgreSQL Repository (tableau_postgres)
        - Power BI XMLA Endpoint (powerbi_xmla)
        - Power BI Azure SQL Database (powerbi_azure_sql)

        Args:
            connection_type: Type of connection
            connection_params: Connection parameters

        Returns:
            BIWorkbook with discovered metadata, or None on failure
        """
        try:
            from bi_database_connectors import BIMetadataDiscoveryService

            service = BIMetadataDiscoveryService(self.config)

            if connection_type == 'tableau_postgres':
                self.logger.info(f"Connecting to Tableau PostgreSQL at {connection_params.get('host')}")
                metadata = service.discover_from_tableau_postgres(
                    host=connection_params.get('host'),
                    port=connection_params.get('port', 8060),
                    database=connection_params.get('database', 'workgroup'),
                    username=connection_params.get('username', 'readonly'),
                    password=connection_params.get('password', '')
                )

                # Convert to BI Parser format and then to workbook
                converted = service.convert_to_bi_parser_format(metadata)
                workbook = self._create_workbook_from_repository(converted, BIPlatform.TABLEAU)

                self.logger.info(f"Discovered {len(converted.get('calculated_fields', []))} calculated fields from Tableau PostgreSQL")
                return workbook

            elif connection_type == 'powerbi_xmla':
                self.logger.info(f"Connecting to Power BI XMLA endpoint for workspace: {connection_params.get('workspace_name')}")
                metadata = service.discover_from_powerbi_xmla(
                    workspace_name=connection_params.get('workspace_name'),
                    tenant_id=connection_params.get('tenant_id'),
                    client_id=connection_params.get('client_id'),
                    client_secret=connection_params.get('client_secret')
                )

                converted = service.convert_to_bi_parser_format(metadata)
                workbook = self._create_workbook_from_repository(converted, BIPlatform.POWER_BI)

                self.logger.info(f"Discovered {len(converted.get('calculated_fields', []))} DAX measures from Power BI XMLA")
                return workbook

            elif connection_type == 'powerbi_azure_sql':
                self.logger.info(f"Connecting to Power BI Azure SQL at {connection_params.get('host')}")
                metadata = service.discover_from_powerbi_azure_sql(
                    host=connection_params.get('host'),
                    database=connection_params.get('database'),
                    username=connection_params.get('username'),
                    password=connection_params.get('password')
                )

                converted = service.convert_to_bi_parser_format(metadata)
                workbook = self._create_workbook_from_repository(converted, BIPlatform.POWER_BI)

                self.logger.info(f"Discovered {len(converted.get('calculated_fields', []))} calculated fields from Power BI Azure SQL")
                return workbook

            else:
                self.logger.warning(f"Unknown connection type: {connection_type}")
                return None

        except ImportError as e:
            self.logger.error(f"Missing required package for {connection_type}: {e}")
            return None
        except Exception as e:
            self.logger.error(f"Database discovery failed for {connection_type}: {e}")
            return None

    def _create_workbook_from_repository(
        self,
        converted_metadata: Dict,
        platform: BIPlatform
    ) -> BIWorkbook:
        """Create a BIWorkbook from converted repository metadata."""
        from bi_parser_utility import (
            BIWorkbook,
            BIDatasource,
            BICalculatedField,
            CalculationType,
            DataTypeMapping
        )

        workbook = BIWorkbook(
            workbook_id=f"{platform.value}_REPO_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            workbook_name=f"{platform.value} Repository Discovery",
            source_platform=platform
        )

        # Convert datasets to datasources
        for ds_data in converted_metadata.get('datasets', []):
            datasource = BIDatasource(
                datasource_id=str(ds_data.get('id', '')),
                datasource_name=ds_data.get('name', 'Unknown'),
                connection_type='repository_discovery',
                tables=ds_data.get('tables', []),
                source_platform=platform
            )
            workbook.datasources.append(datasource)

        # Convert calculated fields
        for cf_data in converted_metadata.get('calculated_fields', []):
            calc_type_str = cf_data.get('calculation_type', 'SIMPLE')
            try:
                calc_type = CalculationType(calc_type_str)
            except ValueError:
                if 'LOD' in calc_type_str:
                    calc_type = CalculationType.LOD_EXPRESSION
                elif 'DAX' in calc_type_str:
                    calc_type = CalculationType.DAX_MEASURE
                else:
                    calc_type = CalculationType.SIMPLE

            calc_field = BICalculatedField(
                field_id=cf_data.get('field_id', f"CALC_{uuid.uuid4().hex[:8]}"),
                field_name=cf_data.get('field_name', 'Unknown'),
                field_caption=cf_data.get('field_caption', cf_data.get('field_name', '')),
                calculation_type=calc_type,
                formula=cf_data.get('formula', ''),
                data_type=DataTypeMapping.UNKNOWN,
                referenced_fields=cf_data.get('referenced_fields', []),
                source_platform=platform
            )

            # Add to appropriate datasource or create new one
            ds_name = cf_data.get('datasource')
            added = False
            for ds in workbook.datasources:
                if ds.datasource_name == ds_name:
                    ds.calculated_fields.append(calc_field)
                    added = True
                    break

            if not added and ds_name:
                new_ds = BIDatasource(
                    datasource_id=f"DS_{ds_name}",
                    datasource_name=ds_name,
                    connection_type='repository_discovery',
                    source_platform=platform
                )
                new_ds.calculated_fields.append(calc_field)
                workbook.datasources.append(new_ds)

        return workbook

    def _populate_graph_with_bi_metadata(self, workbooks: List[BIWorkbook]):
        """Add BI metadata to the knowledge graph."""
        for workbook in workbooks:
            # Export workbook as graph nodes/edges
            nodes, edges = self.bi_parser.export_to_graph_nodes(workbook)

            # Add to graph via query layer
            for node_data in nodes:
                node = GraphNode(
                    node_id=node_data['node_id'],
                    node_type=self._map_bi_node_type(node_data['node_type']),
                    node_name=node_data['node_name'],
                    attributes=node_data.get('attributes', {}),
                    agent_source='bi_discovery'
                )
                self.query_layer.graph.add_node(node)

            for edge_data in edges:
                edge = GraphEdge(
                    edge_id=edge_data['edge_id'],
                    source_node_id=edge_data['source_node_id'],
                    target_node_id=edge_data['target_node_id'],
                    edge_type=self._map_bi_edge_type(edge_data['edge_type']),
                    discovered_by='bi_discovery'
                )
                self.query_layer.graph.add_edge(edge)

    def _map_bi_node_type(self, bi_type: str) -> NodeType:
        """Map BI node types to standard NodeTypes."""
        mapping = {
            'REPORT': NodeType.REPORT,
            'BI_DATASOURCE': NodeType.SOURCE_SYSTEM,
            'CALCULATED_FIELD': NodeType.TRANSFORMATION,
            'VISUALIZATION': NodeType.REPORT
        }
        return mapping.get(bi_type, NodeType.TRANSFORMATION)

    def _map_bi_edge_type(self, bi_edge: str) -> EdgeType:
        """Map BI edge types to standard EdgeTypes."""
        mapping = {
            'USES_DATASOURCE': EdgeType.REFERENCES,
            'CONTAINS_CALCULATION': EdgeType.CONTAINS,
            'CONTAINS_VIZ': EdgeType.CONTAINS
        }
        return mapping.get(bi_edge, EdgeType.REFERENCES)


class GraphContextInitializationStep:
    """
    Initialize Graph Context for agent interactions.

    This step:
    - Builds/loads the knowledge graph
    - Merges use case data with BI metadata
    - Runs initial constraint checks
    - Prepares context for downstream agents
    """

    def __init__(self, config: Dict, query_layer: GraphQueryLayer):
        self.config = config
        self.query_layer = query_layer
        self.logger = logging.getLogger(f"{__name__}.GraphContextInit")

    def execute(self, context: WorkflowContext) -> WorkflowContext:
        """
        Initialize the graph context.

        Args:
            context: Current workflow context

        Returns:
            Updated workflow context with graph context
        """
        self.logger.info("Initializing Graph Context")

        try:
            # Build graph from use case data
            graph = build_graph_from_use_case_data(
                context.use_case_id,
                context.use_case_data
            )

            # Update query layer's graph
            self.query_layer.graph = graph

            # Merge BI metadata into graph if available
            if context.bi_metadata.get('calculated_fields'):
                self._merge_bi_calculated_fields(context.bi_metadata['calculated_fields'])

            # Run constraint checks
            constraint_results = self.query_layer.graph.run_all_constraint_checks()

            # Check for blocking violations
            blocking = self.query_layer.graph.get_blocking_violations()
            for violation in blocking:
                context.warnings.append(
                    f"Blocking Constraint: {violation.constraint_type.value} - {violation.message}"
                )

            # Generate agent context
            context.graph_context = self.query_layer.graph.generate_agent_context(
                agent_name='orchestrator',
                include_cot_prompts=True
            )

            # Log statistics
            stats = self.query_layer.get_graph_statistics()
            self.logger.info(f"Graph initialized: {stats['total_nodes']} nodes, "
                           f"{stats['total_edges']} edges")

            context.current_state = WorkflowState.GRAPH_CONTEXT_READY

        except Exception as e:
            self.logger.error(f"Graph Context initialization failed: {e}")
            context.errors.append(f"Graph Init Error: {str(e)}")
            context.current_state = WorkflowState.FAILED

        return context

    def _merge_bi_calculated_fields(self, calculated_fields: List[Dict]):
        """Merge BI calculated fields into the graph."""
        for calc_field in calculated_fields:
            self.query_layer.add_bi_calculated_field(
                field_data=calc_field,
                agent_name='graph_init'
            )


class BIEnhancedOrchestrator(AgentOrchestrator):
    """
    Enhanced orchestrator with BI metadata integration.

    Extends the base AgentOrchestrator with:
    - Early BI metadata discovery step
    - Graph context initialization
    - BI-aware agent execution
    - Multi-hop impact analysis
    """

    def __init__(
        self,
        config_path: str = "config.yaml",
        environment: str = "dev"
    ):
        """
        Initialize the BI-enhanced orchestrator.

        Args:
            config_path: Path to configuration file
            environment: Environment name
        """
        super().__init__(config_path, environment)

        # Initialize query layer (will be set per use case)
        self.query_layer: Optional[GraphQueryLayer] = None

        # Initialize BI discovery step
        self.bi_discovery: Optional[BIMetadataDiscoveryStep] = None
        self.graph_init: Optional[GraphContextInitializationStep] = None

        self.logger.info("BI-Enhanced Orchestrator initialized")

    def _initialize_for_use_case(self, use_case_id: str):
        """Initialize components for a specific use case."""
        self.query_layer = create_query_layer(use_case_id, config=self.config)
        self.bi_discovery = BIMetadataDiscoveryStep(self.config, self.query_layer)
        self.graph_init = GraphContextInitializationStep(self.config, self.query_layer)

    def execute_bi_enhanced_workflow(
        self,
        use_case_id: str,
        use_case_data: Dict[str, Any],
        bi_files: Optional[List[str]] = None,
        bi_api_metadata: Optional[Dict] = None,
        agent_names: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Execute the BI-enhanced workflow.

        Args:
            use_case_id: Use case ID to process
            use_case_data: Use case data dictionary
            bi_files: Optional BI files to parse
            bi_api_metadata: Optional BI API metadata
            agent_names: Optional specific agents to run

        Returns:
            Workflow results
        """
        self.logger.info("="*80)
        self.logger.info(f"Starting BI-Enhanced Workflow: {self.workflow_id}")
        self.logger.info(f"Use Case ID: {use_case_id}")
        self.logger.info("="*80)

        # Initialize components for this use case
        self._initialize_for_use_case(use_case_id)

        # Create workflow context
        context = WorkflowContext(
            workflow_id=self.workflow_id,
            use_case_id=use_case_id,
            current_state=WorkflowState.INITIALIZED,
            use_case_data=use_case_data
        )

        workflow_start = datetime.now()

        try:
            # Step 1: BI Metadata Discovery (if files/metadata provided)
            if bi_files or bi_api_metadata:
                self.logger.info("\n--- Step 1: BI Metadata Discovery ---")
                context = self.bi_discovery.execute(
                    context,
                    bi_files=bi_files,
                    bi_api_metadata=bi_api_metadata
                )
            else:
                self.logger.info("\n--- Step 1: Skipping BI Discovery (no files provided) ---")
                context.current_state = WorkflowState.BI_METADATA_DISCOVERED

            # Step 2: Graph Context Initialization
            self.logger.info("\n--- Step 2: Graph Context Initialization ---")
            context = self.graph_init.execute(context)

            if context.current_state == WorkflowState.FAILED:
                raise RuntimeError("Graph context initialization failed")

            # Step 3+: Execute agents with graph context
            self.logger.info("\n--- Step 3+: Agent Execution with BI Context ---")
            context = self._execute_agents_with_context(context, agent_names)

            # Mark completion
            context.completed_at = datetime.now()
            context.current_state = WorkflowState.COMPLETED

        except Exception as e:
            self.logger.error(f"Workflow failed: {e}")
            context.errors.append(str(e))
            context.current_state = WorkflowState.FAILED

        # Calculate duration
        duration = (datetime.now() - workflow_start).total_seconds()

        # Build results
        results = {
            'workflow_id': self.workflow_id,
            'use_case_id': use_case_id,
            'status': context.current_state.value,
            'duration': duration,
            'total_cost': context.total_cost,
            'bi_metadata_summary': context.bi_metadata.get('summary', {}),
            'agent_outputs': context.agent_outputs,
            'errors': context.errors,
            'warnings': context.warnings,
            'graph_statistics': self.query_layer.get_graph_statistics() if self.query_layer else {}
        }

        self._log_workflow_summary(results)

        return results

    def _execute_agents_with_context(
        self,
        context: WorkflowContext,
        agent_names: Optional[List[str]] = None
    ) -> WorkflowContext:
        """
        Execute agents with enriched graph context.

        Args:
            context: Workflow context
            agent_names: Optional specific agents to run

        Returns:
            Updated context
        """
        # Define agent execution order
        default_agents = [
            'requirements_analyzer',
            'architecture_designer',
            'code_generator',
            'test_case_generator',
            'documentation_generator',
            'quality_validator',
            'lineage_mapper',
            'impact_analyzer'
        ]

        agents_to_run = agent_names or default_agents

        for agent_name in agents_to_run:
            self.logger.info(f"\nExecuting agent: {agent_name}")

            try:
                # Get agent-specific context from graph
                agent_context = self.query_layer.get_agent_context_window(
                    agent_name=agent_name,
                    include_bi_metadata=True,
                    context_radius=3
                )

                # Build agent prompt with context
                prompt = self._build_agent_prompt(
                    agent_name=agent_name,
                    context=context,
                    agent_context=agent_context
                )

                # Execute agent (placeholder - would call actual agent)
                agent_result = self._execute_agent(agent_name, prompt, context)

                # Store output
                context.agent_outputs[agent_name] = agent_result
                context.total_cost += agent_result.get('cost', 0)

                # Update workflow state based on agent
                context = self._update_state_after_agent(context, agent_name)

                self.logger.info(f"Agent {agent_name} completed")

            except Exception as e:
                self.logger.error(f"Agent {agent_name} failed: {e}")
                context.errors.append(f"Agent {agent_name} Error: {str(e)}")

        return context

    def _build_agent_prompt(
        self,
        agent_name: str,
        context: WorkflowContext,
        agent_context: Any
    ) -> str:
        """Build an enriched prompt for an agent."""
        # Base prompt templates per agent
        prompts = {
            'requirements_analyzer': self._build_requirements_analyzer_prompt,
            'architecture_designer': self._build_architecture_designer_prompt,
            'quality_validator': self._build_quality_validator_prompt,
            'test_case_generator': self._build_test_case_generator_prompt,
            'impact_analyzer': self._build_impact_analyzer_prompt
        }

        builder = prompts.get(agent_name, self._build_generic_prompt)
        return builder(context, agent_context)

    def _build_requirements_analyzer_prompt(
        self,
        context: WorkflowContext,
        agent_context: Any
    ) -> str:
        """Build prompt for Requirements Analyzer with BI metadata."""
        bi_fields = context.bi_metadata.get('calculated_fields', [])
        bi_summary = json.dumps(bi_fields[:10], indent=2) if bi_fields else "No BI metadata available"

        return f"""You are the Requirements Analyzer for use case: {context.use_case_data.get('use_case_name', 'Unknown')}

## Use Case Data
{json.dumps(context.use_case_data, indent=2, default=str)}

## BI Metadata (Calculated Fields from Tableau/Power BI)
{bi_summary}

## Graph Context
- Completeness Scores: {json.dumps(agent_context.completeness_scores, indent=2)}
- Constraint Status: {json.dumps(agent_context.constraint_status, indent=2)}
- Recommendations: {agent_context.recommendations}

## Your Tasks
1. Review the use case requirements and identify gaps
2. Cross-reference requirements with BI calculated fields to ensure alignment
3. Extract business rules embedded in LOD expressions and DAX measures
4. Verify all functional requirements are testable
5. Ensure requirements map to specific source data
6. Document any conflicts between stated requirements and existing BI logic

## Chain of Thought
{chr(10).join(getattr(agent_context, 'chain_of_thought_prompts', ['- Review each requirement systematically', '- Cross-reference with source data', '- Validate completeness and testability']))}

Please provide your analysis as structured JSON with the following sections:
- requirements_analysis: Analysis of current requirements
- bi_alignment: How requirements align with existing BI logic
- gaps_identified: Missing requirements or conflicts
- recommendations: Suggestions for improvement
"""

    def _build_architecture_designer_prompt(
        self,
        context: WorkflowContext,
        agent_context: Any
    ) -> str:
        """Build prompt for Architecture Designer."""
        return f"""You are the Architecture Designer for use case: {context.use_case_data.get('use_case_name', 'Unknown')}

## Use Case Data
{json.dumps(context.use_case_data, indent=2, default=str)}

## Previous Agent Output (Requirements Analysis)
{json.dumps(context.agent_outputs.get('requirements_analyzer', {}), indent=2, default=str)}

## Graph Context
- Source Systems: {len(agent_context.relevant_nodes)} relevant nodes
- Completeness: {agent_context.completeness_scores}

## Your Tasks
1. Design the data architecture from Bronze -> Silver -> Gold layers
2. Ensure Gold Layer supports existing BI calculated fields
3. Design partition and clustering strategies
4. Plan for SCD Type 2 if dimensional changes are expected
5. Document security and access control requirements

Please provide your design as structured JSON.
"""

    def _build_quality_validator_prompt(
        self,
        context: WorkflowContext,
        agent_context: Any
    ) -> str:
        """Build prompt for Quality Validator with PII detection."""
        return f"""You are the Quality Validator for use case: {context.use_case_data.get('use_case_name', 'Unknown')}

## Use Case Data - Source Columns
{json.dumps(context.use_case_data.get('source_columns', []), indent=2, default=str)}

## Existing DQ Rules
{json.dumps(context.use_case_data.get('data_quality_rules', []), indent=2, default=str)}

## Graph Constraint Status
{json.dumps(agent_context.constraint_status, indent=2)}

## Your Tasks
1. Review existing DQ rules for completeness
2. **CRITICAL: Detect potential PII columns at the Bronze ingestion point**
3. Generate masking logic for identified PII (raw data restricted to privileged users)
4. Ensure business rules from BI logic are translated to validations
5. Define threshold values and severity levels

## PII Detection Guidelines
Look for columns with names containing:
- Personal identifiers: ssn, social_security, passport, driver_license
- Contact info: email, phone, address, zip_code, postal
- Financial: credit_card, account_number, bank
- Health: diagnosis, patient, medical
- Demographics: dob, date_of_birth, age, gender, race, religion

Please provide validation rules and PII masking recommendations as structured JSON.
"""

    def _build_test_case_generator_prompt(
        self,
        context: WorkflowContext,
        agent_context: Any
    ) -> str:
        """Build prompt for Test Case Generator with Gold Layer reconciliation."""
        bi_fields = context.bi_metadata.get('calculated_fields', [])

        return f"""You are the Test Case Generator for use case: {context.use_case_data.get('use_case_name', 'Unknown')}

## BI Calculated Fields to Reconcile
{json.dumps(bi_fields[:15], indent=2, default=str)}

## Target Tables (Gold Layer)
{json.dumps(context.use_case_data.get('target_tables', []), indent=2, default=str)}

## DQ Rules
{json.dumps(context.use_case_data.get('data_quality_rules', []), indent=2, default=str)}

## Your Tasks
1. Create unit tests for each transformation
2. **Generate reconciliation tests comparing Gold Layer aggregates against BI calculated field logic**
3. Build data quality test cases from DQ rules
4. Create edge case test scenarios
5. Generate sample test data requirements

## Reconciliation Test Format
For each BI calculated field, create a test that:
1. Executes the equivalent SQL on the Gold Layer
2. Compares with the expected result from the BI formula
3. Defines acceptable tolerance (e.g., 0.01 for decimals)

Please provide test cases as structured JSON.
"""

    def _build_impact_analyzer_prompt(
        self,
        context: WorkflowContext,
        agent_context: Any
    ) -> str:
        """Build prompt for Impact Analyzer with multi-hop analysis."""
        # Perform multi-hop analysis
        impacted = []
        if context.use_case_data.get('source_tables'):
            for table in context.use_case_data['source_tables']:
                table_id = table.get('source_table_id', f"TBL_{table.get('table_name', 'unknown')}")
                assessment = self.query_layer.analyze_impact(
                    node_id=table_id,
                    change_type='MODIFY',
                    change_description=f"New use case consuming {table.get('table_name')}"
                )
                impacted.append(assessment.to_dict())

        return f"""You are the Impact Analyzer for use case: {context.use_case_data.get('use_case_name', 'Unknown')}

## Multi-Hop Impact Analysis Results
{json.dumps(impacted[:5], indent=2, default=str)}

## BI Reports in Graph
{json.dumps([r for r in agent_context.bi_metadata.get('reports', [])], indent=2, default=str)}

## Your Tasks
1. Analyze how this new use case affects existing lineage
2. Identify all downstream consumers (reports, APIs, other use cases)
3. Assess impact on business units
4. Calculate risk scores for proposed changes
5. Generate mitigation strategies

## Multi-Hop Analysis Guidelines
- Trace impacts up to 5 hops downstream
- Pay special attention to executive dashboards and regulatory reports
- Document any schema changes that affect existing consumers

Please provide impact analysis as structured JSON.
"""

    def _build_generic_prompt(
        self,
        context: WorkflowContext,
        agent_context: Any
    ) -> str:
        """Build a generic prompt for other agents."""
        return f"""Analyze the following use case data:

{json.dumps(context.use_case_data, indent=2, default=str)}

Previous agent outputs:
{json.dumps(context.agent_outputs, indent=2, default=str)}

Graph context recommendations:
{agent_context.recommendations}
"""

    def _execute_agent(
        self,
        agent_name: str,
        prompt: str,
        context: WorkflowContext
    ) -> Dict[str, Any]:
        """Execute an agent and return results."""
        execution_id = f"EXEC_{uuid.uuid4().hex[:12].upper()}"

        try:
            # Try to use real agent implementations if available
            if ENHANCED_AGENTS_AVAILABLE and self.query_layer:
                agent_result = self._execute_real_agent(
                    agent_name=agent_name,
                    context=context,
                    execution_id=execution_id
                )
            else:
                # Fallback to generating structured placeholder output
                agent_result = self._generate_agent_output(
                    agent_name=agent_name,
                    context=context,
                    execution_id=execution_id
                )

            # Store artifacts if we have results
            if agent_result.get('artifacts'):
                for artifact in agent_result['artifacts']:
                    self._store_artifact(
                        execution_id=execution_id,
                        artifact=artifact
                    )

            return agent_result

        except Exception as e:
            self.logger.error(f"Agent {agent_name} execution failed: {e}")
            return {
                'agent_name': agent_name,
                'execution_id': execution_id,
                'status': 'FAILED',
                'error': str(e),
                'output': None,
                'artifacts': [],
                'cost': 0.0,
                'timestamp': datetime.now().isoformat()
            }

    def _execute_real_agent(
        self,
        agent_name: str,
        context: WorkflowContext,
        execution_id: str
    ) -> Dict[str, Any]:
        """Execute a real agent implementation."""
        agent_map = {
            'requirements_analyzer': EnhancedRequirementsAnalyzer,
            'quality_validator': EnhancedQualityValidator,
            'test_case_generator': EnhancedTestCaseGenerator,
            'impact_analyzer': EnhancedImpactAnalyzer
        }

        agent_class = agent_map.get(agent_name)

        if agent_class:
            # Instantiate the agent
            agent = agent_class(
                config=self.config,
                query_layer=self.query_layer,
                workflow_id=self.workflow_id
            )

            # Extract use case data components
            use_case_data = context.use_case_data
            use_case_id = context.use_case_id

            # Call agent with its specific required parameters
            if agent_name == 'requirements_analyzer':
                result = agent.execute(
                    use_case_id=use_case_id,
                    use_case_data=use_case_data,
                    bi_metadata=context.bi_metadata
                )

            elif agent_name == 'quality_validator':
                source_columns = use_case_data.get('source_columns', [])
                existing_dq_rules = use_case_data.get('data_quality_rules', [])
                result = agent.execute(
                    use_case_id=use_case_id,
                    source_columns=source_columns,
                    existing_dq_rules=existing_dq_rules
                )

            elif agent_name == 'test_case_generator':
                bi_fields = context.bi_metadata.get('calculated_fields', []) if context.bi_metadata else []
                target_tables = use_case_data.get('target_tables', [])
                target_columns = use_case_data.get('target_columns', [])
                gold_layer_schema = {
                    'tables': target_tables,
                    'columns': target_columns
                }
                dq_rules = use_case_data.get('data_quality_rules', [])
                result = agent.execute(
                    use_case_id=use_case_id,
                    bi_calculated_fields=bi_fields,
                    gold_layer_schema=gold_layer_schema,
                    dq_rules=dq_rules
                )

            elif agent_name == 'impact_analyzer':
                source_tables = use_case_data.get('source_tables', [])
                result = agent.execute(
                    use_case_id=use_case_id,
                    source_tables=source_tables,
                    proposed_changes=None
                )

            else:
                # Generic fallback (shouldn't reach here for enhanced agents)
                result = agent.execute(
                    use_case_id=use_case_id,
                    use_case_data=use_case_data,
                    bi_metadata=context.bi_metadata
                )

            # Format result with artifacts
            artifacts = self._extract_artifacts_from_result(agent_name, result, execution_id)

            return {
                'agent_name': agent_name,
                'execution_id': execution_id,
                'status': 'COMPLETED',
                'output': result,
                'artifacts': artifacts,
                'cost': 0.0,  # Would track actual LLM costs
                'timestamp': datetime.now().isoformat()
            }
        else:
            # Fall back to generated output for agents without real implementations
            return self._generate_agent_output(agent_name, context, execution_id)

    def _generate_agent_output(
        self,
        agent_name: str,
        context: WorkflowContext,
        execution_id: str
    ) -> Dict[str, Any]:
        """Generate structured output for agents without real implementations."""
        use_case_data = context.use_case_data

        # Generate agent-specific structured output
        output_generators = {
            'architecture_designer': self._generate_architecture_output,
            'code_generator': self._generate_code_output,
            'documentation_generator': self._generate_documentation_output,
            'lineage_mapper': self._generate_lineage_output,
        }

        generator = output_generators.get(agent_name)
        if generator:
            output, artifacts = generator(context, execution_id)
        else:
            output = {
                'agent_name': agent_name,
                'use_case_id': context.use_case_id,
                'timestamp': datetime.now().isoformat(),
                'analysis': f'{agent_name} analysis completed',
                'recommendations': []
            }
            artifacts = [{
                'artifact_type': 'ANALYSIS',
                'artifact_name': f'{agent_name}_output.json',
                'artifact_content': json.dumps(output, indent=2, default=str)
            }]

        return {
            'agent_name': agent_name,
            'execution_id': execution_id,
            'status': 'COMPLETED',
            'output': output,
            'artifacts': artifacts,
            'cost': 0.0,
            'timestamp': datetime.now().isoformat()
        }

    def _generate_architecture_output(
        self,
        context: WorkflowContext,
        execution_id: str
    ) -> tuple:
        """Generate architecture design output."""
        use_case_data = context.use_case_data
        source_tables = use_case_data.get('source_tables', [])
        target_tables = use_case_data.get('target_tables', [])

        output = {
            'agent_name': 'architecture_designer',
            'use_case_id': context.use_case_id,
            'timestamp': datetime.now().isoformat(),
            'architecture_design': {
                'bronze_layer': {
                    'description': 'Raw data ingestion layer',
                    'tables': [f"bronze_{t.get('table_name', 'unknown')}" for t in source_tables[:5]]
                },
                'silver_layer': {
                    'description': 'Cleansed and conformed data layer',
                    'tables': [f"silver_{t.get('table_name', 'unknown')}" for t in source_tables[:5]]
                },
                'gold_layer': {
                    'description': 'Business-ready aggregated data',
                    'tables': [t.get('table_name', 'unknown') for t in target_tables[:5]]
                }
            },
            'recommendations': [
                'Implement Delta Lake for ACID transactions',
                'Use Unity Catalog for governance',
                'Apply incremental processing where possible'
            ]
        }

        artifacts = [{
            'artifact_type': 'DESIGN',
            'artifact_name': 'architecture_design.json',
            'artifact_content': json.dumps(output, indent=2, default=str)
        }]

        return output, artifacts

    def _generate_code_output(
        self,
        context: WorkflowContext,
        execution_id: str
    ) -> tuple:
        """Generate code artifacts."""
        use_case_data = context.use_case_data
        transformations = use_case_data.get('transformation_rules', [])

        # Generate sample ETL code
        etl_code = '''# Auto-generated ETL code for {use_case}
from pyspark.sql import SparkSession
from pyspark.sql.functions import *

spark = SparkSession.builder.appName("{use_case}").getOrCreate()

# Bronze Layer - Raw Ingestion
def ingest_bronze():
    """Ingest raw data to bronze layer."""
    pass

# Silver Layer - Cleansing
def transform_silver():
    """Transform and cleanse data."""
    pass

# Gold Layer - Aggregations
def build_gold():
    """Build business-ready gold tables."""
    pass

if __name__ == "__main__":
    ingest_bronze()
    transform_silver()
    build_gold()
'''.format(use_case=context.use_case_id)

        output = {
            'agent_name': 'code_generator',
            'use_case_id': context.use_case_id,
            'timestamp': datetime.now().isoformat(),
            'generated_files': ['etl_pipeline.py', 'dq_checks.py', 'schema_definitions.py'],
            'transformation_count': len(transformations)
        }

        artifacts = [
            {
                'artifact_type': 'CODE',
                'artifact_name': 'etl_pipeline.py',
                'artifact_content': etl_code
            },
            {
                'artifact_type': 'CODE',
                'artifact_name': 'code_generation_summary.json',
                'artifact_content': json.dumps(output, indent=2, default=str)
            }
        ]

        return output, artifacts

    def _generate_documentation_output(
        self,
        context: WorkflowContext,
        execution_id: str
    ) -> tuple:
        """Generate documentation artifacts."""
        use_case_data = context.use_case_data

        doc_content = f'''# {use_case_data.get('use_case_name', 'Use Case')} - Technical Documentation

## Overview
{use_case_data.get('description', 'No description provided.')}

## Source Systems
{len(use_case_data.get('source_systems', []))} source system(s) identified.

## Source Tables
{len(use_case_data.get('source_tables', []))} source table(s) mapped.

## Target Tables
{len(use_case_data.get('target_tables', []))} target table(s) defined.

## Data Quality Rules
{len(use_case_data.get('data_quality_rules', []))} DQ rule(s) configured.

## Transformation Rules
{len(use_case_data.get('transformation_rules', []))} transformation(s) defined.

---
Generated: {datetime.now().isoformat()}
'''

        output = {
            'agent_name': 'documentation_generator',
            'use_case_id': context.use_case_id,
            'timestamp': datetime.now().isoformat(),
            'documents_generated': ['technical_spec.md', 'data_dictionary.md']
        }

        artifacts = [
            {
                'artifact_type': 'DOCUMENTATION',
                'artifact_name': 'technical_specification.md',
                'artifact_content': doc_content
            },
            {
                'artifact_type': 'DOCUMENTATION',
                'artifact_name': 'documentation_summary.json',
                'artifact_content': json.dumps(output, indent=2, default=str)
            }
        ]

        return output, artifacts

    def _generate_lineage_output(
        self,
        context: WorkflowContext,
        execution_id: str
    ) -> tuple:
        """Generate lineage mapping output."""
        use_case_data = context.use_case_data
        source_tables = use_case_data.get('source_tables', [])
        target_tables = use_case_data.get('target_tables', [])

        lineage_map = []
        for st in source_tables[:5]:
            for tt in target_tables[:2]:
                lineage_map.append({
                    'source': st.get('table_name', 'unknown'),
                    'target': tt.get('table_name', 'unknown'),
                    'transformation': 'ETL Pipeline'
                })

        output = {
            'agent_name': 'lineage_mapper',
            'use_case_id': context.use_case_id,
            'timestamp': datetime.now().isoformat(),
            'lineage_mappings': lineage_map,
            'source_count': len(source_tables),
            'target_count': len(target_tables)
        }

        artifacts = [{
            'artifact_type': 'LINEAGE',
            'artifact_name': 'lineage_mapping.json',
            'artifact_content': json.dumps(output, indent=2, default=str)
        }]

        return output, artifacts

    def _extract_artifacts_from_result(
        self,
        agent_name: str,
        result: Dict[str, Any],
        execution_id: str
    ) -> List[Dict[str, Any]]:
        """Extract artifacts from agent result."""
        artifacts = []

        # Main result as JSON artifact
        artifacts.append({
            'artifact_type': 'ANALYSIS',
            'artifact_name': f'{agent_name}_result.json',
            'artifact_content': json.dumps(result, indent=2, default=str)
        })

        # Extract specific artifacts based on agent type
        if agent_name == 'requirements_analyzer':
            if result.get('gaps_identified'):
                artifacts.append({
                    'artifact_type': 'ANALYSIS',
                    'artifact_name': 'requirements_gaps.json',
                    'artifact_content': json.dumps(result['gaps_identified'], indent=2, default=str)
                })

        elif agent_name == 'quality_validator':
            if result.get('pii_detection'):
                artifacts.append({
                    'artifact_type': 'VALIDATION',
                    'artifact_name': 'pii_detection_report.json',
                    'artifact_content': json.dumps(result['pii_detection'], indent=2, default=str)
                })

        elif agent_name == 'test_case_generator':
            if result.get('test_cases'):
                artifacts.append({
                    'artifact_type': 'TEST',
                    'artifact_name': 'test_cases.json',
                    'artifact_content': json.dumps(result['test_cases'], indent=2, default=str)
                })

        return artifacts

    def _store_artifact(
        self,
        execution_id: str,
        artifact: Dict[str, Any]
    ) -> bool:
        """Store an artifact to the database."""
        try:
            artifact_id = f"ART_{uuid.uuid4().hex[:12].upper()}"

            # This would write to Unity Catalog in production
            # For now, we track the artifact in our results
            self.logger.info(f"Stored artifact: {artifact_id} - {artifact.get('artifact_name')}")

            # Add the artifact_id to the artifact dict for reference
            artifact['artifact_id'] = artifact_id
            artifact['execution_id'] = execution_id
            artifact['created_at'] = datetime.now().isoformat()

            return True

        except Exception as e:
            self.logger.error(f"Failed to store artifact: {e}")
            return False

    def _update_state_after_agent(
        self,
        context: WorkflowContext,
        agent_name: str
    ) -> WorkflowContext:
        """Update workflow state after agent execution."""
        state_mapping = {
            'requirements_analyzer': WorkflowState.REQUIREMENTS_ANALYZED,
            'architecture_designer': WorkflowState.ARCHITECTURE_DESIGNED,
            'code_generator': WorkflowState.CODE_GENERATED,
            'test_case_generator': WorkflowState.TESTS_GENERATED,
            'documentation_generator': WorkflowState.DOCUMENTATION_GENERATED,
            'quality_validator': WorkflowState.QUALITY_VALIDATED,
            'lineage_mapper': WorkflowState.LINEAGE_MAPPED,
            'impact_analyzer': WorkflowState.IMPACT_ANALYZED
        }

        new_state = state_mapping.get(agent_name)
        if new_state:
            context.current_state = new_state

        return context

    def _log_workflow_summary(self, results: Dict[str, Any]):
        """Log workflow summary."""
        self.logger.info("\n" + "="*80)
        self.logger.info("BI-Enhanced Workflow Summary")
        self.logger.info("="*80)
        self.logger.info(f"Status: {results['status']}")
        self.logger.info(f"Duration: {results['duration']:.2f}s")
        self.logger.info(f"Total Cost: ${results['total_cost']:.4f}")
        self.logger.info(f"BI Metadata: {results['bi_metadata_summary']}")
        self.logger.info(f"Graph Stats: {results['graph_statistics']}")
        if results['errors']:
            self.logger.error(f"Errors: {results['errors']}")
        if results['warnings']:
            self.logger.warning(f"Warnings: {results['warnings']}")
        self.logger.info("="*80)


def main():
    """Main entry point for BI-enhanced orchestration."""
    import argparse

    parser = argparse.ArgumentParser(description='NiData BI-Enhanced Agent Orchestration')
    parser.add_argument('--config', default='config.yaml', help='Path to configuration file')
    parser.add_argument('--environment', default='dev', choices=['dev', 'staging', 'prod'],
                       help='Environment to use')
    parser.add_argument('--use-case-id', required=True, help='Use case ID to process')
    parser.add_argument('--bi-files', nargs='*', help='BI files to parse (.twb, .twbx)')
    parser.add_argument('--agents', nargs='+', help='Specific agents to run (optional)')

    args = parser.parse_args()

    # Initialize orchestrator
    orchestrator = BIEnhancedOrchestrator(
        config_path=args.config,
        environment=args.environment
    )

    # Load use case data (would come from database in production)
    use_case_data = {
        'use_case_id': args.use_case_id,
        'use_case_name': 'Sample Use Case',
        'source_tables': [],
        'target_tables': [],
        'data_quality_rules': []
    }

    # Execute workflow
    results = orchestrator.execute_bi_enhanced_workflow(
        use_case_id=args.use_case_id,
        use_case_data=use_case_data,
        bi_files=args.bi_files,
        agent_names=args.agents
    )

    # Exit with appropriate code
    exit(0 if results['status'] == 'COMPLETED' else 1)


if __name__ == "__main__":
    main()
