"""
NiData Graph Query Layer
Helper functions for agents to read/write state to the shared graph fabric.

This module provides:
- Multi-hop traversal queries for lineage and impact analysis
- Context retrieval for agent reasoning
- Graph state persistence to Unity Catalog / PostgreSQL
- Cross-reference resolution between BI logic and source metadata
- Long-term memory management for entity relationships
"""

import json
import logging
import uuid
from typing import Dict, List, Optional, Any, Set, Tuple, Generator
from datetime import datetime
from dataclasses import dataclass, field, asdict
from enum import Enum
from collections import deque

from agent_knowledge_graph import (
    AgentKnowledgeGraph,
    GraphNode,
    GraphEdge,
    NodeType,
    EdgeType,
    ConstraintType,
    AgentContext
)

logger = logging.getLogger(__name__)


class TraversalDirection(str, Enum):
    """Direction for graph traversal."""
    UPSTREAM = "UPSTREAM"  # Towards sources
    DOWNSTREAM = "DOWNSTREAM"  # Towards targets/reports
    BIDIRECTIONAL = "BIDIRECTIONAL"


class ImpactSeverity(str, Enum):
    """Severity levels for impact analysis."""
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


@dataclass
class TraversalResult:
    """Result of a graph traversal operation."""
    start_node_id: str
    visited_nodes: List[str]
    paths: List[List[str]]
    total_hops: int
    edge_types_traversed: Set[str]
    node_types_found: Dict[str, int]
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            'start_node_id': self.start_node_id,
            'visited_nodes': self.visited_nodes,
            'paths': self.paths,
            'total_hops': self.total_hops,
            'edge_types_traversed': list(self.edge_types_traversed),
            'node_types_found': self.node_types_found,
            'metadata': self.metadata
        }


@dataclass
class ImpactAssessment:
    """Assessment of impact from a change."""
    change_description: str
    impacted_nodes: List[Dict[str, Any]]
    impacted_reports: List[Dict[str, Any]]
    impacted_business_units: List[str]
    severity: ImpactSeverity
    risk_score: float
    mitigation_recommendations: List[str]
    affected_lineage_paths: List[List[str]]

    def to_dict(self) -> Dict:
        return {
            **asdict(self),
            'severity': self.severity.value
        }


@dataclass
class LineageChain:
    """Represents a complete data lineage chain."""
    chain_id: str
    source_node_id: str
    target_node_id: str
    intermediate_nodes: List[str]
    transformations: List[Dict[str, Any]]
    total_hops: int
    is_complete: bool
    gaps: List[str]

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class ContextWindow:
    """Context window for agent reasoning."""
    use_case_id: str
    focal_node_id: Optional[str]
    relevant_nodes: List[Dict[str, Any]]
    relevant_edges: List[Dict[str, Any]]
    bi_metadata: Dict[str, Any]
    constraint_status: Dict[str, bool]
    completeness_scores: Dict[str, float]
    recommendations: List[str]
    previous_agent_findings: Dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict:
        return {
            **asdict(self),
            'timestamp': self.timestamp.isoformat()
        }


