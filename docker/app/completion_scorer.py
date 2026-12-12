"""
NiData Completion Scoring Engine
Calculates completion percentage and generates gatekeeper summaries.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
from enum import Enum
import json
import uuid


class RiskLevel(Enum):
    """Risk assessment levels"""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass
class SectionScore:
    """Score for a single section"""
    section_name: str
    display_name: str
    weight: float
    completion_percentage: float
    weighted_contribution: float
    fields_completed: int
    fields_total: int
    missing_fields: List[str]
    status: str  # COMPLETE, PARTIAL, EMPTY


@dataclass
class GatekeeperSummary:
    """Complete gatekeeper summary for a use case"""
    score_id: str
    use_case_id: Optional[str]
    calculation_timestamp: datetime

    # Overall metrics
    overall_percentage: float
    weighted_score: float
    gate_status: str
    submission_eligible: bool

    # Gate tracking
    mandatory_gates_passed: int
    mandatory_gates_total: int
    gates_detail: List[Dict]

    # Section breakdown
    sections_complete: int
    sections_total: int
    section_scores: Dict[str, SectionScore]

    # Impact analysis
    impacted_units: List[str]
    required_transformations: List[str]
    governance_standards: List[str]

    # Recommendations
    recommendation: str
    recommendation_details: Dict
    risk_assessment: RiskLevel
    estimated_effort_hours: float

    # Progress tracking
    progress_trend: str  # IMPROVING, STABLE, DECLINING


class CompletionScorer:
    """
    Calculates completion scores and generates gatekeeper summaries.
    """

    # Section weights (must sum to 1.0)
    SECTION_WEIGHTS = {
        'basic_info': {
            'display_name': 'Basic Information',
            'weight': 0.15,
            'required_fields': [
                'use_case_name', 'business_domain_code', 'priority',
                'use_case_type', 'description', 'business_justification',
                'business_owner', 'technical_owner', 'expected_go_live_date'
            ],
            'effort_multiplier': 1.0
        },
        'source_systems': {
            'display_name': 'Source Systems',
            'weight': 0.15,
            'min_items': 1,
            'required_item_fields': ['system_name', 'system_type', 'connection_type'],
            'optional_item_fields': ['host_server', 'database_name', 'tables'],
            'effort_multiplier': 2.0
        },
        'functional_requirements': {
            'display_name': 'Functional Requirements',
            'weight': 0.10,
            'min_items': 1,
            'required_item_fields': ['title', 'description'],
            'optional_item_fields': ['priority', 'acceptance_criteria'],
            'effort_multiplier': 1.5
        },
        'data_quality_rules': {
            'display_name': 'Data Quality Rules',
            'weight': 0.10,
            'min_items': 1,
            'required_item_fields': ['rule_name', 'rule_type', 'rule_logic'],
            'optional_item_fields': ['severity', 'action', 'field_name'],
            'effort_multiplier': 1.5
        },
        'technical_requirements': {
            'display_name': 'Technical Requirements',
            'weight': 0.10,
            'required_fields': ['ingestion_frequency'],
            'optional_fields': [
                'data_format', 'estimated_volume_gb', 'requires_encryption',
                'requires_masking', 'requires_compression', 'technical_notes'
            ],
            'effort_multiplier': 1.0
        },
        'transformations': {
            'display_name': 'Transformation Rules',
            'weight': 0.10,
            'min_items': 0,  # Optional section
            'required_item_fields': ['name', 'type', 'logic'],
            'optional_item_fields': ['source_fields', 'target_field'],
            'effort_multiplier': 2.5
        },
        'dimensional_model': {
            'display_name': 'Dimensional Model',
            'weight': 0.10,
            'required_fields': ['target_table', 'table_type'],
            'optional_fields': ['grain', 'partition_key', 'scd_type', 'clustering_keys'],
            'effort_multiplier': 2.0
        },
        'performance_sla': {
            'display_name': 'Performance & SLA',
            'weight': 0.10,
            'required_fields': ['max_latency_minutes', 'sla_availability'],
            'optional_fields': ['expected_throughput', 'retention_days', 'recovery_time_hours'],
            'effort_multiplier': 1.0
        },
        'stakeholders': {
            'display_name': 'Stakeholders',
            'weight': 0.10,
            'min_items': 1,
            'required_item_fields': ['name', 'email'],
            'optional_item_fields': ['role', 'is_approver'],
            'effort_multiplier': 0.5
        }
    }

    # Complexity factors
    COMPLEXITY_FACTORS = {
        'source_system_count': {
            'ranges': [(1, 1.0), (3, 1.5), (5, 2.0), (float('inf'), 3.0)],
            'description': 'Number of source systems'
        },
        'transformation_count': {
            'ranges': [(0, 1.0), (5, 1.5), (10, 2.0), (float('inf'), 2.5)],
            'description': 'Number of transformations'
        },
        'dq_rule_count': {
            'ranges': [(1, 1.0), (5, 1.2), (10, 1.5), (float('inf'), 2.0)],
            'description': 'Number of DQ rules'
        },
        'real_time_required': {
            'value': 1.5,
            'condition': lambda d: d.get('ingestion_frequency') == 'Real-time',
            'description': 'Real-time ingestion requirement'
        }
    }

    # Base effort hours per section
    BASE_EFFORT_HOURS = {
        'basic_info': 2,
        'source_systems': 8,  # Per source system
        'functional_requirements': 2,  # Per requirement
        'data_quality_rules': 4,  # Per rule
        'technical_requirements': 4,
        'transformations': 6,  # Per transformation
        'dimensional_model': 16,
        'performance_sla': 4,
        'stakeholders': 1
    }

    def __init__(self, config: Optional[Dict] = None):
        """Initialize the scorer."""
        self.config = config or {}
        self.score_id = str(uuid.uuid4())

    def calculate_score(self, use_case_data: Dict[str, Any]) -> GatekeeperSummary:
        """
        Calculate complete gatekeeper summary for a use case.

        Args:
            use_case_data: Dictionary containing all use case form data

        Returns:
            GatekeeperSummary with all metrics and recommendations
        """
        calculation_time = datetime.now()

        # Calculate section scores
        section_scores = {}
        total_weighted = 0.0

        for section_key, section_config in self.SECTION_WEIGHTS.items():
            section_data = self._get_section_data(use_case_data, section_key)
            score = self._calculate_section_score(
                section_key, section_config, section_data
            )
            section_scores[section_key] = score
            total_weighted += score.weighted_contribution

        # Count complete sections
        sections_complete = sum(
            1 for s in section_scores.values()
            if s.status == 'COMPLETE'
        )

        # Validate mandatory gates
        gates_detail = self._check_gates(use_case_data)
        gates_passed = sum(1 for g in gates_detail if g['passed'])
        gates_total = len(gates_detail)

        # Determine gate status
        all_gates_passed = gates_passed == gates_total

        if all_gates_passed and total_weighted >= 80:
            gate_status = 'PASSED'
            submission_eligible = True
        elif all_gates_passed and total_weighted >= 60:
            gate_status = 'PENDING_REVIEW'
            submission_eligible = False
        else:
            gate_status = 'BLOCKED'
            submission_eligible = False

        # Extract impact analysis
        impacted_units = self._extract_impacted_units(use_case_data)
        required_transforms = self._extract_transformations(use_case_data)
        governance = self._determine_governance_standards(use_case_data)

        # Calculate risk and effort
        risk = self._assess_risk(use_case_data, total_weighted, gates_passed, gates_total)
        effort = self._estimate_effort(use_case_data, section_scores)

        # Generate recommendations
        recommendation, details = self._generate_recommendations(
            total_weighted, section_scores, gates_detail, gate_status
        )

        # Determine progress trend (would compare to historical data)
        trend = self._calculate_trend(use_case_data.get('use_case_id'))

        return GatekeeperSummary(
            score_id=self.score_id,
            use_case_id=use_case_data.get('use_case_id'),
            calculation_timestamp=calculation_time,
            overall_percentage=round(total_weighted, 2),
            weighted_score=round(total_weighted, 2),
            gate_status=gate_status,
            submission_eligible=submission_eligible,
            mandatory_gates_passed=gates_passed,
            mandatory_gates_total=gates_total,
            gates_detail=gates_detail,
            sections_complete=sections_complete,
            sections_total=len(self.SECTION_WEIGHTS),
            section_scores=section_scores,
            impacted_units=impacted_units,
            required_transformations=required_transforms,
            governance_standards=governance,
            recommendation=recommendation,
            recommendation_details=details,
            risk_assessment=risk,
            estimated_effort_hours=effort,
            progress_trend=trend
        )

    def _get_section_data(self, use_case_data: Dict, section_key: str) -> Any:
        """Extract section data from use case data."""
        # List-type sections stored under their key
        list_sections = [
            'source_systems', 'functional_requirements',
            'data_quality_rules', 'transformations', 'stakeholders'
        ]

        if section_key in list_sections:
            return use_case_data.get(section_key, [])
        else:
            # For dict-type sections, return the whole data (fields at root)
            return use_case_data

    def _calculate_section_score(
        self,
        section_key: str,
        config: Dict,
        data: Any
    ) -> SectionScore:
        """Calculate score for a single section."""
        display_name = config['display_name']
        weight = config['weight']

        # List-type sections (multiple items)
        if 'min_items' in config:
            return self._score_list_section(section_key, config, data)

        # Dict-type sections (single set of fields)
        required_fields = config.get('required_fields', [])
        optional_fields = config.get('optional_fields', [])
        all_fields = required_fields + optional_fields

        fields_completed = 0
        missing_fields = []

        for field in required_fields:
            value = data.get(field) if isinstance(data, dict) else None
            if value:
                fields_completed += 1
            else:
                missing_fields.append(field)

        # Optional fields contribute but aren't required
        for field in optional_fields:
            value = data.get(field) if isinstance(data, dict) else None
            if value:
                fields_completed += 0.5  # Half credit for optional fields

        # Calculate completion percentage
        total_fields = len(required_fields) + (len(optional_fields) * 0.5)
        completion_pct = (fields_completed / total_fields * 100) if total_fields > 0 else 0

        # Determine status
        if completion_pct >= 100:
            status = 'COMPLETE'
        elif completion_pct > 0:
            status = 'PARTIAL'
        else:
            status = 'EMPTY'

        return SectionScore(
            section_name=section_key,
            display_name=display_name,
            weight=weight,
            completion_percentage=round(min(completion_pct, 100), 2),
            weighted_contribution=round(min(completion_pct, 100) * weight, 2),
            fields_completed=int(fields_completed),
            fields_total=len(required_fields),
            missing_fields=missing_fields,
            status=status
        )

    def _score_list_section(
        self,
        section_key: str,
        config: Dict,
        items: List[Dict]
    ) -> SectionScore:
        """Calculate score for a list-type section."""
        display_name = config['display_name']
        weight = config['weight']
        min_items = config.get('min_items', 1)
        required_fields = config.get('required_item_fields', [])

        if not items:
            # Empty section
            if min_items == 0:
                # Optional section with no items is still complete
                return SectionScore(
                    section_name=section_key,
                    display_name=display_name,
                    weight=weight,
                    completion_percentage=100.0,
                    weighted_contribution=weight * 100,
                    fields_completed=0,
                    fields_total=0,
                    missing_fields=[],
                    status='COMPLETE'
                )
            else:
                return SectionScore(
                    section_name=section_key,
                    display_name=display_name,
                    weight=weight,
                    completion_percentage=0.0,
                    weighted_contribution=0.0,
                    fields_completed=0,
                    fields_total=min_items,
                    missing_fields=[f'At least {min_items} item(s) required'],
                    status='EMPTY'
                )

        # Calculate completion across all items
        total_fields = len(required_fields) * len(items)
        fields_completed = 0
        missing_fields = []

        for i, item in enumerate(items):
            for field in required_fields:
                if item.get(field):
                    fields_completed += 1
                else:
                    missing_fields.append(f'{field} (item {i+1})')

        # Check minimum items
        item_completion = len(items) / min_items if min_items > 0 else 1

        # Field completion
        field_completion = (fields_completed / total_fields) if total_fields > 0 else 1

        # Combined completion
        completion_pct = min(item_completion, 1) * field_completion * 100

        # Determine status
        if completion_pct >= 100 and len(items) >= min_items:
            status = 'COMPLETE'
        elif len(items) > 0:
            status = 'PARTIAL'
        else:
            status = 'EMPTY'

        return SectionScore(
            section_name=section_key,
            display_name=display_name,
            weight=weight,
            completion_percentage=round(min(completion_pct, 100), 2),
            weighted_contribution=round(min(completion_pct, 100) * weight, 2),
            fields_completed=fields_completed,
            fields_total=total_fields,
            missing_fields=missing_fields[:5],  # Limit to first 5
            status=status
        )

    def _check_gates(self, use_case_data: Dict) -> List[Dict]:
        """Check all mandatory gates."""
        gates = []

        # Gate 1: Primary Keys
        source_systems = use_case_data.get('source_systems', [])
        has_sources = len(source_systems) > 0

        # Check if any source has PK defined (simplified check)
        pk_defined = any(
            s.get('key_columns') or s.get('primary_keys') or
            any(t.get('key_columns') for t in s.get('tables', []))
            for s in source_systems
        )

        gates.append({
            'gate_code': 'PK_DEFINED',
            'gate_name': 'Primary Keys Defined',
            'passed': not has_sources or pk_defined,
            'severity': 'CRITICAL',
            'message': 'All source tables must have primary keys defined' if has_sources and not pk_defined else 'Primary keys validated'
        })

        # Gate 2: DQ Rules Exist
        dq_rules = use_case_data.get('data_quality_rules', [])
        gates.append({
            'gate_code': 'DQ_RULES_EXIST',
            'gate_name': 'Data Quality Rules',
            'passed': len(dq_rules) > 0,
            'severity': 'CRITICAL',
            'message': 'At least one data quality rule required' if not dq_rules else f'{len(dq_rules)} DQ rule(s) defined'
        })

        # Gate 3: Owners Identified
        has_business_owner = bool(use_case_data.get('business_owner'))
        has_technical_owner = bool(use_case_data.get('technical_owner'))
        gates.append({
            'gate_code': 'OWNERS_IDENTIFIED',
            'gate_name': 'Owners Identified',
            'passed': has_business_owner and has_technical_owner,
            'severity': 'CRITICAL',
            'message': 'Business and technical owners must be identified' if not (has_business_owner and has_technical_owner) else 'Owners identified'
        })

        # Gate 4: Approver Assigned
        stakeholders = use_case_data.get('stakeholders', [])
        has_approver = any(s.get('is_approver') for s in stakeholders)
        gates.append({
            'gate_code': 'APPROVER_ASSIGNED',
            'gate_name': 'Approver Assigned',
            'passed': has_approver,
            'severity': 'CRITICAL',
            'message': 'At least one approver must be assigned' if not has_approver else 'Approver assigned'
        })

        # Gate 5: Source Systems Defined
        gates.append({
            'gate_code': 'SOURCES_DEFINED',
            'gate_name': 'Source Systems Defined',
            'passed': has_sources,
            'severity': 'CRITICAL',
            'message': 'At least one source system required' if not has_sources else f'{len(source_systems)} source system(s) defined'
        })

        return gates

    def _extract_impacted_units(self, use_case_data: Dict) -> List[str]:
        """Extract impacted business units."""
        units = []

        # From domain
        domain = use_case_data.get('business_domain')
        if domain:
            units.append(domain)

        # From implementations
        for impl in use_case_data.get('implementations', []):
            unit = impl.get('business_unit')
            if unit and unit not in units:
                units.append(unit)

        # From stakeholders
        for stakeholder in use_case_data.get('stakeholders', []):
            dept = stakeholder.get('department')
            if dept and dept not in units:
                units.append(dept)

        return units if units else ['Enterprise']

    def _extract_transformations(self, use_case_data: Dict) -> List[str]:
        """Extract required transformations."""
        transforms = use_case_data.get('transformations', [])
        return [t.get('name', f"Transform {i+1}") for i, t in enumerate(transforms)]

    def _determine_governance_standards(self, use_case_data: Dict) -> List[str]:
        """Determine applicable governance standards."""
        standards = []

        if use_case_data.get('requires_encryption'):
            standards.append('Data Encryption Required')

        if use_case_data.get('requires_masking'):
            standards.append('PII Data Masking Required')

        domain = use_case_data.get('business_domain_code', '').upper()
        if domain in ['FINANCE', 'CREDIT_RISK', 'COMPLIANCE', 'TREASURY']:
            standards.append('Financial Data Governance')
            standards.append('SOX Compliance')

        if domain in ['RETAIL_BANKING', 'WEALTH_MGMT']:
            standards.append('Customer Data Protection')

        priority = use_case_data.get('priority', '').upper()
        if priority == 'CRITICAL':
            standards.append('Critical Data SLA')

        if not standards:
            standards.append('Standard Data Quality Guidelines')

        return standards

    def _assess_risk(
        self,
        use_case_data: Dict,
        score: float,
        gates_passed: int,
        gates_total: int
    ) -> RiskLevel:
        """Assess risk level based on completion and complexity."""
        # Factor 1: Completion score
        if score < 50:
            score_risk = 3
        elif score < 75:
            score_risk = 2
        elif score < 90:
            score_risk = 1
        else:
            score_risk = 0

        # Factor 2: Gate failures
        gate_failures = gates_total - gates_passed
        gate_risk = gate_failures * 2

        # Factor 3: Complexity
        source_count = len(use_case_data.get('source_systems', []))
        transform_count = len(use_case_data.get('transformations', []))
        complexity_risk = (source_count // 3) + (transform_count // 5)

        # Factor 4: Real-time requirement
        rt_risk = 1 if use_case_data.get('ingestion_frequency') == 'Real-time' else 0

        # Total risk score
        total_risk = score_risk + gate_risk + complexity_risk + rt_risk

        if total_risk >= 6:
            return RiskLevel.CRITICAL
        elif total_risk >= 4:
            return RiskLevel.HIGH
        elif total_risk >= 2:
            return RiskLevel.MEDIUM
        else:
            return RiskLevel.LOW

    def _estimate_effort(
        self,
        use_case_data: Dict,
        section_scores: Dict[str, SectionScore]
    ) -> float:
        """Estimate implementation effort in hours."""
        total_hours = 0.0

        # Base hours per section
        for section_key, config in self.SECTION_WEIGHTS.items():
            base = self.BASE_EFFORT_HOURS.get(section_key, 0)
            multiplier = config.get('effort_multiplier', 1.0)

            # Multiply by item count for list sections
            if section_key in ['source_systems', 'transformations', 'data_quality_rules']:
                items = use_case_data.get(section_key, [])
                item_count = max(len(items), 1)
                total_hours += base * multiplier * item_count
            else:
                total_hours += base * multiplier

        # Apply complexity multipliers
        source_count = len(use_case_data.get('source_systems', []))
        if source_count > 3:
            total_hours *= 1.5
        if source_count > 5:
            total_hours *= 1.5

        # Real-time multiplier
        if use_case_data.get('ingestion_frequency') == 'Real-time':
            total_hours *= 1.5

        return round(total_hours, 1)

    def _generate_recommendations(
        self,
        score: float,
        sections: Dict[str, SectionScore],
        gates: List[Dict],
        status: str
    ) -> Tuple[str, Dict]:
        """Generate recommendations and details."""
        recommendations = []
        details = {
            'priority_actions': [],
            'suggestions': [],
            'next_steps': []
        }

        if status == 'PASSED':
            return (
                f"Ready for submission! Use case is {score:.0f}% complete with all gates passed.",
                {
                    'priority_actions': [],
                    'suggestions': ['Review and submit for approval'],
                    'next_steps': ['Submit to agentic engineering flow']
                }
            )

        # Failed gates are priority
        failed_gates = [g for g in gates if not g['passed']]
        if failed_gates:
            for gate in failed_gates:
                details['priority_actions'].append({
                    'action': f"Fix: {gate['gate_name']}",
                    'reason': gate['message'],
                    'severity': gate['severity']
                })
            recommendations.append(
                f"BLOCKED: {len(failed_gates)} mandatory gate(s) not passed"
            )

        # Incomplete sections
        incomplete = [
            (k, v) for k, v in sections.items()
            if v.status != 'COMPLETE'
        ]

        if incomplete:
            incomplete.sort(key=lambda x: x[1].completion_percentage)
            lowest = incomplete[0]

            recommendations.append(
                f"Lowest: '{lowest[1].display_name}' at {lowest[1].completion_percentage:.0f}%"
            )

            for section_key, section in incomplete[:3]:
                if section.missing_fields:
                    details['suggestions'].append({
                        'section': section.display_name,
                        'missing': section.missing_fields[:3],
                        'completion': section.completion_percentage
                    })

        # Next steps based on status
        if status == 'PENDING_REVIEW':
            details['next_steps'] = [
                'Complete remaining fields to reach 80% threshold',
                'Submit for preliminary review'
            ]
        else:
            details['next_steps'] = [
                'Address all mandatory gate failures',
                'Complete critical sections',
                'Re-validate before submission'
            ]

        return ' | '.join(recommendations), details

    def _calculate_trend(self, use_case_id: Optional[str]) -> str:
        """Calculate progress trend (placeholder - would compare to historical)."""
        # In a real implementation, this would query historical scores
        # For now, return STABLE
        return 'STABLE'

    def to_dict(self, summary: GatekeeperSummary) -> Dict:
        """Convert GatekeeperSummary to dictionary for JSON serialization."""
        return {
            'score_id': summary.score_id,
            'use_case_id': summary.use_case_id,
            'calculation_timestamp': summary.calculation_timestamp.isoformat(),
            'overall_percentage': summary.overall_percentage,
            'weighted_score': summary.weighted_score,
            'gate_status': summary.gate_status,
            'submission_eligible': summary.submission_eligible,
            'mandatory_gates_passed': summary.mandatory_gates_passed,
            'mandatory_gates_total': summary.mandatory_gates_total,
            'gates_detail': summary.gates_detail,
            'sections_complete': summary.sections_complete,
            'sections_total': summary.sections_total,
            'section_scores': {
                k: {
                    'section_name': v.section_name,
                    'display_name': v.display_name,
                    'weight': v.weight,
                    'completion_percentage': v.completion_percentage,
                    'weighted_contribution': v.weighted_contribution,
                    'fields_completed': v.fields_completed,
                    'fields_total': v.fields_total,
                    'missing_fields': v.missing_fields,
                    'status': v.status
                }
                for k, v in summary.section_scores.items()
            },
            'impacted_units': summary.impacted_units,
            'required_transformations': summary.required_transformations,
            'governance_standards': summary.governance_standards,
            'recommendation': summary.recommendation,
            'recommendation_details': summary.recommendation_details,
            'risk_assessment': summary.risk_assessment.value,
            'estimated_effort_hours': summary.estimated_effort_hours,
            'progress_trend': summary.progress_trend
        }


# Convenience function
def calculate_completion(use_case_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Calculate completion score for use case data.

    Args:
        use_case_data: Dictionary containing all form data

    Returns:
        Dictionary with gatekeeper summary
    """
    scorer = CompletionScorer()
    summary = scorer.calculate_score(use_case_data)
    return scorer.to_dict(summary)
