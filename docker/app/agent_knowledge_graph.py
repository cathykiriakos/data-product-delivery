"""
NiData Agent Knowledge Graph Context
Provides shared graph context for all agents with:
- READ/WRITE/CROSS-REFERENCE capabilities
- Constraint Satisfaction checking (PK/FK, governance, M:M)
- Chain-of-Thought reasoning support
- Proactive Discovery triggers
- Completeness Scoring per agent

This module implements the enhanced agentic architecture where all agents
share context through a Knowledge Graph.
"""

import json
from datetime import datetime
from typing import Dict, List, Optional, Any, Set, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class NodeType(str, Enum):
    """Types of nodes in the knowledge graph."""
    USE_CASE = "USE_CASE"
    SOURCE_SYSTEM = "SOURCE_SYSTEM"
    SOURCE_TABLE = "SOURCE_TABLE"
    SOURCE_COLUMN = "SOURCE_COLUMN"
    TARGET_TABLE = "TARGET_TABLE"
    TARGET_COLUMN = "TARGET_COLUMN"
    TRANSFORMATION = "TRANSFORMATION"
    DQ_RULE = "DQ_RULE"
    STAKEHOLDER = "STAKEHOLDER"
    REPORT = "REPORT"
    BUSINESS_UNIT = "BUSINESS_UNIT"
    REQUIREMENT = "REQUIREMENT"
    CONSTRAINT = "CONSTRAINT"


class EdgeType(str, Enum):
    """Types of edges/relationships in the knowledge graph."""
    FEEDS_INTO = "FEEDS_INTO"
    DERIVED_FROM = "DERIVED_FROM"
    REFERENCES = "REFERENCES"
    OWNS = "OWNS"
    APPROVES = "APPROVES"
    DEPENDS_ON = "DEPENDS_ON"
    TRANSFORMS_TO = "TRANSFORMS_TO"
    VALIDATES = "VALIDATES"
    IMPLEMENTS = "IMPLEMENTS"
    CONTAINS = "CONTAINS"
    PRIMARY_KEY = "PRIMARY_KEY"
    FOREIGN_KEY = "FOREIGN_KEY"
    SERVES = "SERVES"


class ConstraintType(str, Enum):
    """Types of constraints to check."""
    PK_DEFINED = "PK_DEFINED"
    FK_DOCUMENTED = "FK_DOCUMENTED"
    DQ_RULE_EXISTS = "DQ_RULE_EXISTS"
    OWNER_ASSIGNED = "OWNER_ASSIGNED"
    APPROVER_ASSIGNED = "APPROVER_ASSIGNED"
    LINEAGE_COMPLETE = "LINEAGE_COMPLETE"
    M2M_MAPPING_VALID = "M2M_MAPPING_VALID"
    GOVERNANCE_APPROVED = "GOVERNANCE_APPROVED"


