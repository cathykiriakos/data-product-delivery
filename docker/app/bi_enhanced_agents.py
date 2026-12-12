"""
NiData BI-Enhanced Agents
Agent implementations with BI metadata intelligence and Graph Context integration.

This module provides enhanced versions of the 8-agent framework:
- Requirements Analyzer: Blends human input, BI metadata, and graph traversal
- Quality Validator: PII detection at Bronze layer with masking logic generation
- Test Case Generator: Gold Layer reconciliation against BI calculated field logic
- Impact Analyzer: Multi-hop graph analysis for downstream impacts
"""

import re
import json
import uuid
import logging
from typing import Dict, List, Optional, Any, Set, Tuple
from datetime import datetime
from dataclasses import dataclass, field, asdict
from enum import Enum

from agent_orchestration import BaseAgent
from agent_knowledge_graph import (
    AgentKnowledgeGraph,
    GraphNode,
    GraphEdge,
    NodeType,
    EdgeType,
    AgentContext
)
from graph_query_layer import GraphQueryLayer, ImpactAssessment, TraversalDirection

logger = logging.getLogger(__name__)


# =============================================================================
# DATA CLASSES
# =============================================================================

@dataclass
class PIIDetectionResult:
    """Result of PII detection analysis."""
    column_name: str
    table_name: str
    pii_type: str
    confidence: float
    masking_recommendation: str
    masking_logic: str
    access_level: str  # RESTRICTED, PRIVILEGED, PUBLIC

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class ReconciliationTest:
    """Test case for reconciling Gold Layer with BI logic."""
    test_id: str
    test_name: str
    bi_field_name: str
    bi_formula: str
    gold_layer_sql: str
    expected_match_type: str  # EXACT, TOLERANCE, DIRECTIONAL
    tolerance: Optional[float] = None
    test_data_requirements: List[str] = field(default_factory=list)
    validation_query: str = ""

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class RequirementBIAlignment:
    """Alignment between a requirement and BI metadata."""
    requirement_id: str
    requirement_text: str
    aligned_bi_fields: List[str]
    alignment_score: float
    gaps: List[str]
    recommendations: List[str]

    def to_dict(self) -> Dict:
        return asdict(self)


class PIIType(str, Enum):
    """Types of PII data."""
    SSN = "SSN"
    EMAIL = "EMAIL"
    PHONE = "PHONE"
    ADDRESS = "ADDRESS"
    CREDIT_CARD = "CREDIT_CARD"
    BANK_ACCOUNT = "BANK_ACCOUNT"
    DATE_OF_BIRTH = "DATE_OF_BIRTH"
    NAME = "NAME"
    PASSPORT = "PASSPORT"
    DRIVER_LICENSE = "DRIVER_LICENSE"
    HEALTH_INFO = "HEALTH_INFO"
    FINANCIAL = "FINANCIAL"
    BIOMETRIC = "BIOMETRIC"


class MaskingStrategy(str, Enum):
    """Data masking strategies."""
    HASH = "HASH"
    TRUNCATE = "TRUNCATE"
    REDACT = "REDACT"
    TOKENIZE = "TOKENIZE"
    ENCRYPT = "ENCRYPT"
    GENERALIZE = "GENERALIZE"
    NULLIFY = "NULLIFY"


# =============================================================================
# ENHANCED REQUIREMENTS ANALYZER
# =============================================================================