class GraphQueryLayer:
    """
    Query layer for agent interactions with the Knowledge Graph.

    Provides high-level operations for:
    - Multi-hop traversal
    - Impact analysis
    - Lineage tracking
    - Context retrieval
    - State persistence
    """

    def __init__(
        self,
        graph: AgentKnowledgeGraph,
        db_connection: Optional[Any] = None,
        config: Optional[Dict] = None
    ):
        """
        Initialize the Graph Query Layer.

        Args:
            graph: AgentKnowledgeGraph instance
            db_connection: Database connection for persistence
            config: Configuration dictionary
        """
        self.graph = graph
        self.db_connection = db_connection
        self.config = config or {}
        self.logger = logging.getLogger(f"{__name__}.GraphQueryLayer")

        # Cache for frequently accessed data
        self._traversal_cache: Dict[str, TraversalResult] = {}
        self._lineage_cache: Dict[str, LineageChain] = {}

    # -------------------------------------------------------------------------
    # MULTI-HOP TRAVERSAL
    # -------------------------------------------------------------------------

    def traverse_multi_hop(
        self,
        start_node_id: str,
        max_hops: int = 5,
        direction: TraversalDirection = TraversalDirection.BIDIRECTIONAL,
        edge_types: Optional[List[EdgeType]] = None,
        node_types: Optional[List[NodeType]] = None,
        stop_at_types: Optional[List[NodeType]] = None
    ) -> TraversalResult:
        """
        Perform multi-hop graph traversal from a starting node.

        Args:
            start_node_id: Starting node ID
            max_hops: Maximum number of hops (default: 5)
            direction: Traversal direction
            edge_types: Filter by edge types (None = all)
            node_types: Filter by node types (None = all)
            stop_at_types: Stop traversal when reaching these node types

        Returns:
            TraversalResult with all discovered nodes and paths
        """
        cache_key = f"{start_node_id}_{max_hops}_{direction.value}"
        if cache_key in self._traversal_cache:
            return self._traversal_cache[cache_key]

        visited: Set[str] = set()
        paths: List[List[str]] = []
        edge_types_found: Set[str] = set()
        node_types_found: Dict[str, int] = {}

        # BFS traversal
        queue = deque([(start_node_id, [start_node_id], 0)])
        visited.add(start_node_id)

        while queue:
            current_id, current_path, current_hop = queue.popleft()

            if current_hop >= max_hops:
                paths.append(current_path)
                continue

            # Get current node
            current_node = self.graph.get_node(current_id)
            if current_node:
                node_type_str = current_node.node_type.value if hasattr(current_node.node_type, 'value') else str(current_node.node_type)
                node_types_found[node_type_str] = node_types_found.get(node_type_str, 0) + 1

                # Check stop condition
                if stop_at_types and current_node.node_type in stop_at_types and current_hop > 0:
                    paths.append(current_path)
                    continue

            # Get edges based on direction
            edges_to_check = []
            if direction in [TraversalDirection.DOWNSTREAM, TraversalDirection.BIDIRECTIONAL]:
                edges_to_check.extend(self.graph.get_edges_from(current_id))
            if direction in [TraversalDirection.UPSTREAM, TraversalDirection.BIDIRECTIONAL]:
                edges_to_check.extend(self.graph.get_edges_to(current_id))

            found_neighbors = False
            for edge in edges_to_check:
                # Filter by edge type
                if edge_types and edge.edge_type not in edge_types:
                    continue

                edge_types_found.add(edge.edge_type.value if hasattr(edge.edge_type, 'value') else str(edge.edge_type))

                # Determine next node
                next_id = edge.target_node_id if edge.source_node_id == current_id else edge.source_node_id

                # Skip if already visited
                if next_id in visited:
                    continue

                # Filter by node type
                next_node = self.graph.get_node(next_id)
                if next_node and node_types and next_node.node_type not in node_types:
                    continue

                visited.add(next_id)
                new_path = current_path + [next_id]
                queue.append((next_id, new_path, current_hop + 1))
                found_neighbors = True

            if not found_neighbors and len(current_path) > 1:
                paths.append(current_path)

        result = TraversalResult(
            start_node_id=start_node_id,
            visited_nodes=list(visited),
            paths=paths,
            total_hops=max_hops,
            edge_types_traversed=edge_types_found,
            node_types_found=node_types_found
        )

        self._traversal_cache[cache_key] = result
        return result

    def find_paths_between(
        self,
        source_id: str,
        target_id: str,
        max_hops: int = 10
    ) -> List[List[str]]:
        """
        Find all paths between two nodes.

        Args:
            source_id: Source node ID
            target_id: Target node ID
            max_hops: Maximum path length

        Returns:
            List of paths (each path is a list of node IDs)
        """
        paths = []

        def dfs(current_id: str, current_path: List[str], visited: Set[str]):
            if len(current_path) > max_hops:
                return

            if current_id == target_id:
                paths.append(current_path.copy())
                return

            visited.add(current_id)

            # Check outgoing edges
            for edge in self.graph.get_edges_from(current_id):
                next_id = edge.target_node_id
                if next_id not in visited:
                    current_path.append(next_id)
                    dfs(next_id, current_path, visited)
                    current_path.pop()

            visited.remove(current_id)

        dfs(source_id, [source_id], set())
        return paths

    # -------------------------------------------------------------------------
    # IMPACT ANALYSIS
    # -------------------------------------------------------------------------

    def analyze_impact(
        self,
        node_id: str,
        change_type: str,
        change_description: str
    ) -> ImpactAssessment:
        """
        Analyze the impact of a change on downstream dependencies.

        Args:
            node_id: Node being changed
            change_type: Type of change (ADD, MODIFY, DELETE)
            change_description: Description of the change

        Returns:
            ImpactAssessment with affected nodes and recommendations
        """
        self.logger.info(f"Analyzing impact for node {node_id}: {change_type}")

        # Traverse downstream to find affected nodes
        downstream = self.traverse_multi_hop(
            start_node_id=node_id,
            max_hops=10,
            direction=TraversalDirection.DOWNSTREAM
        )

        impacted_nodes = []
        impacted_reports = []
        impacted_business_units = set()

        for visited_id in downstream.visited_nodes:
            if visited_id == node_id:
                continue

            node = self.graph.get_node(visited_id)
            if not node:
                continue

            node_info = {
                'node_id': node.node_id,
                'node_name': node.node_name,
                'node_type': node.node_type.value if hasattr(node.node_type, 'value') else str(node.node_type),
                'impact_distance': self._calculate_distance(node_id, visited_id, downstream.paths)
            }
            impacted_nodes.append(node_info)

            # Track impacted reports
            if node.node_type == NodeType.REPORT:
                impacted_reports.append({
                    'report_id': node.node_id,
                    'report_name': node.node_name,
                    'attributes': node.attributes
                })

            # Track impacted business units
            if node.node_type == NodeType.BUSINESS_UNIT:
                impacted_business_units.add(node.node_name)

        # Calculate severity based on impact
        severity = self._calculate_impact_severity(
            impacted_nodes,
            impacted_reports,
            change_type
        )

        # Calculate risk score
        risk_score = self._calculate_risk_score(
            impacted_nodes,
            impacted_reports,
            severity
        )

        # Generate mitigation recommendations
        recommendations = self._generate_mitigation_recommendations(
            change_type,
            impacted_nodes,
            impacted_reports,
            severity
        )

        return ImpactAssessment(
            change_description=change_description,
            impacted_nodes=impacted_nodes,
            impacted_reports=impacted_reports,
            impacted_business_units=list(impacted_business_units),
            severity=severity,
            risk_score=risk_score,
            mitigation_recommendations=recommendations,
            affected_lineage_paths=downstream.paths
        )

    def _calculate_distance(
        self,
        source_id: str,
        target_id: str,
        paths: List[List[str]]
    ) -> int:
        """Calculate minimum distance between two nodes."""
        min_distance = float('inf')
        for path in paths:
            if source_id in path and target_id in path:
                src_idx = path.index(source_id)
                tgt_idx = path.index(target_id)
                distance = abs(tgt_idx - src_idx)
                min_distance = min(min_distance, distance)
        return min_distance if min_distance != float('inf') else -1

    def _calculate_impact_severity(
        self,
        impacted_nodes: List[Dict],
        impacted_reports: List[Dict],
        change_type: str
    ) -> ImpactSeverity:
        """Calculate severity based on impact scope."""
        # Critical if many reports affected or DELETE operation
        if change_type == "DELETE" and len(impacted_reports) > 0:
            return ImpactSeverity.CRITICAL

        if len(impacted_reports) >= 5:
            return ImpactSeverity.CRITICAL
        elif len(impacted_reports) >= 3:
            return ImpactSeverity.HIGH
        elif len(impacted_reports) >= 1:
            return ImpactSeverity.MEDIUM
        elif len(impacted_nodes) > 10:
            return ImpactSeverity.MEDIUM
        elif len(impacted_nodes) > 0:
            return ImpactSeverity.LOW
        else:
            return ImpactSeverity.INFO

    def _calculate_risk_score(
        self,
        impacted_nodes: List[Dict],
        impacted_reports: List[Dict],
        severity: ImpactSeverity
    ) -> float:
        """Calculate a risk score from 0-100."""
        base_score = {
            ImpactSeverity.CRITICAL: 80,
            ImpactSeverity.HIGH: 60,
            ImpactSeverity.MEDIUM: 40,
            ImpactSeverity.LOW: 20,
            ImpactSeverity.INFO: 0
        }.get(severity, 0)

        # Add based on number of affected items
        node_factor = min(len(impacted_nodes) * 2, 10)
        report_factor = min(len(impacted_reports) * 5, 10)

        return min(base_score + node_factor + report_factor, 100)

    def _generate_mitigation_recommendations(
        self,
        change_type: str,
        impacted_nodes: List[Dict],
        impacted_reports: List[Dict],
        severity: ImpactSeverity
    ) -> List[str]:
        """Generate recommendations to mitigate impact."""
        recommendations = []

        if severity in [ImpactSeverity.CRITICAL, ImpactSeverity.HIGH]:
            recommendations.append(
                "Schedule change during off-peak hours to minimize business disruption"
            )
            recommendations.append(
                "Notify all downstream report owners before implementing change"
            )

        if len(impacted_reports) > 0:
            report_names = [r['report_name'] for r in impacted_reports[:5]]
            recommendations.append(
                f"Update the following reports: {', '.join(report_names)}"
            )
            recommendations.append(
                "Run regression tests on affected reports after change"
            )

        if change_type == "DELETE":
            recommendations.append(
                "Consider deprecation period before complete removal"
            )
            recommendations.append(
                "Create audit trail of deleted data/schema"
            )

        if change_type == "MODIFY":
            recommendations.append(
                "Implement backward compatibility if possible"
            )
            recommendations.append(
                "Version the schema changes for rollback capability"
            )

        recommendations.append(
            "Document change in data catalog and notify data stewards"
        )

        return recommendations

    # -------------------------------------------------------------------------
    # LINEAGE TRACKING
    # -------------------------------------------------------------------------

    def trace_lineage(
        self,
        node_id: str,
        direction: TraversalDirection = TraversalDirection.UPSTREAM
    ) -> LineageChain:
        """
        Trace complete data lineage for a node.

        Args:
            node_id: Node to trace lineage for
            direction: Direction to trace (upstream to sources, downstream to reports)

        Returns:
            LineageChain with complete lineage information
        """
        cache_key = f"lineage_{node_id}_{direction.value}"
        if cache_key in self._lineage_cache:
            return self._lineage_cache[cache_key]

        traversal = self.traverse_multi_hop(
            start_node_id=node_id,
            max_hops=15,
            direction=direction,
            edge_types=[EdgeType.TRANSFORMS_TO, EdgeType.DERIVED_FROM, EdgeType.FEEDS_INTO]
        )

        # Find terminal nodes (sources or reports)
        terminal_type = NodeType.SOURCE_TABLE if direction == TraversalDirection.UPSTREAM else NodeType.REPORT
        terminal_nodes = []

        for visited_id in traversal.visited_nodes:
            node = self.graph.get_node(visited_id)
            if node and node.node_type == terminal_type:
                terminal_nodes.append(visited_id)

        # Extract transformations along the path
        transformations = []
        for path in traversal.paths:
            for i, node_id_in_path in enumerate(path):
                node = self.graph.get_node(node_id_in_path)
                if node and node.node_type == NodeType.TRANSFORMATION:
                    transformations.append({
                        'transformation_id': node.node_id,
                        'transformation_name': node.node_name,
                        'position_in_path': i,
                        'attributes': node.attributes
                    })

        # Identify gaps in lineage
        gaps = self._identify_lineage_gaps(traversal.paths)

        source_id = terminal_nodes[0] if terminal_nodes else node_id
        target_id = node_id if direction == TraversalDirection.UPSTREAM else (terminal_nodes[0] if terminal_nodes else node_id)

        chain = LineageChain(
            chain_id=f"LIN_{uuid.uuid4().hex[:8]}",
            source_node_id=source_id,
            target_node_id=target_id,
            intermediate_nodes=[n for n in traversal.visited_nodes if n not in [source_id, target_id]],
            transformations=transformations,
            total_hops=len(traversal.visited_nodes) - 1,
            is_complete=len(gaps) == 0,
            gaps=gaps
        )

        self._lineage_cache[cache_key] = chain
        return chain

    def _identify_lineage_gaps(self, paths: List[List[str]]) -> List[str]:
        """Identify gaps in lineage paths."""
        gaps = []

        for path in paths:
            for i in range(len(path) - 1):
                current_node = self.graph.get_node(path[i])
                next_node = self.graph.get_node(path[i + 1])

                if current_node and next_node:
                    # Check if transformation is documented
                    edges = self.graph.get_edges_from(path[i])
                    connecting_edge = next(
                        (e for e in edges if e.target_node_id == path[i + 1]),
                        None
                    )

                    if not connecting_edge:
                        gaps.append(
                            f"Missing edge documentation between {current_node.node_name} and {next_node.node_name}"
                        )
                    elif connecting_edge.edge_type == EdgeType.TRANSFORMS_TO:
                        # Check if transformation logic is documented
                        if not connecting_edge.attributes.get('transformation_logic'):
                            gaps.append(
                                f"Transformation logic not documented for {current_node.node_name} -> {next_node.node_name}"
                            )

        return gaps

    # -------------------------------------------------------------------------
    # CONTEXT RETRIEVAL
    # -------------------------------------------------------------------------

    def get_agent_context_window(
        self,
        agent_name: str,
        focal_node_id: Optional[str] = None,
        include_bi_metadata: bool = True,
        context_radius: int = 3
    ) -> ContextWindow:
        """
        Get a context window for agent reasoning.

        Args:
            agent_name: Name of the agent requesting context
            focal_node_id: Central node to focus context around
            include_bi_metadata: Include BI-related metadata
            context_radius: Number of hops for context

        Returns:
            ContextWindow with relevant information
        """
        self.logger.info(f"Building context window for agent: {agent_name}")

        relevant_nodes = []
        relevant_edges = []
        bi_metadata = {}

        if focal_node_id:
            # Get nodes within context radius
            traversal = self.traverse_multi_hop(
                start_node_id=focal_node_id,
                max_hops=context_radius,
                direction=TraversalDirection.BIDIRECTIONAL
            )

            for node_id in traversal.visited_nodes:
                node = self.graph.get_node(node_id)
                if node:
                    relevant_nodes.append(node.to_dict())

                    # Get edges for this node
                    for edge in self.graph.get_edges_from(node_id):
                        relevant_edges.append(edge.to_dict())

        else:
            # Get all nodes relevant to the agent's domain
            agent_domains = self._get_agent_domains(agent_name)
            for node_type in agent_domains:
                for node in self.graph.get_nodes_by_type(node_type):
                    relevant_nodes.append(node.to_dict())

        # Include BI metadata if requested
        if include_bi_metadata:
            bi_metadata = self._gather_bi_metadata()

        # Get constraint status
        constraint_status = {}
        for check in self.graph.run_all_constraint_checks():
            constraint_status[check.constraint_type.value] = check.is_satisfied

        # Get completeness scores
        completeness_scores = {}
        for node_type in NodeType:
            report = self.graph.calculate_section_completeness(node_type)
            completeness_scores[node_type.value] = report.completeness_percentage

        # Generate recommendations
        recommendations = self._generate_agent_recommendations(agent_name, constraint_status)

        return ContextWindow(
            use_case_id=self.graph.use_case_id,
            focal_node_id=focal_node_id,
            relevant_nodes=relevant_nodes,
            relevant_edges=relevant_edges,
            bi_metadata=bi_metadata,
            constraint_status=constraint_status,
            completeness_scores=completeness_scores,
            recommendations=recommendations,
            previous_agent_findings={}
        )

    def _get_agent_domains(self, agent_name: str) -> List[NodeType]:
        """Get node types relevant to an agent."""
        domains = {
            'requirements_analyzer': [NodeType.REQUIREMENT, NodeType.USE_CASE, NodeType.STAKEHOLDER],
            'architecture_designer': [NodeType.SOURCE_SYSTEM, NodeType.SOURCE_TABLE, NodeType.TARGET_TABLE],
            'lineage_mapper': [NodeType.TRANSFORMATION, NodeType.SOURCE_TABLE, NodeType.TARGET_TABLE],
            'quality_validator': [NodeType.DQ_RULE, NodeType.SOURCE_COLUMN, NodeType.TARGET_COLUMN],
            'impact_analyzer': [NodeType.REPORT, NodeType.BUSINESS_UNIT, NodeType.TRANSFORMATION],
            'code_generator': [NodeType.TRANSFORMATION, NodeType.TARGET_TABLE],
            'test_case_generator': [NodeType.DQ_RULE, NodeType.TARGET_TABLE],
            'documentation_generator': [NodeType.USE_CASE, NodeType.SOURCE_TABLE, NodeType.REPORT]
        }
        return domains.get(agent_name, list(NodeType))

    def _gather_bi_metadata(self) -> Dict[str, Any]:
        """Gather BI-related metadata from the graph."""
        bi_metadata = {
            'reports': [],
            'calculated_fields': [],
            'datasources': []
        }

        # Get report nodes
        for node in self.graph.get_nodes_by_type(NodeType.REPORT):
            bi_metadata['reports'].append({
                'node_id': node.node_id,
                'name': node.node_name,
                'attributes': node.attributes
            })

        # Look for calculated field references in transformations
        for node in self.graph.get_nodes_by_type(NodeType.TRANSFORMATION):
            if node.attributes.get('source_platform') in ['TABLEAU', 'POWER_BI']:
                bi_metadata['calculated_fields'].append({
                    'node_id': node.node_id,
                    'name': node.node_name,
                    'formula': node.attributes.get('formula'),
                    'calculation_type': node.attributes.get('calculation_type')
                })

        return bi_metadata

    def _generate_agent_recommendations(
        self,
        agent_name: str,
        constraint_status: Dict[str, bool]
    ) -> List[str]:
        """Generate recommendations based on agent and constraint status."""
        recommendations = []

        # Check violated constraints
        for constraint, is_satisfied in constraint_status.items():
            if not is_satisfied:
                if constraint == 'PK_DEFINED':
                    recommendations.append("Define primary keys for all source tables")
                elif constraint == 'FK_DOCUMENTED':
                    recommendations.append("Document all foreign key relationships")
                elif constraint == 'DQ_RULE_EXISTS':
                    recommendations.append("Add data quality rules for source tables")
                elif constraint == 'OWNER_ASSIGNED':
                    recommendations.append("Assign business and technical owners")
                elif constraint == 'APPROVER_ASSIGNED':
                    recommendations.append("Assign at least one approver")

        # Agent-specific recommendations
        if agent_name == 'requirements_analyzer':
            recommendations.append("Cross-reference requirements with BI calculated fields")
            recommendations.append("Verify all functional requirements are testable")
        elif agent_name == 'quality_validator':
            recommendations.append("Check for PII in Bronze layer columns")
            recommendations.append("Ensure DQ rules cover all critical business logic")
        elif agent_name == 'test_case_generator':
            recommendations.append("Generate tests to reconcile Gold Layer with BI logic")
            recommendations.append("Include edge case tests for calculated fields")
        elif agent_name == 'impact_analyzer':
            recommendations.append("Perform multi-hop analysis for all downstream reports")
            recommendations.append("Document impact on business units")

        return recommendations

    # -------------------------------------------------------------------------
    # STATE PERSISTENCE
    # -------------------------------------------------------------------------

    def persist_to_database(self) -> bool:
        """
        Persist the current graph state to the database.

        Returns:
            True if successful, False otherwise
        """
        if not self.db_connection:
            self.logger.warning("No database connection available for persistence")
            return False

        try:
            # Serialize nodes
            nodes_data = []
            for node in self.graph.nodes.values():
                nodes_data.append({
                    'node_id': node.node_id,
                    'use_case_id': self.graph.use_case_id,
                    'node_type': node.node_type.value if hasattr(node.node_type, 'value') else str(node.node_type),
                    'node_name': node.node_name,
                    'node_attributes': json.dumps(node.attributes),
                    'related_nodes': json.dumps([]),
                    'constraints_satisfied': json.dumps(node.constraints_satisfied),
                    'constraints_violated': json.dumps(node.constraints_violated),
                    'completeness_score': node.completeness_score,
                    'agent_source': node.agent_source,
                    'created_at': node.created_at,
                    'updated_at': node.updated_at
                })

            # Serialize edges
            edges_data = []
            for edge in self.graph.edges.values():
                edges_data.append({
                    'edge_id': edge.edge_id,
                    'use_case_id': self.graph.use_case_id,
                    'source_node_id': edge.source_node_id,
                    'target_node_id': edge.target_node_id,
                    'edge_type': edge.edge_type.value if hasattr(edge.edge_type, 'value') else str(edge.edge_type),
                    'edge_weight': edge.weight,
                    'edge_attributes': json.dumps(edge.attributes),
                    'discovered_by': edge.discovered_by,
                    'created_at': edge.created_at
                })

            # Write to database
            self._write_nodes_to_db(nodes_data)
            self._write_edges_to_db(edges_data)

            self.logger.info(f"Persisted {len(nodes_data)} nodes and {len(edges_data)} edges")
            return True

        except Exception as e:
            self.logger.error(f"Failed to persist graph to database: {e}")
            return False

    def _write_nodes_to_db(self, nodes_data: List[Dict]):
        """Write nodes to database with upsert."""
        # Implementation depends on database type (PostgreSQL/Databricks)
        pass

    def _write_edges_to_db(self, edges_data: List[Dict]):
        """Write edges to database with upsert."""
        # Implementation depends on database type
        pass

    def load_from_database(self, use_case_id: str) -> bool:
        """
        Load graph state from database.

        Args:
            use_case_id: Use case ID to load

        Returns:
            True if successful, False otherwise
        """
        if not self.db_connection:
            self.logger.warning("No database connection available")
            return False

        try:
            # Load would be implemented based on database type
            self.logger.info(f"Loading graph for use case: {use_case_id}")
            return True
        except Exception as e:
            self.logger.error(f"Failed to load graph from database: {e}")
            return False

    # -------------------------------------------------------------------------
    # BI METADATA INTEGRATION
    # -------------------------------------------------------------------------

    def resolve_bi_to_source_mapping(
        self,
        bi_field_name: str,
        datasource_name: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Resolve a BI calculated field to its source columns.

        Args:
            bi_field_name: Name of the BI calculated field
            datasource_name: Optional datasource to search within

        Returns:
            List of source column mappings
        """
        mappings = []

        # Search for transformations that match the BI field
        for node in self.graph.get_nodes_by_type(NodeType.TRANSFORMATION):
            if bi_field_name.lower() in node.node_name.lower():
                # Get source columns feeding into this transformation
                upstream = self.trace_lineage(node.node_id, TraversalDirection.UPSTREAM)

                for source_id in upstream.intermediate_nodes:
                    source_node = self.graph.get_node(source_id)
                    if source_node and source_node.node_type == NodeType.SOURCE_COLUMN:
                        mappings.append({
                            'bi_field': bi_field_name,
                            'source_column': source_node.node_name,
                            'source_table': source_node.attributes.get('table_name'),
                            'transformation': node.attributes.get('transformation_logic')
                        })

        return mappings

    def add_bi_calculated_field(
        self,
        field_data: Dict[str, Any],
        agent_name: str = "bi_parser"
    ) -> str:
        """
        Add a BI calculated field to the graph.

        Args:
            field_data: Calculated field data from BI parser
            agent_name: Name of the agent adding the field

        Returns:
            Node ID of the created node
        """
        node = GraphNode(
            node_id=field_data.get('field_id', f"CALC_{uuid.uuid4().hex[:8]}"),
            node_type=NodeType.TRANSFORMATION,
            node_name=field_data.get('field_name', 'Unknown'),
            attributes={
                'calculation_type': field_data.get('calculation_type'),
                'formula': field_data.get('formula'),
                'data_type': field_data.get('data_type'),
                'lod_level': field_data.get('lod_level'),
                'referenced_fields': field_data.get('referenced_fields', []),
                'source_platform': field_data.get('source_platform'),
                'is_bi_calculated': True
            },
            agent_source=agent_name
        )

        return self.graph.add_node(node)

    def link_bi_field_to_source(
        self,
        bi_field_id: str,
        source_column_id: str,
        agent_name: str = "bi_parser"
    ) -> str:
        """
        Link a BI calculated field to its source column.

        Args:
            bi_field_id: BI calculated field node ID
            source_column_id: Source column node ID
            agent_name: Agent creating the link

        Returns:
            Edge ID
        """
        edge = GraphEdge(
            edge_id=f"BI_{bi_field_id}_{source_column_id}",
            source_node_id=source_column_id,
            target_node_id=bi_field_id,
            edge_type=EdgeType.DERIVED_FROM,
            attributes={'source': 'bi_metadata'},
            discovered_by=agent_name
        )

        return self.graph.add_edge(edge)

    # -------------------------------------------------------------------------
    # CONVENIENCE METHODS
    # -------------------------------------------------------------------------

    def clear_cache(self):
        """Clear all caches."""
        self._traversal_cache.clear()
        self._lineage_cache.clear()

    def get_graph_statistics(self) -> Dict[str, Any]:
        """Get statistics about the current graph."""
        node_counts = {}
        for node_type in NodeType:
            count = len(self.graph.get_nodes_by_type(node_type))
            if count > 0:
                node_counts[node_type.value] = count

        edge_counts = {}
        for edge in self.graph.edges.values():
            edge_type = edge.edge_type.value if hasattr(edge.edge_type, 'value') else str(edge.edge_type)
            edge_counts[edge_type] = edge_counts.get(edge_type, 0) + 1

        return {
            'use_case_id': self.graph.use_case_id,
            'total_nodes': len(self.graph.nodes),
            'total_edges': len(self.graph.edges),
            'node_counts_by_type': node_counts,
            'edge_counts_by_type': edge_counts,
            'overall_completeness': self.graph.get_overall_completeness()
        }


# Factory function
def create_query_layer(
    use_case_id: str,
    db_connection: Optional[Any] = None,
    config: Optional[Dict] = None
) -> GraphQueryLayer:
    """
    Create a new GraphQueryLayer for a use case.

    Args:
        use_case_id: Use case ID
        db_connection: Optional database connection
        config: Optional configuration

    Returns:
        Configured GraphQueryLayer
    """
    graph = AgentKnowledgeGraph(use_case_id)
    return GraphQueryLayer(graph, db_connection, config)