@dataclass
class GraphNode:
    """A node in the knowledge graph."""
    node_id: str
    node_type: NodeType
    node_name: str
    attributes: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    completeness_score: float = 0.0
    constraints_satisfied: List[str] = field(default_factory=list)
    constraints_violated: List[str] = field(default_factory=list)
    agent_source: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization."""
        return {
            'node_id': self.node_id,
            'node_type': self.node_type.value if isinstance(self.node_type, Enum) else self.node_type,
            'node_name': self.node_name,
            'attributes': self.attributes,
            'metadata': self.metadata,
            'completeness_score': self.completeness_score,
            'constraints_satisfied': self.constraints_satisfied,
            'constraints_violated': self.constraints_violated,
            'agent_source': self.agent_source,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }


@dataclass
class GraphEdge:
    """An edge in the knowledge graph."""
    edge_id: str
    source_node_id: str
    target_node_id: str
    edge_type: EdgeType
    weight: float = 1.0
    attributes: Dict[str, Any] = field(default_factory=dict)
    discovered_by: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization."""
        return {
            'edge_id': self.edge_id,
            'source_node_id': self.source_node_id,
            'target_node_id': self.target_node_id,
            'edge_type': self.edge_type.value if isinstance(self.edge_type, Enum) else self.edge_type,
            'weight': self.weight,
            'attributes': self.attributes,
            'discovered_by': self.discovered_by,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


@dataclass
class ConstraintCheckResult:
    """Result of a constraint check."""
    constraint_type: ConstraintType
    is_satisfied: bool
    affected_nodes: List[str]
    message: str
    severity: str = "ERROR"
    recommendation: Optional[str] = None


@dataclass
class CompletenessReport:
    """Report on completeness of a section or node type."""
    section_name: str
    node_type: Optional[NodeType]
    total_expected: int
    total_found: int
    completeness_percentage: float
    missing_items: List[str]
    recommendations: List[str]
    agent_name: str


@dataclass
class AgentContext:
    """Context provided to agents for reasoning."""
    use_case_id: str
    use_case_name: str
    current_status: str
    nodes: List[Dict]
    edges: List[Dict]
    constraints_status: List[Dict]
    completeness_scores: Dict[str, float]
    previous_agent_outputs: Dict[str, Any]
    recommendations: List[str]
    chain_of_thought_prompts: List[str]


class AgentKnowledgeGraph:
    """
    Shared Knowledge Graph for NiData Agents.

    Provides:
    - READ: Query nodes, edges, and context
    - WRITE: Add/update nodes and edges
    - CROSS-REFERENCE: Link related entities
    - CONSTRAINT SATISFACTION: Check PK/FK, governance, M:M rules
    - COMPLETENESS SCORING: Calculate per-agent scores
    """

    def __init__(self, use_case_id: str):
        """
        Initialize the knowledge graph for a use case.

        Args:
            use_case_id: The use case this graph belongs to
        """
        self.use_case_id = use_case_id
        self.nodes: Dict[str, GraphNode] = {}
        self.edges: Dict[str, GraphEdge] = {}
        self._node_by_type: Dict[NodeType, Set[str]] = {t: set() for t in NodeType}
        self._edges_from: Dict[str, Set[str]] = {}
        self._edges_to: Dict[str, Set[str]] = {}
        self._constraint_checks: List[ConstraintCheckResult] = []
        self._agent_completeness: Dict[str, float] = {}

    # -------------------------------------------------------------------------
    # READ OPERATIONS
    # -------------------------------------------------------------------------

    def get_node(self, node_id: str) -> Optional[GraphNode]:
        """Get a node by ID."""
        return self.nodes.get(node_id)

    def get_nodes_by_type(self, node_type: NodeType) -> List[GraphNode]:
        """Get all nodes of a specific type."""
        node_ids = self._node_by_type.get(node_type, set())
        return [self.nodes[nid] for nid in node_ids if nid in self.nodes]

    def get_edges_from(self, node_id: str) -> List[GraphEdge]:
        """Get all edges originating from a node."""
        edge_ids = self._edges_from.get(node_id, set())
        return [self.edges[eid] for eid in edge_ids if eid in self.edges]

    def get_edges_to(self, node_id: str) -> List[GraphEdge]:
        """Get all edges pointing to a node."""
        edge_ids = self._edges_to.get(node_id, set())
        return [self.edges[eid] for eid in edge_ids if eid in self.edges]

    def get_related_nodes(self, node_id: str, edge_type: Optional[EdgeType] = None) -> List[GraphNode]:
        """Get nodes related to a given node."""
        related = []
        for edge in self.get_edges_from(node_id):
            if edge_type is None or edge.edge_type == edge_type:
                if edge.target_node_id in self.nodes:
                    related.append(self.nodes[edge.target_node_id])
        for edge in self.get_edges_to(node_id):
            if edge_type is None or edge.edge_type == edge_type:
                if edge.source_node_id in self.nodes:
                    related.append(self.nodes[edge.source_node_id])
        return related

    def search_nodes(
        self,
        name_pattern: Optional[str] = None,
        node_type: Optional[NodeType] = None,
        attribute_filter: Optional[Dict[str, Any]] = None
    ) -> List[GraphNode]:
        """Search nodes by various criteria."""
        results = []
        for node in self.nodes.values():
            # Filter by type
            if node_type and node.node_type != node_type:
                continue

            # Filter by name pattern
            if name_pattern and name_pattern.lower() not in node.node_name.lower():
                continue

            # Filter by attributes
            if attribute_filter:
                match = all(
                    node.attributes.get(k) == v
                    for k, v in attribute_filter.items()
                )
                if not match:
                    continue

            results.append(node)

        return results

    # -------------------------------------------------------------------------
    # WRITE OPERATIONS
    # -------------------------------------------------------------------------

    def add_node(self, node: GraphNode) -> str:
        """Add a node to the graph."""
        self.nodes[node.node_id] = node
        self._node_by_type[node.node_type].add(node.node_id)
        logger.debug(f"Added node: {node.node_type.value}/{node.node_name}")
        return node.node_id

    def update_node(self, node_id: str, updates: Dict[str, Any]) -> bool:
        """Update a node's attributes."""
        if node_id not in self.nodes:
            return False

        node = self.nodes[node_id]
        for key, value in updates.items():
            if hasattr(node, key):
                setattr(node, key, value)
            else:
                node.attributes[key] = value
        node.updated_at = datetime.now()
        return True

    def add_edge(self, edge: GraphEdge) -> str:
        """Add an edge to the graph."""
        self.edges[edge.edge_id] = edge

        # Update indexes
        if edge.source_node_id not in self._edges_from:
            self._edges_from[edge.source_node_id] = set()
        self._edges_from[edge.source_node_id].add(edge.edge_id)

        if edge.target_node_id not in self._edges_to:
            self._edges_to[edge.target_node_id] = set()
        self._edges_to[edge.target_node_id].add(edge.edge_id)

        logger.debug(f"Added edge: {edge.source_node_id} -[{edge.edge_type.value}]-> {edge.target_node_id}")
        return edge.edge_id

    def remove_node(self, node_id: str) -> bool:
        """Remove a node and its connected edges."""
        if node_id not in self.nodes:
            return False

        node = self.nodes[node_id]

        # Remove from type index
        self._node_by_type[node.node_type].discard(node_id)

        # Remove connected edges
        edges_to_remove = set()
        edges_to_remove.update(self._edges_from.get(node_id, set()))
        edges_to_remove.update(self._edges_to.get(node_id, set()))

        for edge_id in edges_to_remove:
            self.remove_edge(edge_id)

        # Remove node
        del self.nodes[node_id]
        return True

    def remove_edge(self, edge_id: str) -> bool:
        """Remove an edge from the graph."""
        if edge_id not in self.edges:
            return False

        edge = self.edges[edge_id]
        self._edges_from.get(edge.source_node_id, set()).discard(edge_id)
        self._edges_to.get(edge.target_node_id, set()).discard(edge_id)
        del self.edges[edge_id]
        return True

    # -------------------------------------------------------------------------
    # CROSS-REFERENCE OPERATIONS
    # -------------------------------------------------------------------------

    def link_source_to_target(
        self,
        source_node_id: str,
        target_node_id: str,
        transformation_details: Optional[Dict] = None,
        agent_name: str = "UNKNOWN"
    ) -> str:
        """Create a lineage link from source to target."""
        edge = GraphEdge(
            edge_id=f"E_{source_node_id}_{target_node_id}",
            source_node_id=source_node_id,
            target_node_id=target_node_id,
            edge_type=EdgeType.TRANSFORMS_TO,
            attributes=transformation_details or {},
            discovered_by=agent_name
        )
        return self.add_edge(edge)

    def link_pk_fk(
        self,
        pk_column_id: str,
        fk_column_id: str,
        agent_name: str = "UNKNOWN"
    ) -> str:
        """Create a PK-FK relationship edge."""
        edge = GraphEdge(
            edge_id=f"FK_{fk_column_id}_{pk_column_id}",
            source_node_id=fk_column_id,
            target_node_id=pk_column_id,
            edge_type=EdgeType.FOREIGN_KEY,
            discovered_by=agent_name
        )
        return self.add_edge(edge)

    def link_owner(
        self,
        entity_node_id: str,
        stakeholder_node_id: str,
        ownership_type: str = "OWNER",
        agent_name: str = "UNKNOWN"
    ) -> str:
        """Link an entity to its owner/stakeholder."""
        edge = GraphEdge(
            edge_id=f"OWN_{entity_node_id}_{stakeholder_node_id}",
            source_node_id=stakeholder_node_id,
            target_node_id=entity_node_id,
            edge_type=EdgeType.OWNS,
            attributes={'ownership_type': ownership_type},
            discovered_by=agent_name
        )
        return self.add_edge(edge)

    def cross_reference_report(
        self,
        report_node_id: str,
        source_table_ids: List[str],
        agent_name: str = "UNKNOWN"
    ) -> List[str]:
        """Cross-reference a report with its source tables."""
        edge_ids = []
        for table_id in source_table_ids:
            edge = GraphEdge(
                edge_id=f"REP_{report_node_id}_{table_id}",
                source_node_id=table_id,
                target_node_id=report_node_id,
                edge_type=EdgeType.SERVES,
                discovered_by=agent_name
            )
            edge_ids.append(self.add_edge(edge))
        return edge_ids

    # -------------------------------------------------------------------------
    # CONSTRAINT SATISFACTION
    # -------------------------------------------------------------------------

    def check_pk_constraint(self) -> ConstraintCheckResult:
        """Check that all source tables have a primary key defined."""
        source_tables = self.get_nodes_by_type(NodeType.SOURCE_TABLE)
        tables_without_pk = []

        for table in source_tables:
            # Look for columns marked as PK
            columns = self.get_related_nodes(table.node_id, EdgeType.CONTAINS)
            has_pk = any(
                col.attributes.get('is_primary_key', False)
                for col in columns
                if col.node_type == NodeType.SOURCE_COLUMN
            )

            # Also check for PK edge
            pk_edges = [
                e for e in self.get_edges_from(table.node_id)
                if e.edge_type == EdgeType.PRIMARY_KEY
            ]

            if not has_pk and not pk_edges:
                tables_without_pk.append(table.node_name)

        is_satisfied = len(tables_without_pk) == 0

        return ConstraintCheckResult(
            constraint_type=ConstraintType.PK_DEFINED,
            is_satisfied=is_satisfied,
            affected_nodes=tables_without_pk,
            message=f"{'All' if is_satisfied else len(tables_without_pk)} source tables {'have' if is_satisfied else 'missing'} primary key(s)",
            severity="CRITICAL" if not is_satisfied else "INFO",
            recommendation="Define primary key columns for each source table" if not is_satisfied else None
        )

    def check_fk_constraint(self) -> ConstraintCheckResult:
        """Check that all foreign key relationships are documented."""
        # Find columns marked as FK
        source_columns = self.get_nodes_by_type(NodeType.SOURCE_COLUMN)
        undocumented_fks = []

        for col in source_columns:
            if col.attributes.get('is_foreign_key', False):
                # Check if FK relationship is documented
                fk_edges = [
                    e for e in self.get_edges_from(col.node_id)
                    if e.edge_type == EdgeType.FOREIGN_KEY
                ]
                if not fk_edges:
                    undocumented_fks.append(col.node_name)

        is_satisfied = len(undocumented_fks) == 0

        return ConstraintCheckResult(
            constraint_type=ConstraintType.FK_DOCUMENTED,
            is_satisfied=is_satisfied,
            affected_nodes=undocumented_fks,
            message=f"{'All' if is_satisfied else len(undocumented_fks)} foreign key(s) {'are' if is_satisfied else 'not'} documented",
            severity="CRITICAL" if not is_satisfied else "INFO",
            recommendation="Document FK relationships with their referenced tables/columns" if not is_satisfied else None
        )

    def check_dq_rules_constraint(self) -> ConstraintCheckResult:
        """Check that DQ rules exist for source tables."""
        source_tables = self.get_nodes_by_type(NodeType.SOURCE_TABLE)
        dq_rules = self.get_nodes_by_type(NodeType.DQ_RULE)
        tables_without_dq = []

        # Build a set of tables that have DQ rules
        tables_with_dq = set()
        for rule in dq_rules:
            # Find tables linked to this rule
            for edge in self.get_edges_from(rule.node_id):
                if edge.edge_type == EdgeType.VALIDATES:
                    tables_with_dq.add(edge.target_node_id)

        for table in source_tables:
            if table.node_id not in tables_with_dq:
                tables_without_dq.append(table.node_name)

        is_satisfied = len(tables_without_dq) == 0

        return ConstraintCheckResult(
            constraint_type=ConstraintType.DQ_RULE_EXISTS,
            is_satisfied=is_satisfied,
            affected_nodes=tables_without_dq,
            message=f"{'All' if is_satisfied else len(tables_without_dq)} source table(s) {'have' if is_satisfied else 'missing'} DQ rule(s)",
            severity="CRITICAL" if not is_satisfied else "INFO",
            recommendation="Define at least one data quality rule per source table" if not is_satisfied else None
        )

    def check_owner_constraint(self) -> ConstraintCheckResult:
        """Check that business and technical owners are assigned."""
        use_case_nodes = self.get_nodes_by_type(NodeType.USE_CASE)
        stakeholders = self.get_nodes_by_type(NodeType.STAKEHOLDER)

        has_business_owner = any(
            s.attributes.get('stakeholder_type') == 'BUSINESS'
            for s in stakeholders
        )
        has_technical_owner = any(
            s.attributes.get('stakeholder_type') == 'TECHNICAL'
            for s in stakeholders
        )

        is_satisfied = has_business_owner and has_technical_owner
        missing = []
        if not has_business_owner:
            missing.append("Business Owner")
        if not has_technical_owner:
            missing.append("Technical Owner")

        return ConstraintCheckResult(
            constraint_type=ConstraintType.OWNER_ASSIGNED,
            is_satisfied=is_satisfied,
            affected_nodes=missing,
            message="All owners assigned" if is_satisfied else f"Missing: {', '.join(missing)}",
            severity="CRITICAL" if not is_satisfied else "INFO",
            recommendation="Assign both business and technical owners" if not is_satisfied else None
        )

    def check_approver_constraint(self) -> ConstraintCheckResult:
        """Check that at least one approver is assigned."""
        stakeholders = self.get_nodes_by_type(NodeType.STAKEHOLDER)

        approvers = [
            s for s in stakeholders
            if s.attributes.get('is_approver', False)
        ]

        is_satisfied = len(approvers) >= 1

        return ConstraintCheckResult(
            constraint_type=ConstraintType.APPROVER_ASSIGNED,
            is_satisfied=is_satisfied,
            affected_nodes=[s.node_name for s in approvers] if approvers else ["No approvers"],
            message=f"{'Approver assigned' if is_satisfied else 'No approver assigned'}",
            severity="CRITICAL" if not is_satisfied else "INFO",
            recommendation="Assign at least one approver for this use case" if not is_satisfied else None
        )

    def check_m2m_mapping_constraint(self) -> ConstraintCheckResult:
        """Check that M:M mappings are valid (use case to implementations)."""
        use_case_nodes = self.get_nodes_by_type(NodeType.USE_CASE)
        business_units = self.get_nodes_by_type(NodeType.BUSINESS_UNIT)

        issues = []

        for uc in use_case_nodes:
            # Check for implementation links
            impl_edges = [
                e for e in self.get_edges_from(uc.node_id)
                if e.edge_type == EdgeType.IMPLEMENTS
            ]

            if not impl_edges:
                issues.append(f"{uc.node_name}: No implementation mapping")

        is_satisfied = len(issues) == 0

        return ConstraintCheckResult(
            constraint_type=ConstraintType.M2M_MAPPING_VALID,
            is_satisfied=is_satisfied,
            affected_nodes=issues,
            message=f"{'M:M mappings valid' if is_satisfied else f'{len(issues)} mapping issues found'}",
            severity="WARNING" if not is_satisfied else "INFO",
            recommendation="Ensure use cases are mapped to implementations" if not is_satisfied else None
        )

    def run_all_constraint_checks(self) -> List[ConstraintCheckResult]:
        """Run all constraint checks and return results."""
        self._constraint_checks = [
            self.check_pk_constraint(),
            self.check_fk_constraint(),
            self.check_dq_rules_constraint(),
            self.check_owner_constraint(),
            self.check_approver_constraint(),
            self.check_m2m_mapping_constraint()
        ]
        return self._constraint_checks

    def get_blocking_violations(self) -> List[ConstraintCheckResult]:
        """Get constraint violations that block submission."""
        blocking_types = {
            ConstraintType.PK_DEFINED,
            ConstraintType.FK_DOCUMENTED,
            ConstraintType.DQ_RULE_EXISTS,
            ConstraintType.OWNER_ASSIGNED,
            ConstraintType.APPROVER_ASSIGNED
        }
        return [
            c for c in self._constraint_checks
            if not c.is_satisfied and c.constraint_type in blocking_types
        ]

    # -------------------------------------------------------------------------
    # COMPLETENESS SCORING
    # -------------------------------------------------------------------------

    def calculate_node_completeness(self, node: GraphNode) -> float:
        """Calculate completeness score for a single node."""
        required_attributes = {
            NodeType.SOURCE_TABLE: ['table_name', 'schema_name', 'extraction_method'],
            NodeType.SOURCE_COLUMN: ['column_name', 'data_type'],
            NodeType.TARGET_TABLE: ['table_name', 'schema_name'],
            NodeType.DQ_RULE: ['rule_name', 'rule_definition'],
            NodeType.STAKEHOLDER: ['name', 'email', 'stakeholder_type'],
            NodeType.TRANSFORMATION: ['transformation_name', 'transformation_logic'],
            NodeType.REQUIREMENT: ['requirement_name', 'description']
        }

        required = required_attributes.get(node.node_type, [])
        if not required:
            return 100.0

        filled = sum(
            1 for attr in required
            if node.attributes.get(attr) or getattr(node, attr, None)
        )

        return (filled / len(required)) * 100

    def calculate_section_completeness(self, node_type: NodeType) -> CompletenessReport:
        """Calculate completeness for a section (node type)."""
        nodes = self.get_nodes_by_type(node_type)

        expected_counts = {
            NodeType.SOURCE_TABLE: 1,
            NodeType.DQ_RULE: 1,
            NodeType.STAKEHOLDER: 2,
            NodeType.REQUIREMENT: 1
        }

        expected = expected_counts.get(node_type, 1)
        found = len(nodes)
        missing = []
        recommendations = []

        if found < expected:
            missing.append(f"Need at least {expected} {node_type.value}(s)")
            recommendations.append(f"Add more {node_type.value.lower().replace('_', ' ')}s")

        # Calculate average node completeness
        avg_completeness = 0.0
        if nodes:
            completeness_scores = [self.calculate_node_completeness(n) for n in nodes]
            avg_completeness = sum(completeness_scores) / len(completeness_scores)

            # Find nodes below threshold
            for i, node in enumerate(nodes):
                if completeness_scores[i] < 80:
                    missing.append(f"{node.node_name}: {completeness_scores[i]:.0f}% complete")
                    recommendations.append(f"Complete attributes for {node.node_name}")

        overall = min(100, (found / expected) * 50 + avg_completeness * 0.5) if expected > 0 else avg_completeness

        return CompletenessReport(
            section_name=node_type.value,
            node_type=node_type,
            total_expected=expected,
            total_found=found,
            completeness_percentage=overall,
            missing_items=missing,
            recommendations=recommendations,
            agent_name="SYSTEM"
        )

    def calculate_agent_completeness(self, agent_name: str) -> float:
        """Calculate completeness score for a specific agent's domain."""
        agent_domains = {
            'requirements_analyzer': [NodeType.REQUIREMENT, NodeType.USE_CASE],
            'architecture_designer': [NodeType.SOURCE_SYSTEM, NodeType.TARGET_TABLE],
            'lineage_mapper': [NodeType.TRANSFORMATION],
            'quality_validator': [NodeType.DQ_RULE],
            'impact_analyzer': [NodeType.REPORT, NodeType.BUSINESS_UNIT],
            'code_generator': [NodeType.TRANSFORMATION, NodeType.TARGET_TABLE],
            'test_case_generator': [NodeType.DQ_RULE],
            'documentation_generator': [NodeType.USE_CASE, NodeType.SOURCE_TABLE]
        }

        domains = agent_domains.get(agent_name, [])
        if not domains:
            return 0.0

        scores = []
        for node_type in domains:
            report = self.calculate_section_completeness(node_type)
            scores.append(report.completeness_percentage)

        score = sum(scores) / len(scores) if scores else 0.0
        self._agent_completeness[agent_name] = score
        return score

    def get_overall_completeness(self) -> float:
        """Calculate overall use case completeness."""
        all_types = [
            NodeType.SOURCE_TABLE, NodeType.SOURCE_COLUMN,
            NodeType.TARGET_TABLE, NodeType.DQ_RULE,
            NodeType.STAKEHOLDER, NodeType.REQUIREMENT
        ]

        scores = []
        for node_type in all_types:
            report = self.calculate_section_completeness(node_type)
            scores.append(report.completeness_percentage)

        return sum(scores) / len(scores) if scores else 0.0

    # -------------------------------------------------------------------------
    # AGENT CONTEXT GENERATION
    # -------------------------------------------------------------------------

    def generate_agent_context(
        self,
        agent_name: str,
        include_cot_prompts: bool = True
    ) -> AgentContext:
        """
        Generate context for an agent including:
        - Current graph state
        - Constraint status
        - Completeness scores
        - Chain-of-thought prompts
        """
        # Get constraint status
        if not self._constraint_checks:
            self.run_all_constraint_checks()

        # Calculate completeness
        completeness = {}
        for node_type in NodeType:
            report = self.calculate_section_completeness(node_type)
            completeness[node_type.value] = report.completeness_percentage

        # Get use case info
        use_cases = self.get_nodes_by_type(NodeType.USE_CASE)
        use_case_name = use_cases[0].node_name if use_cases else "Unknown"
        current_status = use_cases[0].attributes.get('status', 'DRAFT') if use_cases else "DRAFT"

        # Generate recommendations
        recommendations = []
        for check in self._constraint_checks:
            if not check.is_satisfied and check.recommendation:
                recommendations.append(check.recommendation)

        # Generate CoT prompts
        cot_prompts = []
        if include_cot_prompts:
            cot_prompts = self._generate_cot_prompts(agent_name)

        return AgentContext(
            use_case_id=self.use_case_id,
            use_case_name=use_case_name,
            current_status=current_status,
            nodes=[n.to_dict() for n in self.nodes.values()],
            edges=[e.to_dict() for e in self.edges.values()],
            constraints_status=[asdict(c) if hasattr(c, '__dataclass_fields__') else vars(c) for c in self._constraint_checks],
            completeness_scores=completeness,
            previous_agent_outputs={},  # Would be populated from agent artifacts
            recommendations=recommendations,
            chain_of_thought_prompts=cot_prompts
        )

    def _generate_cot_prompts(self, agent_name: str) -> List[str]:
        """Generate Chain-of-Thought prompts for an agent."""
        prompts = {
            'requirements_analyzer': [
                "1. Review the current use case definition and identify gaps",
                "2. Cross-reference with discovered metadata from Tableau/Power BI",
                "3. Check if all functional requirements are testable",
                "4. Verify business justification is sufficient",
                "5. Ensure requirements map to specific source data"
            ],
            'architecture_designer': [
                "1. Analyze source system connectivity requirements",
                "2. Determine optimal data flow pattern (batch/streaming/hybrid)",
                "3. Design target schema considering PK/FK constraints",
                "4. Plan partition strategy for performance",
                "5. Document security and access control requirements"
            ],
            'lineage_mapper': [
                "1. Identify all source-to-target mappings",
                "2. Document transformation logic for each column",
                "3. Verify PK/FK relationships are preserved in lineage",
                "4. Cross-reference with existing reports and dashboards",
                "5. Identify derived/calculated fields and their dependencies"
            ],
            'quality_validator': [
                "1. Review existing DQ rules for completeness",
                "2. Check that each source table has validation rules",
                "3. Verify referential integrity checks are defined",
                "4. Ensure business rules are translated to validations",
                "5. Define threshold values and severity levels"
            ],
            'impact_analyzer': [
                "1. Identify all downstream consumers (reports, APIs)",
                "2. Assess impact on business units",
                "3. Evaluate schema change implications",
                "4. Calculate risk scores for proposed changes",
                "5. Generate mitigation strategies"
            ],
            'code_generator': [
                "1. Review transformation requirements",
                "2. Generate extraction code with error handling",
                "3. Implement SCD Type 2 if required",
                "4. Add data quality validations inline",
                "5. Create orchestration workflow"
            ],
            'test_case_generator': [
                "1. Create unit tests for each transformation",
                "2. Generate integration test scenarios",
                "3. Build data quality test cases from DQ rules",
                "4. Create performance test data sets",
                "5. Generate edge case test scenarios"
            ],
            'documentation_generator': [
                "1. Compile technical specification from all artifacts",
                "2. Generate data dictionary from schema",
                "3. Create operations manual with runbooks",
                "4. Document lineage in visual format",
                "5. Produce stakeholder-specific summaries"
            ]
        }

        return prompts.get(agent_name, [
            "1. Analyze current context and constraints",
            "2. Identify gaps and missing information",
            "3. Generate recommendations",
            "4. Document findings",
            "5. Update knowledge graph"
        ])

    # -------------------------------------------------------------------------
    # SERIALIZATION
    # -------------------------------------------------------------------------

    def to_json(self) -> str:
        """Serialize the graph to JSON."""
        data = {
            'use_case_id': self.use_case_id,
            'nodes': [n.to_dict() for n in self.nodes.values()],
            'edges': [e.to_dict() for e in self.edges.values()],
            'constraint_checks': [
                {
                    'constraint_type': c.constraint_type.value,
                    'is_satisfied': c.is_satisfied,
                    'affected_nodes': c.affected_nodes,
                    'message': c.message,
                    'severity': c.severity,
                    'recommendation': c.recommendation
                }
                for c in self._constraint_checks
            ],
            'agent_completeness': self._agent_completeness
        }
        return json.dumps(data, indent=2, default=str)

    @classmethod
    def from_json(cls, json_str: str) -> 'AgentKnowledgeGraph':
        """Deserialize a graph from JSON."""
        data = json.loads(json_str)
        graph = cls(data['use_case_id'])

        for node_data in data.get('nodes', []):
            node = GraphNode(
                node_id=node_data['node_id'],
                node_type=NodeType(node_data['node_type']),
                node_name=node_data['node_name'],
                attributes=node_data.get('attributes', {}),
                metadata=node_data.get('metadata', {}),
                completeness_score=node_data.get('completeness_score', 0.0),
                constraints_satisfied=node_data.get('constraints_satisfied', []),
                constraints_violated=node_data.get('constraints_violated', []),
                agent_source=node_data.get('agent_source')
            )
            graph.add_node(node)

        for edge_data in data.get('edges', []):
            edge = GraphEdge(
                edge_id=edge_data['edge_id'],
                source_node_id=edge_data['source_node_id'],
                target_node_id=edge_data['target_node_id'],
                edge_type=EdgeType(edge_data['edge_type']),
                weight=edge_data.get('weight', 1.0),
                attributes=edge_data.get('attributes', {}),
                discovered_by=edge_data.get('discovered_by')
            )
            graph.add_edge(edge)

        return graph


# Convenience functions
def create_graph_for_use_case(use_case_id: str) -> AgentKnowledgeGraph:
    """Create a new knowledge graph for a use case."""
    return AgentKnowledgeGraph(use_case_id)


def build_graph_from_use_case_data(
    use_case_id: str,
    use_case_data: Dict[str, Any]
) -> AgentKnowledgeGraph:
    """Build a knowledge graph from existing use case data."""
    graph = AgentKnowledgeGraph(use_case_id)

    # Add use case node
    uc_node = GraphNode(
        node_id=use_case_id,
        node_type=NodeType.USE_CASE,
        node_name=use_case_data.get('use_case_name', 'Unnamed'),
        attributes=use_case_data
    )
    graph.add_node(uc_node)

    # Add source systems
    for system in use_case_data.get('source_systems', []):
        sys_node = GraphNode(
            node_id=system.get('system_id', f"SYS_{system.get('system_name', '')}"),
            node_type=NodeType.SOURCE_SYSTEM,
            node_name=system.get('system_name', ''),
            attributes=system
        )
        graph.add_node(sys_node)

    # Add source tables
    for table in use_case_data.get('source_tables', []):
        table_node = GraphNode(
            node_id=table.get('source_table_id', f"TBL_{table.get('table_name', '')}"),
            node_type=NodeType.SOURCE_TABLE,
            node_name=table.get('table_name', ''),
            attributes=table
        )
        graph.add_node(table_node)

    # Add columns
    for column in use_case_data.get('source_columns', []):
        col_node = GraphNode(
            node_id=column.get('column_id', f"COL_{column.get('column_name', '')}"),
            node_type=NodeType.SOURCE_COLUMN,
            node_name=column.get('column_name', ''),
            attributes=column
        )
        graph.add_node(col_node)

    # Add DQ rules
    for rule in use_case_data.get('data_quality_rules', []):
        rule_node = GraphNode(
            node_id=rule.get('rule_id', f"DQ_{rule.get('rule_name', '')}"),
            node_type=NodeType.DQ_RULE,
            node_name=rule.get('rule_name', ''),
            attributes=rule
        )
        graph.add_node(rule_node)

    # Add stakeholders
    for stakeholder in use_case_data.get('stakeholders', []):
        stake_node = GraphNode(
            node_id=stakeholder.get('stakeholder_id', f"STK_{stakeholder.get('stakeholder_name', '')}"),
            node_type=NodeType.STAKEHOLDER,
            node_name=stakeholder.get('stakeholder_name', ''),
            attributes=stakeholder
        )
        graph.add_node(stake_node)

    # Add target tables
    for table in use_case_data.get('target_tables', []):
        table_node = GraphNode(
            node_id=table.get('target_table_id', f"TGT_{table.get('table_name', '')}"),
            node_type=NodeType.TARGET_TABLE,
            node_name=table.get('table_name', ''),
            attributes=table
        )
        graph.add_node(table_node)

    # Add target columns
    for column in use_case_data.get('target_columns', []):
        col_node = GraphNode(
            node_id=column.get('column_id', f"TGTCOL_{column.get('column_name', '')}"),
            node_type=NodeType.TARGET_COLUMN,
            node_name=column.get('column_name', ''),
            attributes=column
        )
        graph.add_node(col_node)

    # Add transformation rules
    for rule in use_case_data.get('transformation_rules', []):
        trans_node = GraphNode(
            node_id=rule.get('rule_id', f"TRANS_{rule.get('rule_name', '')}"),
            node_type=NodeType.TRANSFORMATION,
            node_name=rule.get('rule_name', ''),
            attributes=rule
        )
        graph.add_node(trans_node)

    # Add functional requirements
    for req in use_case_data.get('functional_requirements', []):
        req_node = GraphNode(
            node_id=req.get('requirement_id', f"FR_{req.get('requirement_name', '')}"),
            node_type=NodeType.REQUIREMENT,
            node_name=req.get('requirement_name', ''),
            attributes=req
        )
        graph.add_node(req_node)

    # Add non-functional requirements
    for req in use_case_data.get('nonfunctional_requirements', []):
        req_node = GraphNode(
            node_id=req.get('requirement_id', f"NFR_{req.get('requirement_name', '')}"),
            node_type=NodeType.REQUIREMENT,
            node_name=req.get('requirement_name', ''),
            attributes=req
        )
        graph.add_node(req_node)

    # Add implementation records as business units (for impact analysis context)
    for impl in use_case_data.get('implementation', []):
        impl_node = GraphNode(
            node_id=impl.get('mapping_id', f"IMPL_{impl.get('implementation_id', '')}"),
            node_type=NodeType.BUSINESS_UNIT,
            node_name=impl.get('business_unit_code', ''),
            attributes=impl
        )
        graph.add_node(impl_node)

    # Run initial constraint checks
    graph.run_all_constraint_checks()

    return graph