class EnhancedRequirementsAnalyzer(BaseAgent):
    """
    Enhanced Requirements Analyzer that blends:
    - Human input (use case data)
    - BI metadata (calculated fields, LOD expressions, DAX measures)
    - Graph traversal insights (entity relationships, constraints)
    """

    def __init__(
        self,
        config: Dict,
        query_layer: GraphQueryLayer,
        workflow_id: Optional[str] = None
    ):
        super().__init__("requirements_analyzer", config, workflow_id)
        self.query_layer = query_layer

    def execute(
        self,
        use_case_id: str,
        use_case_data: Dict[str, Any],
        bi_metadata: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Analyze requirements with BI metadata blending.

        Args:
            use_case_id: Use case ID
            use_case_data: Raw use case data
            bi_metadata: BI metadata from discovery

        Returns:
            Analysis results with BI alignment
        """
        self.log_execution(use_case_id, "RUNNING")
        self.logger.info(f"Analyzing requirements for use case: {use_case_id}")

        try:
            # Get graph context for requirements analysis
            context = self.query_layer.get_agent_context_window(
                agent_name='requirements_analyzer',
                include_bi_metadata=True
            )

            # Extract requirements
            functional_reqs = use_case_data.get('functional_requirements', [])
            nonfunctional_reqs = use_case_data.get('nonfunctional_requirements', [])

            # Get BI calculated fields
            bi_fields = bi_metadata.get('calculated_fields', []) if bi_metadata else []

            # Analyze alignment between requirements and BI logic
            alignments = self._analyze_bi_alignment(functional_reqs, bi_fields)

            # Identify gaps
            gaps = self._identify_requirement_gaps(
                functional_reqs,
                bi_fields,
                context
            )

            # Generate structured requirements from BI metadata
            inferred_requirements = self._infer_requirements_from_bi(bi_fields)

            # Build analysis output
            analysis = {
                'use_case_id': use_case_id,
                'agent_name': self.agent_name,
                'timestamp': datetime.now().isoformat(),
                'requirements_analysis': {
                    'functional_requirements_count': len(functional_reqs),
                    'nonfunctional_requirements_count': len(nonfunctional_reqs),
                    'completeness_score': context.completeness_scores.get('REQUIREMENT', 0)
                },
                'bi_alignment': [a.to_dict() for a in alignments],
                'gaps_identified': gaps,
                'inferred_requirements': inferred_requirements,
                'graph_insights': {
                    'constraint_status': context.constraint_status,
                    'recommendations': context.recommendations
                },
                'next_steps': self._generate_next_steps(gaps, alignments)
            }

            self.log_execution(use_case_id, "COMPLETED", output_data=analysis)
            return analysis

        except Exception as e:
            self.logger.error(f"Requirements analysis failed: {e}")
            self.log_execution(use_case_id, "FAILED", error_message=str(e))
            raise

    def _analyze_bi_alignment(
        self,
        requirements: List[Dict],
        bi_fields: List[Dict]
    ) -> List[RequirementBIAlignment]:
        """Analyze how requirements align with BI calculated fields."""
        alignments = []

        for req in requirements:
            req_text = req.get('requirement_description', req.get('description', ''))
            req_id = req.get('requirement_id', req.get('id', 'UNKNOWN'))

            # Find matching BI fields
            matched_fields = []
            gaps = []
            recommendations = []

            for bi_field in bi_fields:
                field_name = bi_field.get('field_name', '')
                formula = bi_field.get('formula', '')

                # Simple keyword matching (would use NLP in production)
                if self._text_similarity(req_text, field_name) > 0.3:
                    matched_fields.append(field_name)

                    # Check if the BI logic is documented in requirement
                    if formula and not any(keyword in req_text.lower() for keyword in ['calculate', 'compute', 'aggregate']):
                        gaps.append(f"Requirement doesn't specify calculation logic present in BI field '{field_name}'")
                        recommendations.append(f"Consider adding calculation logic from BI: {formula[:100]}...")

            # Calculate alignment score
            alignment_score = len(matched_fields) / max(len(bi_fields), 1) if bi_fields else 1.0

            alignments.append(RequirementBIAlignment(
                requirement_id=req_id,
                requirement_text=req_text[:200],
                aligned_bi_fields=matched_fields,
                alignment_score=alignment_score,
                gaps=gaps,
                recommendations=recommendations
            ))

        return alignments

    def _text_similarity(self, text1: str, text2: str) -> float:
        """Simple text similarity based on word overlap."""
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().replace('_', ' ').split())
        intersection = words1 & words2
        union = words1 | words2
        return len(intersection) / len(union) if union else 0.0

    def _identify_requirement_gaps(
        self,
        requirements: List[Dict],
        bi_fields: List[Dict],
        context: Any
    ) -> List[Dict[str, Any]]:
        """Identify gaps between requirements and BI/graph context."""
        gaps = []

        # Check for BI fields without corresponding requirements
        req_texts = ' '.join([
            req.get('requirement_description', req.get('description', ''))
            for req in requirements
        ]).lower()

        for bi_field in bi_fields:
            field_name = bi_field.get('field_name', '').lower()
            calc_type = bi_field.get('calculation_type', '')

            if field_name.replace('_', ' ') not in req_texts:
                gaps.append({
                    'gap_type': 'BI_FIELD_NOT_IN_REQUIREMENTS',
                    'bi_field': bi_field.get('field_name'),
                    'calculation_type': calc_type,
                    'severity': 'HIGH' if calc_type in ['LOD_EXPRESSION', 'DAX_MEASURE'] else 'MEDIUM',
                    'recommendation': f"Add requirement to document business logic for '{bi_field.get('field_name')}'"
                })

        # Check for constraint violations
        for constraint, satisfied in context.constraint_status.items():
            if not satisfied:
                gaps.append({
                    'gap_type': 'CONSTRAINT_VIOLATION',
                    'constraint': constraint,
                    'severity': 'CRITICAL',
                    'recommendation': f"Address constraint violation: {constraint}"
                })

        return gaps

    def _infer_requirements_from_bi(
        self,
        bi_fields: List[Dict]
    ) -> List[Dict[str, Any]]:
        """Infer functional requirements from BI calculated fields."""
        inferred = []

        for bi_field in bi_fields:
            calc_type = bi_field.get('calculation_type', '')
            formula = bi_field.get('formula', '')

            if calc_type in ['LOD_EXPRESSION', 'DAX_MEASURE']:
                inferred.append({
                    'inferred_requirement_id': f"INF_{uuid.uuid4().hex[:8]}",
                    'requirement_name': f"Support {bi_field.get('field_name')} calculation",
                    'requirement_description': f"The system must support the calculation '{bi_field.get('field_name')}' "
                                              f"using the following logic: {formula[:200]}",
                    'source': 'BI_METADATA',
                    'bi_field_reference': bi_field.get('field_name'),
                    'priority': 'HIGH',
                    'testable': True
                })

        return inferred

    def _generate_next_steps(
        self,
        gaps: List[Dict],
        alignments: List[RequirementBIAlignment]
    ) -> List[str]:
        """Generate actionable next steps."""
        steps = []

        critical_gaps = [g for g in gaps if g.get('severity') == 'CRITICAL']
        if critical_gaps:
            steps.append(f"Address {len(critical_gaps)} critical gaps before proceeding")

        unaligned = [a for a in alignments if a.alignment_score < 0.3]
        if unaligned:
            steps.append(f"Review {len(unaligned)} requirements with low BI alignment")

        if any(g.get('gap_type') == 'BI_FIELD_NOT_IN_REQUIREMENTS' for g in gaps):
            steps.append("Add requirements for undocumented BI calculated fields")

        steps.append("Review inferred requirements with business stakeholders")

        return steps


# =============================================================================
# ENHANCED QUALITY VALIDATOR
# =============================================================================

class EnhancedQualityValidator(BaseAgent):
    """
    Enhanced Quality Validator with:
    - PII detection at Bronze ingestion point
    - Masking logic generation
    - Access control recommendations
    """

    # PII detection patterns
    PII_PATTERNS = {
        PIIType.SSN: [
            r'ssn', r'social_security', r'social_sec', r'ss_number', r'ss_num'
        ],
        PIIType.EMAIL: [
            r'email', r'e_mail', r'email_address', r'mail_addr'
        ],
        PIIType.PHONE: [
            r'phone', r'telephone', r'mobile', r'cell', r'fax', r'tel_num'
        ],
        PIIType.ADDRESS: [
            r'address', r'addr', r'street', r'city', r'state', r'zip', r'postal',
            r'country', r'zip_code', r'zipcode'
        ],
        PIIType.CREDIT_CARD: [
            r'credit_card', r'cc_num', r'card_number', r'creditcard', r'cc_number'
        ],
        PIIType.BANK_ACCOUNT: [
            r'bank_account', r'account_num', r'acct_num', r'routing_num', r'iban'
        ],
        PIIType.DATE_OF_BIRTH: [
            r'dob', r'date_of_birth', r'birth_date', r'birthdate', r'birthday'
        ],
        PIIType.NAME: [
            r'first_name', r'last_name', r'full_name', r'customer_name',
            r'fname', r'lname', r'surname', r'given_name'
        ],
        PIIType.PASSPORT: [
            r'passport', r'passport_num', r'passport_number'
        ],
        PIIType.DRIVER_LICENSE: [
            r'driver_license', r'dl_num', r'license_number', r'drivers_lic'
        ],
        PIIType.HEALTH_INFO: [
            r'diagnosis', r'patient', r'medical', r'health', r'prescription',
            r'icd_code', r'condition', r'symptom'
        ],
        PIIType.FINANCIAL: [
            r'salary', r'income', r'tax_id', r'ein', r'wage', r'compensation'
        ]
    }

    # Masking strategies per PII type
    MASKING_STRATEGIES = {
        PIIType.SSN: (MaskingStrategy.HASH, "SHA256 hash with salt"),
        PIIType.EMAIL: (MaskingStrategy.TOKENIZE, "Replace with token, store mapping separately"),
        PIIType.PHONE: (MaskingStrategy.TRUNCATE, "Show last 4 digits only"),
        PIIType.ADDRESS: (MaskingStrategy.GENERALIZE, "Generalize to city/state only"),
        PIIType.CREDIT_CARD: (MaskingStrategy.HASH, "SHA256 hash, never store raw"),
        PIIType.BANK_ACCOUNT: (MaskingStrategy.ENCRYPT, "AES-256 encryption"),
        PIIType.DATE_OF_BIRTH: (MaskingStrategy.GENERALIZE, "Generalize to year or age range"),
        PIIType.NAME: (MaskingStrategy.TOKENIZE, "Replace with pseudonym"),
        PIIType.PASSPORT: (MaskingStrategy.HASH, "SHA256 hash with salt"),
        PIIType.DRIVER_LICENSE: (MaskingStrategy.HASH, "SHA256 hash with salt"),
        PIIType.HEALTH_INFO: (MaskingStrategy.REDACT, "Redact entirely for non-privileged users"),
        PIIType.FINANCIAL: (MaskingStrategy.GENERALIZE, "Generalize to ranges")
    }

    def __init__(
        self,
        config: Dict,
        query_layer: GraphQueryLayer,
        workflow_id: Optional[str] = None
    ):
        super().__init__("quality_validator", config, workflow_id)
        self.query_layer = query_layer

    def execute(
        self,
        use_case_id: str,
        source_columns: List[Dict[str, Any]],
        existing_dq_rules: Optional[List[Dict]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Validate data quality with PII detection.

        Args:
            use_case_id: Use case ID
            source_columns: List of source column definitions
            existing_dq_rules: Existing DQ rules

        Returns:
            Validation results with PII findings and masking recommendations
        """
        self.log_execution(use_case_id, "RUNNING")
        self.logger.info(f"Validating quality for use case: {use_case_id}")

        try:
            # Detect PII in source columns
            pii_findings = self._detect_pii(source_columns)

            # Generate masking logic for each PII finding
            masking_logic = self._generate_masking_logic(pii_findings)

            # Validate existing DQ rules
            dq_validation = self._validate_dq_rules(existing_dq_rules or [], source_columns)

            # Generate additional DQ rules for PII columns
            pii_dq_rules = self._generate_pii_dq_rules(pii_findings)

            # Get graph context for constraint checking
            context = self.query_layer.get_agent_context_window(
                agent_name='quality_validator'
            )

            # Build output
            result = {
                'use_case_id': use_case_id,
                'agent_name': self.agent_name,
                'timestamp': datetime.now().isoformat(),
                'pii_detection': {
                    'total_columns_scanned': len(source_columns),
                    'pii_columns_found': len(pii_findings),
                    'findings': [f.to_dict() for f in pii_findings]
                },
                'masking_recommendations': masking_logic,
                'dq_validation': dq_validation,
                'additional_dq_rules': pii_dq_rules,
                'access_control_matrix': self._generate_access_matrix(pii_findings),
                'constraint_status': context.constraint_status,
                'bronze_layer_guidance': self._generate_bronze_guidance(pii_findings)
            }

            self.log_execution(use_case_id, "COMPLETED", output_data=result)
            return result

        except Exception as e:
            self.logger.error(f"Quality validation failed: {e}")
            self.log_execution(use_case_id, "FAILED", error_message=str(e))
            raise

    def _detect_pii(self, columns: List[Dict[str, Any]]) -> List[PIIDetectionResult]:
        """Detect PII in column definitions."""
        findings = []

        for column in columns:
            column_name = column.get('column_name', '').lower()
            table_name = column.get('table_name', column.get('source_table_id', 'unknown'))
            data_type = column.get('data_type', '').lower()

            for pii_type, patterns in self.PII_PATTERNS.items():
                for pattern in patterns:
                    if re.search(pattern, column_name):
                        # Calculate confidence based on match quality
                        confidence = self._calculate_pii_confidence(
                            column_name, pattern, data_type, pii_type
                        )

                        if confidence >= 0.5:  # Threshold for reporting
                            strategy, description = self.MASKING_STRATEGIES.get(
                                pii_type,
                                (MaskingStrategy.REDACT, "Redact by default")
                            )

                            findings.append(PIIDetectionResult(
                                column_name=column.get('column_name', ''),
                                table_name=table_name,
                                pii_type=pii_type.value,
                                confidence=confidence,
                                masking_recommendation=description,
                                masking_logic=self._generate_masking_sql(
                                    column.get('column_name', ''),
                                    strategy,
                                    pii_type
                                ),
                                access_level='RESTRICTED' if pii_type in [
                                    PIIType.SSN, PIIType.CREDIT_CARD, PIIType.HEALTH_INFO
                                ] else 'PRIVILEGED'
                            ))
                            break  # Found match, move to next column

        return findings

    def _calculate_pii_confidence(
        self,
        column_name: str,
        pattern: str,
        data_type: str,
        pii_type: PIIType
    ) -> float:
        """Calculate confidence score for PII detection."""
        confidence = 0.5  # Base confidence for pattern match

        # Boost for exact pattern match
        if pattern == column_name:
            confidence += 0.3

        # Boost based on data type alignment
        type_alignments = {
            PIIType.EMAIL: ['string', 'varchar', 'text'],
            PIIType.PHONE: ['string', 'varchar', 'bigint', 'text'],
            PIIType.SSN: ['string', 'varchar', 'char'],
            PIIType.DATE_OF_BIRTH: ['date', 'datetime', 'timestamp'],
            PIIType.CREDIT_CARD: ['string', 'varchar', 'bigint']
        }

        if pii_type in type_alignments:
            if any(t in data_type for t in type_alignments[pii_type]):
                confidence += 0.2

        return min(confidence, 1.0)

    def _generate_masking_sql(
        self,
        column_name: str,
        strategy: MaskingStrategy,
        pii_type: PIIType
    ) -> str:
        """Generate SQL masking logic for a column."""
        if strategy == MaskingStrategy.HASH:
            return f"SHA2({column_name} || current_timestamp(), 256) AS {column_name}_masked"

        elif strategy == MaskingStrategy.TRUNCATE:
            if pii_type == PIIType.PHONE:
                return f"CONCAT('***-***-', RIGHT({column_name}, 4)) AS {column_name}_masked"
            return f"LEFT({column_name}, 4) || '****' AS {column_name}_masked"

        elif strategy == MaskingStrategy.REDACT:
            return f"'[REDACTED]' AS {column_name}_masked"

        elif strategy == MaskingStrategy.TOKENIZE:
            return f"MD5({column_name}) AS {column_name}_token"

        elif strategy == MaskingStrategy.ENCRYPT:
            return f"AES_ENCRYPT({column_name}, secret('pii_encryption_key')) AS {column_name}_encrypted"

        elif strategy == MaskingStrategy.GENERALIZE:
            if pii_type == PIIType.DATE_OF_BIRTH:
                return f"YEAR({column_name}) AS {column_name}_year_only"
            elif pii_type == PIIType.ADDRESS:
                return f"CONCAT(city, ', ', state) AS {column_name}_generalized"
            elif pii_type == PIIType.FINANCIAL:
                return f"""CASE
                    WHEN {column_name} < 50000 THEN 'Under 50K'
                    WHEN {column_name} < 100000 THEN '50K-100K'
                    ELSE 'Over 100K'
                END AS {column_name}_range"""
            return f"'[GENERALIZED]' AS {column_name}_masked"

        return f"'[MASKED]' AS {column_name}_masked"

    def _generate_masking_logic(
        self,
        pii_findings: List[PIIDetectionResult]
    ) -> Dict[str, Any]:
        """Generate comprehensive masking logic."""
        by_table = {}

        for finding in pii_findings:
            if finding.table_name not in by_table:
                by_table[finding.table_name] = {
                    'columns': [],
                    'view_sql': []
                }

            by_table[finding.table_name]['columns'].append({
                'column': finding.column_name,
                'pii_type': finding.pii_type,
                'masking_sql': finding.masking_logic
            })

        # Generate view SQL for each table
        for table_name, data in by_table.items():
            columns_masked = [c['masking_sql'] for c in data['columns']]
            data['masked_view_sql'] = f"""
CREATE OR REPLACE VIEW {table_name}_masked AS
SELECT
    -- Original non-PII columns
    * EXCEPT ({', '.join(c['column'] for c in data['columns'])}),
    -- Masked PII columns
    {', '.join(columns_masked)}
FROM {table_name}
"""

        return by_table

    def _validate_dq_rules(
        self,
        existing_rules: List[Dict],
        columns: List[Dict]
    ) -> Dict[str, Any]:
        """Validate existing DQ rules for completeness."""
        validation = {
            'total_rules': len(existing_rules),
            'rules_by_type': {},
            'coverage': {},
            'issues': []
        }

        # Count rules by type
        for rule in existing_rules:
            rule_type = rule.get('rule_type_code', 'UNKNOWN')
            validation['rules_by_type'][rule_type] = validation['rules_by_type'].get(rule_type, 0) + 1

        # Check coverage
        columns_with_rules = set()
        for rule in existing_rules:
            if rule.get('target_column'):
                columns_with_rules.add(rule['target_column'])

        total_columns = len(columns)
        covered_columns = len(columns_with_rules)
        validation['coverage'] = {
            'total_columns': total_columns,
            'columns_with_rules': covered_columns,
            'coverage_percentage': (covered_columns / total_columns * 100) if total_columns > 0 else 0
        }

        # Identify issues
        if not any(r.get('rule_type_code') == 'NOT_NULL' for r in existing_rules):
            validation['issues'].append("No NOT_NULL rules defined")

        if not any(r.get('rule_type_code') == 'UNIQUE' for r in existing_rules):
            validation['issues'].append("No UNIQUE rules defined")

        return validation

    def _generate_pii_dq_rules(
        self,
        pii_findings: List[PIIDetectionResult]
    ) -> List[Dict[str, Any]]:
        """Generate DQ rules for PII columns."""
        rules = []

        for finding in pii_findings:
            # Rule: PII column should not be null (if it exists, it should be complete)
            rules.append({
                'rule_id': f"DQ_PII_{uuid.uuid4().hex[:8]}",
                'rule_name': f"PII Completeness - {finding.column_name}",
                'rule_type_code': 'NOT_NULL',
                'target_column': finding.column_name,
                'rule_definition': f"{finding.column_name} IS NOT NULL",
                'severity_level': 'HIGH',
                'failure_action': 'WARN',
                'description': f"Ensure PII field {finding.column_name} is complete when present"
            })

            # Rule: PII column format validation
            if finding.pii_type == 'EMAIL':
                rules.append({
                    'rule_id': f"DQ_FORMAT_{uuid.uuid4().hex[:8]}",
                    'rule_name': f"Email Format - {finding.column_name}",
                    'rule_type_code': 'FORMAT',
                    'target_column': finding.column_name,
                    'rule_definition': f"{finding.column_name} RLIKE '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{{2,}}$'",
                    'severity_level': 'MEDIUM',
                    'failure_action': 'WARN',
                    'description': f"Validate email format for {finding.column_name}"
                })

            elif finding.pii_type == 'SSN':
                rules.append({
                    'rule_id': f"DQ_FORMAT_{uuid.uuid4().hex[:8]}",
                    'rule_name': f"SSN Format - {finding.column_name}",
                    'rule_type_code': 'FORMAT',
                    'target_column': finding.column_name,
                    'rule_definition': f"{finding.column_name} RLIKE '^[0-9]{{3}}-?[0-9]{{2}}-?[0-9]{{4}}$'",
                    'severity_level': 'CRITICAL',
                    'failure_action': 'FAIL',
                    'description': f"Validate SSN format for {finding.column_name}"
                })

        return rules

    def _generate_access_matrix(
        self,
        pii_findings: List[PIIDetectionResult]
    ) -> Dict[str, Any]:
        """Generate access control matrix for PII data."""
        matrix = {
            'roles': ['data_engineer', 'data_analyst', 'business_user', 'privileged_user', 'admin'],
            'access_rules': []
        }

        for finding in pii_findings:
            access_rule = {
                'column': finding.column_name,
                'table': finding.table_name,
                'pii_type': finding.pii_type,
                'access_by_role': {}
            }

            if finding.access_level == 'RESTRICTED':
                access_rule['access_by_role'] = {
                    'data_engineer': 'MASKED',
                    'data_analyst': 'MASKED',
                    'business_user': 'NO_ACCESS',
                    'privileged_user': 'MASKED',
                    'admin': 'RAW'
                }
            else:  # PRIVILEGED
                access_rule['access_by_role'] = {
                    'data_engineer': 'MASKED',
                    'data_analyst': 'MASKED',
                    'business_user': 'MASKED',
                    'privileged_user': 'RAW',
                    'admin': 'RAW'
                }

            matrix['access_rules'].append(access_rule)

        return matrix

    def _generate_bronze_guidance(
        self,
        pii_findings: List[PIIDetectionResult]
    ) -> Dict[str, Any]:
        """Generate Bronze layer guidance for PII handling."""
        return {
            'ingestion_recommendations': [
                "Ingest PII data into a RESTRICTED bronze table",
                "Apply column-level encryption during ingestion for sensitive PII",
                "Create separate masked views for general access",
                "Log all raw data access for audit purposes"
            ],
            'table_structure': {
                'raw_table_suffix': '_raw',
                'masked_view_suffix': '_masked',
                'access_log_table': 'pii_access_audit_log'
            },
            'pii_columns_requiring_encryption': [
                f.column_name for f in pii_findings
                if f.pii_type in ['SSN', 'CREDIT_CARD', 'BANK_ACCOUNT']
            ],
            'unity_catalog_tags': [
                {'column': f.column_name, 'tag': f'PII:{f.pii_type}'}
                for f in pii_findings
            ]
        }


# =============================================================================
# ENHANCED TEST CASE GENERATOR
# =============================================================================

class EnhancedTestCaseGenerator(BaseAgent):
    """
    Enhanced Test Case Generator that:
    - Creates validation tests reconciling Gold Layer with BI logic
    - Generates tests for LOD expressions and DAX measures
    - Ensures aggregate consistency
    """

    def __init__(
        self,
        config: Dict,
        query_layer: GraphQueryLayer,
        workflow_id: Optional[str] = None
    ):
        super().__init__("test_case_generator", config, workflow_id)
        self.query_layer = query_layer

    def execute(
        self,
        use_case_id: str,
        bi_calculated_fields: List[Dict[str, Any]],
        gold_layer_schema: Dict[str, Any],
        dq_rules: Optional[List[Dict]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate test cases including Gold Layer reconciliation.

        Args:
            use_case_id: Use case ID
            bi_calculated_fields: BI calculated fields to reconcile
            gold_layer_schema: Gold layer table/view schema
            dq_rules: DQ rules to convert to tests

        Returns:
            Test cases including reconciliation tests
        """
        self.log_execution(use_case_id, "RUNNING")
        self.logger.info(f"Generating test cases for use case: {use_case_id}")

        try:
            # Generate reconciliation tests for BI calculated fields
            reconciliation_tests = self._generate_reconciliation_tests(
                bi_calculated_fields,
                gold_layer_schema
            )

            # Generate DQ test cases
            dq_tests = self._generate_dq_tests(dq_rules or [])

            # Generate edge case tests
            edge_case_tests = self._generate_edge_case_tests(
                bi_calculated_fields,
                gold_layer_schema
            )

            # Generate sample test data requirements
            test_data_specs = self._generate_test_data_specs(
                bi_calculated_fields,
                gold_layer_schema
            )

            result = {
                'use_case_id': use_case_id,
                'agent_name': self.agent_name,
                'timestamp': datetime.now().isoformat(),
                'reconciliation_tests': [t.to_dict() for t in reconciliation_tests],
                'dq_tests': dq_tests,
                'edge_case_tests': edge_case_tests,
                'test_data_specifications': test_data_specs,
                'summary': {
                    'total_reconciliation_tests': len(reconciliation_tests),
                    'total_dq_tests': len(dq_tests),
                    'total_edge_case_tests': len(edge_case_tests)
                }
            }

            self.log_execution(use_case_id, "COMPLETED", output_data=result)
            return result

        except Exception as e:
            self.logger.error(f"Test case generation failed: {e}")
            self.log_execution(use_case_id, "FAILED", error_message=str(e))
            raise

    def _generate_reconciliation_tests(
        self,
        bi_fields: List[Dict],
        gold_schema: Dict
    ) -> List[ReconciliationTest]:
        """Generate tests to reconcile Gold Layer with BI calculated fields."""
        tests = []

        for bi_field in bi_fields:
            calc_type = bi_field.get('calculation_type', '')
            formula = bi_field.get('formula', '')
            field_name = bi_field.get('field_name', '')

            # Convert BI formula to SQL
            gold_sql = self._convert_bi_formula_to_sql(
                formula,
                calc_type,
                gold_schema
            )

            # Determine match type and tolerance
            if calc_type in ['LOD_EXPRESSION', 'DAX_MEASURE']:
                match_type = 'TOLERANCE'
                tolerance = 0.01
            elif 'SUM' in formula.upper() or 'COUNT' in formula.upper():
                match_type = 'EXACT'
                tolerance = None
            else:
                match_type = 'TOLERANCE'
                tolerance = 0.001

            test = ReconciliationTest(
                test_id=f"RECON_{uuid.uuid4().hex[:8]}",
                test_name=f"Reconcile {field_name} with Gold Layer",
                bi_field_name=field_name,
                bi_formula=formula,
                gold_layer_sql=gold_sql,
                expected_match_type=match_type,
                tolerance=tolerance,
                test_data_requirements=[
                    "Minimum 1000 rows in source tables",
                    "Include edge cases (nulls, extreme values)",
                    "Cover all dimension combinations used in BI"
                ],
                validation_query=self._generate_validation_query(
                    field_name, gold_sql, match_type, tolerance
                )
            )
            tests.append(test)

        return tests

    def _convert_bi_formula_to_sql(
        self,
        formula: str,
        calc_type: str,
        gold_schema: Dict
    ) -> str:
        """Convert BI formula to equivalent SQL."""
        if not formula:
            return "-- Unable to convert: No formula provided"

        # Simple conversion patterns
        sql = formula

        # Handle Tableau LOD expressions
        if calc_type == 'LOD_EXPRESSION':
            # Extract LOD components
            lod_match = re.search(
                r'\{(FIXED|INCLUDE|EXCLUDE)\s+\[([^\]]+)\]\s*:\s*(.+?)\}',
                formula,
                re.IGNORECASE | re.DOTALL
            )
            if lod_match:
                lod_type = lod_match.group(1).upper()
                dimensions = lod_match.group(2)
                aggregation = lod_match.group(3)

                # Convert to Window Function or subquery
                if lod_type == 'FIXED':
                    sql = f"""
-- FIXED LOD equivalent
SELECT {dimensions}, {aggregation}
FROM gold_layer_table
GROUP BY {dimensions}
"""
                elif lod_type == 'INCLUDE':
                    sql = f"""
-- INCLUDE LOD equivalent (add dimension to current grain)
{aggregation} OVER (PARTITION BY {dimensions})
"""
                else:  # EXCLUDE
                    sql = f"""
-- EXCLUDE LOD equivalent (remove dimension from current grain)
{aggregation} OVER (PARTITION BY all_dims_except_{dimensions})
"""

        # Handle DAX measures
        elif calc_type == 'DAX_MEASURE':
            # Basic DAX to SQL conversion
            sql = sql.replace('CALCULATE(', '-- CALCULATE: ')
            sql = sql.replace('SUMX(', 'SUM(')
            sql = sql.replace('AVERAGEX(', 'AVG(')
            sql = sql.replace('FILTER(', '-- FILTER: WHERE ')
            sql = sql.replace('ALL(', '-- ALL: no filter on ')

        # Handle simple aggregations
        else:
            # Convert Tableau syntax to SQL
            sql = sql.replace('[', '')
            sql = sql.replace(']', '')

        return sql

    def _generate_validation_query(
        self,
        field_name: str,
        gold_sql: str,
        match_type: str,
        tolerance: Optional[float]
    ) -> str:
        """Generate a validation query to compare BI and Gold Layer results."""
        if match_type == 'EXACT':
            return f"""
-- Exact match validation for {field_name}
SELECT
    CASE
        WHEN bi_result = gold_result THEN 'PASS'
        ELSE 'FAIL'
    END AS test_result,
    bi_result,
    gold_result,
    ABS(bi_result - gold_result) AS difference
FROM (
    SELECT
        (SELECT {field_name} FROM bi_export) AS bi_result,
        ({gold_sql}) AS gold_result
)
"""
        else:
            return f"""
-- Tolerance match validation for {field_name}
SELECT
    CASE
        WHEN ABS(bi_result - gold_result) / NULLIF(bi_result, 0) <= {tolerance or 0.01}
        THEN 'PASS'
        ELSE 'FAIL'
    END AS test_result,
    bi_result,
    gold_result,
    ABS(bi_result - gold_result) AS absolute_difference,
    ABS(bi_result - gold_result) / NULLIF(bi_result, 0) * 100 AS percentage_difference
FROM (
    SELECT
        (SELECT {field_name} FROM bi_export) AS bi_result,
        ({gold_sql}) AS gold_result
)
"""

    def _generate_dq_tests(self, dq_rules: List[Dict]) -> List[Dict[str, Any]]:
        """Generate test cases from DQ rules."""
        tests = []

        for rule in dq_rules:
            test = {
                'test_id': f"DQ_TEST_{uuid.uuid4().hex[:8]}",
                'test_name': f"DQ: {rule.get('rule_name', 'Unknown')}",
                'rule_id': rule.get('rule_id'),
                'test_sql': rule.get('rule_sql', rule.get('rule_definition', '')),
                'expected_result': 'All records pass',
                'severity': rule.get('severity_level', 'MEDIUM'),
                'test_category': 'DATA_QUALITY'
            }
            tests.append(test)

        return tests

    def _generate_edge_case_tests(
        self,
        bi_fields: List[Dict],
        gold_schema: Dict
    ) -> List[Dict[str, Any]]:
        """Generate edge case tests."""
        edge_cases = []

        for bi_field in bi_fields:
            field_name = bi_field.get('field_name', '')
            formula = bi_field.get('formula', '')

            # Null handling test
            edge_cases.append({
                'test_id': f"EDGE_NULL_{uuid.uuid4().hex[:8]}",
                'test_name': f"Null handling for {field_name}",
                'test_description': f"Verify {field_name} handles null inputs correctly",
                'test_scenario': 'Insert records with null values in source columns',
                'expected_behavior': 'Nulls should be handled per BI logic (exclude or coalesce)',
                'test_category': 'EDGE_CASE'
            })

            # Division by zero test (if applicable)
            if '/' in formula:
                edge_cases.append({
                    'test_id': f"EDGE_DIV0_{uuid.uuid4().hex[:8]}",
                    'test_name': f"Division by zero for {field_name}",
                    'test_description': f"Verify {field_name} handles division by zero",
                    'test_scenario': 'Insert records that would cause division by zero',
                    'expected_behavior': 'Should return null or handled value, not error',
                    'test_category': 'EDGE_CASE'
                })

            # Boundary value test
            edge_cases.append({
                'test_id': f"EDGE_BOUND_{uuid.uuid4().hex[:8]}",
                'test_name': f"Boundary values for {field_name}",
                'test_description': f"Verify {field_name} handles extreme values",
                'test_scenario': 'Test with maximum/minimum numeric values',
                'expected_behavior': 'No overflow or precision loss',
                'test_category': 'EDGE_CASE'
            })

        return edge_cases

    def _generate_test_data_specs(
        self,
        bi_fields: List[Dict],
        gold_schema: Dict
    ) -> Dict[str, Any]:
        """Generate test data specifications."""
        return {
            'minimum_records': 1000,
            'required_scenarios': [
                'Happy path with valid data',
                'Null values in optional fields',
                'Empty strings vs nulls',
                'Boundary numeric values',
                'Special characters in text fields',
                'Date edge cases (leap year, timezone)',
                'All dimension combinations used in LOD'
            ],
            'data_distribution': {
                'normal_data': '70%',
                'edge_cases': '20%',
                'error_scenarios': '10%'
            },
            'bi_specific_requirements': [
                {
                    'field': f.get('field_name'),
                    'required_dimensions': f.get('referenced_fields', [])
                }
                for f in bi_fields if f.get('calculation_type') == 'LOD_EXPRESSION'
            ]
        }


# =============================================================================
# ENHANCED IMPACT ANALYZER
# =============================================================================

class EnhancedImpactAnalyzer(BaseAgent):
    """
    Enhanced Impact Analyzer with:
    - Multi-hop graph traversal for downstream impact analysis
    - Report and business unit impact assessment
    - Risk scoring and mitigation recommendations
    """

    def __init__(
        self,
        config: Dict,
        query_layer: GraphQueryLayer,
        workflow_id: Optional[str] = None
    ):
        super().__init__("impact_analyzer", config, workflow_id)
        self.query_layer = query_layer

    def execute(
        self,
        use_case_id: str,
        source_tables: List[Dict[str, Any]],
        proposed_changes: Optional[List[Dict]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Analyze impact using multi-hop graph traversal.

        Args:
            use_case_id: Use case ID
            source_tables: Source tables involved
            proposed_changes: List of proposed changes

        Returns:
            Impact analysis with downstream effects
        """
        self.log_execution(use_case_id, "RUNNING")
        self.logger.info(f"Analyzing impact for use case: {use_case_id}")

        try:
            # Perform multi-hop analysis for each source table
            impact_assessments = []
            all_impacted_reports = []
            all_impacted_units = set()

            for table in source_tables:
                table_id = table.get('source_table_id', f"TBL_{table.get('table_name', 'unknown')}")

                # Perform multi-hop traversal
                traversal = self.query_layer.traverse_multi_hop(
                    start_node_id=table_id,
                    max_hops=5,
                    direction=TraversalDirection.DOWNSTREAM
                )

                # Get impact assessment
                assessment = self.query_layer.analyze_impact(
                    node_id=table_id,
                    change_type='MODIFY',
                    change_description=f"Use case {use_case_id} consuming {table.get('table_name')}"
                )

                impact_assessments.append({
                    'table': table.get('table_name'),
                    'assessment': assessment.to_dict(),
                    'traversal_stats': traversal.to_dict()
                })

                all_impacted_reports.extend(assessment.impacted_reports)
                all_impacted_units.update(assessment.impacted_business_units)

            # Trace complete lineage paths
            lineage_analysis = self._analyze_lineage_impacts(source_tables)

            # Calculate overall risk
            overall_risk = self._calculate_overall_risk(impact_assessments)

            # Generate mitigation plan
            mitigation_plan = self._generate_mitigation_plan(
                impact_assessments,
                all_impacted_reports,
                list(all_impacted_units)
            )

            result = {
                'use_case_id': use_case_id,
                'agent_name': self.agent_name,
                'timestamp': datetime.now().isoformat(),
                'impact_assessments': impact_assessments,
                'lineage_analysis': lineage_analysis,
                'summary': {
                    'tables_analyzed': len(source_tables),
                    'total_impacted_reports': len(all_impacted_reports),
                    'impacted_business_units': list(all_impacted_units),
                    'overall_risk_score': overall_risk['score'],
                    'overall_risk_level': overall_risk['level']
                },
                'mitigation_plan': mitigation_plan,
                'recommendations': self._generate_recommendations(
                    impact_assessments,
                    overall_risk
                )
            }

            self.log_execution(use_case_id, "COMPLETED", output_data=result)
            return result

        except Exception as e:
            self.logger.error(f"Impact analysis failed: {e}")
            self.log_execution(use_case_id, "FAILED", error_message=str(e))
            raise

    def _analyze_lineage_impacts(
        self,
        source_tables: List[Dict]
    ) -> Dict[str, Any]:
        """Analyze lineage-based impacts."""
        lineage_results = []

        for table in source_tables:
            table_id = table.get('source_table_id', f"TBL_{table.get('table_name', 'unknown')}")

            # Trace lineage
            lineage = self.query_layer.trace_lineage(
                node_id=table_id,
                direction=TraversalDirection.DOWNSTREAM
            )

            lineage_results.append({
                'source_table': table.get('table_name'),
                'lineage': lineage.to_dict(),
                'has_gaps': not lineage.is_complete,
                'gap_count': len(lineage.gaps)
            })

        return {
            'lineage_chains': lineage_results,
            'total_gaps': sum(l['gap_count'] for l in lineage_results),
            'completeness_percentage': sum(
                1 for l in lineage_results if not l['has_gaps']
            ) / len(lineage_results) * 100 if lineage_results else 0
        }

    def _calculate_overall_risk(
        self,
        assessments: List[Dict]
    ) -> Dict[str, Any]:
        """Calculate overall risk from all assessments."""
        if not assessments:
            return {'score': 0, 'level': 'INFO'}

        # Average risk score
        avg_score = sum(
            a['assessment']['risk_score'] for a in assessments
        ) / len(assessments)

        # Determine level
        if avg_score >= 70:
            level = 'CRITICAL'
        elif avg_score >= 50:
            level = 'HIGH'
        elif avg_score >= 30:
            level = 'MEDIUM'
        elif avg_score >= 10:
            level = 'LOW'
        else:
            level = 'INFO'

        return {
            'score': avg_score,
            'level': level,
            'contributing_factors': [
                a['table'] for a in assessments
                if a['assessment']['risk_score'] >= 50
            ]
        }

    def _generate_mitigation_plan(
        self,
        assessments: List[Dict],
        impacted_reports: List[Dict],
        impacted_units: List[str]
    ) -> Dict[str, Any]:
        """Generate a mitigation plan."""
        plan = {
            'pre_implementation': [],
            'during_implementation': [],
            'post_implementation': [],
            'communication_plan': []
        }

        # Pre-implementation
        if impacted_reports:
            plan['pre_implementation'].append(
                f"Notify owners of {len(impacted_reports)} impacted reports"
            )
            plan['pre_implementation'].append(
                "Schedule change during off-peak hours"
            )
            plan['pre_implementation'].append(
                "Create backup of affected tables"
            )

        if impacted_units:
            plan['pre_implementation'].append(
                f"Coordinate with business units: {', '.join(impacted_units)}"
            )

        # During implementation
        plan['during_implementation'] = [
            "Monitor data pipeline execution",
            "Validate row counts at each layer",
            "Check for data quality failures",
            "Have rollback scripts ready"
        ]

        # Post-implementation
        plan['post_implementation'] = [
            "Run reconciliation tests",
            "Validate downstream reports",
            "Monitor for anomalies in next 24-48 hours",
            "Update data catalog and lineage documentation"
        ]

        # Communication plan
        plan['communication_plan'] = [
            {
                'audience': 'Report Owners',
                'timing': '1 week before',
                'message': 'Upcoming changes that may affect your reports'
            },
            {
                'audience': 'Business Users',
                'timing': '3 days before',
                'message': 'Scheduled maintenance window notification'
            },
            {
                'audience': 'Data Stewards',
                'timing': 'Day of',
                'message': 'Change implementation in progress'
            },
            {
                'audience': 'All Stakeholders',
                'timing': 'Post-implementation',
                'message': 'Change completed successfully / issues encountered'
            }
        ]

        return plan

    def _generate_recommendations(
        self,
        assessments: List[Dict],
        overall_risk: Dict
    ) -> List[str]:
        """Generate recommendations based on impact analysis."""
        recommendations = []

        if overall_risk['level'] in ['CRITICAL', 'HIGH']:
            recommendations.append(
                "Consider implementing changes in phases to reduce risk"
            )
            recommendations.append(
                "Ensure executive sponsor approval before proceeding"
            )

        # Check for lineage gaps
        for assessment in assessments:
            if assessment['traversal_stats'].get('total_hops', 0) > 3:
                recommendations.append(
                    f"Table {assessment['table']} has deep downstream dependencies - "
                    "consider impact on all layers"
                )

        recommendations.extend([
            "Document all changes in the data catalog",
            "Update lineage metadata after implementation",
            "Schedule post-implementation review meeting"
        ])

        return recommendations
