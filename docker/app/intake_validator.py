"""
NiData Intake Validator Module
Validates use case intake forms against mandatory requirements.
Enforces PK/FK rules at application level since Unity Catalog constraints are declarative only.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum
import json
import uuid


class ValidationSeverity(Enum):
    """Severity levels for validation messages"""
    CRITICAL = "CRITICAL"  # Blocks submission
    ERROR = "ERROR"        # Must be fixed but doesn't block
    WARNING = "WARNING"    # Should be reviewed
    INFO = "INFO"          # Informational only


class GateStatus(Enum):
    """Status of mandatory gates"""
    PASSED = "PASSED"
    BLOCKED = "BLOCKED"
    PENDING_REVIEW = "PENDING_REVIEW"


@dataclass
class ValidationResult:
    """Result of a single validation check"""
    passed: bool
    rule_code: str
    rule_name: str
    severity: ValidationSeverity
    message: str
    section: str = ""
    field: str = ""
    affected_items: List[str] = field(default_factory=list)
    is_mandatory_gate: bool = False


@dataclass
class SectionValidation:
    """Validation results for a single section"""
    section_name: str
    weight: float
    fields_total: int
    fields_completed: int
    fields_valid: int
    completion_percentage: float
    validation_percentage: float
    missing_fields: List[str]
    failed_validations: List[ValidationResult]
    is_complete: bool
    is_valid: bool


@dataclass
class GateResult:
    """Result of a mandatory gate check"""
    gate_code: str
    gate_name: str
    passed: bool
    failure_reason: Optional[str] = None
    affected_items: List[str] = field(default_factory=list)
    severity: ValidationSeverity = ValidationSeverity.CRITICAL


class IntakeValidator:
    """
    Validates use case intake forms against mandatory requirements.
    Enforces PK/FK rules at application level since Unity Catalog
    constraints are declarative only.
    """

    # Section configuration with weights and required fields
    SECTION_CONFIG = {
        'basic_info': {
            'name': 'Basic Information',
            'weight': 0.15,
            'required_fields': [
                'use_case_name', 'business_domain_code', 'priority',
                'use_case_type', 'description', 'business_justification',
                'business_owner', 'technical_owner'
            ],
            'field_validations': {
                'use_case_name': {'min_length': 10, 'max_length': 200},
                'description': {'min_length': 50},
                'business_justification': {'min_length': 50}
            }
        },
        'source_systems': {
            'name': 'Source Systems',
            'weight': 0.15,
            'required_fields': ['system_name', 'system_type', 'connection_type'],
            'min_items': 1,
            'mandatory_gates': ['primary_key_all_sources', 'foreign_key_documented']
        },
        'functional_requirements': {
            'name': 'Functional Requirements',
            'weight': 0.10,
            'required_fields': ['title', 'description', 'priority'],
            'min_items': 1
        },
        'data_quality_rules': {
            'name': 'Data Quality Rules',
            'weight': 0.10,
            'required_fields': ['rule_name', 'rule_type', 'rule_logic'],
            'min_items': 1,
            'mandatory_gates': ['dq_rule_per_source']
        },
        'technical_requirements': {
            'name': 'Technical Requirements',
            'weight': 0.10,
            'required_fields': ['ingestion_frequency', 'data_format'],
            'optional_fields': ['estimated_volume_gb', 'requires_encryption']
        },
        'transformations': {
            'name': 'Transformation Rules',
            'weight': 0.10,
            'required_fields': ['name', 'type', 'logic'],
            'min_items': 0  # Optional but recommended
        },
        'dimensional_model': {
            'name': 'Dimensional Model',
            'weight': 0.10,
            'required_fields': ['target_table', 'table_type', 'grain'],
            'optional_fields': ['partition_key', 'clustering_keys', 'scd_type']
        },
        'performance_sla': {
            'name': 'Performance & SLA',
            'weight': 0.10,
            'required_fields': ['max_latency_minutes', 'sla_availability'],
            'optional_fields': ['expected_throughput', 'retention_days']
        },
        'stakeholders': {
            'name': 'Stakeholders',
            'weight': 0.10,
            'required_fields': ['name', 'email', 'role'],
            'min_items': 1,
            'mandatory_gates': ['approver_assigned', 'owner_identified']
        }
    }

    # Mandatory gates that MUST pass for submission
    MANDATORY_GATES = {
        'primary_key_all_sources': {
            'name': 'Primary Key Required',
            'description': 'Every source table must have at least one Primary Key column defined',
            'severity': ValidationSeverity.CRITICAL
        },
        'foreign_key_documented': {
            'name': 'Foreign Keys Documented',
            'description': 'All foreign key relationships must be properly documented',
            'severity': ValidationSeverity.CRITICAL
        },
        'dq_rule_per_source': {
            'name': 'DQ Rules Per Source',
            'description': 'At least one data quality rule must be defined',
            'severity': ValidationSeverity.CRITICAL
        },
        'owner_identified': {
            'name': 'Owners Identified',
            'description': 'Business and technical owners must be identified',
            'severity': ValidationSeverity.CRITICAL
        },
        'approver_assigned': {
            'name': 'Approver Assigned',
            'description': 'At least one approver must be assigned',
            'severity': ValidationSeverity.CRITICAL
        }
    }

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize the validator with optional configuration override.

        Args:
            config: Optional configuration dictionary to override defaults
        """
        self.config = config or {}
        self.validation_run_id = str(uuid.uuid4())

    def validate(self, use_case_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Perform complete validation of use case data.

        Args:
            use_case_data: Dictionary containing all use case form data

        Returns:
            Dictionary with validation results, section scores, and gate status
        """
        validation_timestamp = datetime.now()

        # Validate each section
        section_results = {}
        all_validations = []

        for section_key, section_config in self.SECTION_CONFIG.items():
            section_data = self._get_section_data(use_case_data, section_key)
            section_result = self._validate_section(
                section_key, section_config, section_data
            )
            section_results[section_key] = section_result
            all_validations.extend(section_result.failed_validations)

        # Check mandatory gates
        gate_results = self._check_mandatory_gates(use_case_data)

        # Calculate overall score
        overall_score = self._calculate_overall_score(section_results)

        # Determine gate status
        gates_passed = sum(1 for g in gate_results if g.passed)
        gates_total = len(gate_results)
        all_gates_passed = gates_passed == gates_total

        if all_gates_passed and overall_score >= 80:
            gate_status = GateStatus.PASSED
        elif all_gates_passed:
            gate_status = GateStatus.PENDING_REVIEW
        else:
            gate_status = GateStatus.BLOCKED

        # Generate recommendation
        recommendation = self._generate_recommendation(
            overall_score, section_results, gate_results, gate_status
        )

        return {
            'validation_run_id': self.validation_run_id,
            'validation_timestamp': validation_timestamp.isoformat(),
            'overall_percentage': round(overall_score, 2),
            'gate_status': gate_status.value,
            'gates_passed': gates_passed,
            'gates_total': gates_total,
            'submission_eligible': gate_status == GateStatus.PASSED,
            'section_results': {
                k: self._section_to_dict(v) for k, v in section_results.items()
            },
            'gate_results': [self._gate_to_dict(g) for g in gate_results],
            'all_validations': [self._validation_to_dict(v) for v in all_validations],
            'recommendation': recommendation,
            'impacted_units': self._get_impacted_units(use_case_data),
            'required_transformations': self._get_required_transformations(use_case_data),
            'governance_standards': self._get_governance_standards(use_case_data)
        }

    def _get_section_data(self, use_case_data: Dict, section_key: str) -> Any:
        """Extract section data from use case data."""
        # Map section keys to data keys
        key_mapping = {
            'basic_info': use_case_data,  # Basic info is at root level
            'source_systems': use_case_data.get('source_systems', []),
            'functional_requirements': use_case_data.get('functional_requirements', []),
            'data_quality_rules': use_case_data.get('data_quality_rules', []),
            'technical_requirements': use_case_data,  # Technical at root
            'transformations': use_case_data.get('transformations', []),
            'dimensional_model': use_case_data,  # Dimensional at root
            'performance_sla': use_case_data,  # Performance at root
            'stakeholders': use_case_data.get('stakeholders', [])
        }
        return key_mapping.get(section_key, {})

    def _validate_section(
        self,
        section_key: str,
        section_config: Dict,
        section_data: Any
    ) -> SectionValidation:
        """Validate a single section."""
        required_fields = section_config.get('required_fields', [])
        field_validations = section_config.get('field_validations', {})
        min_items = section_config.get('min_items', 0)

        failed_validations = []
        missing_fields = []
        fields_completed = 0
        fields_valid = 0

        # Handle list-type sections (multiple items)
        if isinstance(section_data, list):
            if len(section_data) < min_items:
                failed_validations.append(ValidationResult(
                    passed=False,
                    rule_code=f'{section_key.upper()}_MIN_ITEMS',
                    rule_name=f'Minimum {section_config["name"]} Items',
                    severity=ValidationSeverity.ERROR,
                    message=f'At least {min_items} {section_config["name"].lower()} must be defined. Currently: {len(section_data)}',
                    section=section_key,
                    is_mandatory_gate=False
                ))

            # Validate each item in the list
            for i, item in enumerate(section_data):
                for field in required_fields:
                    if field in item and item[field]:
                        fields_completed += 1
                        # Check field-specific validations
                        if field in field_validations:
                            validation_result = self._validate_field(
                                section_key, field, item[field], field_validations[field]
                            )
                            if validation_result.passed:
                                fields_valid += 1
                            else:
                                failed_validations.append(validation_result)
                        else:
                            fields_valid += 1
                    else:
                        missing_fields.append(f'{field} (item {i+1})')

            total_fields = len(required_fields) * max(len(section_data), 1)

        else:
            # Handle dict-type sections (single set of fields)
            for field in required_fields:
                value = section_data.get(field) if isinstance(section_data, dict) else None
                if value:
                    fields_completed += 1
                    # Check field-specific validations
                    if field in field_validations:
                        validation_result = self._validate_field(
                            section_key, field, value, field_validations[field]
                        )
                        if validation_result.passed:
                            fields_valid += 1
                        else:
                            failed_validations.append(validation_result)
                    else:
                        fields_valid += 1
                else:
                    missing_fields.append(field)

            total_fields = len(required_fields)

        # Calculate percentages
        completion_pct = (fields_completed / total_fields * 100) if total_fields > 0 else 0
        validation_pct = (fields_valid / fields_completed * 100) if fields_completed > 0 else 0

        return SectionValidation(
            section_name=section_config['name'],
            weight=section_config['weight'],
            fields_total=total_fields,
            fields_completed=fields_completed,
            fields_valid=fields_valid,
            completion_percentage=round(completion_pct, 2),
            validation_percentage=round(validation_pct, 2),
            missing_fields=missing_fields,
            failed_validations=failed_validations,
            is_complete=completion_pct >= 100,
            is_valid=len(failed_validations) == 0 and completion_pct >= 100
        )

    def _validate_field(
        self,
        section: str,
        field: str,
        value: Any,
        rules: Dict
    ) -> ValidationResult:
        """Validate a single field against its rules."""
        if 'min_length' in rules and isinstance(value, str):
            if len(value) < rules['min_length']:
                return ValidationResult(
                    passed=False,
                    rule_code=f'{section.upper()}_{field.upper()}_MIN_LEN',
                    rule_name=f'{field.replace("_", " ").title()} Minimum Length',
                    severity=ValidationSeverity.ERROR,
                    message=f'{field.replace("_", " ").title()} must be at least {rules["min_length"]} characters. Current: {len(value)}',
                    section=section,
                    field=field
                )

        if 'max_length' in rules and isinstance(value, str):
            if len(value) > rules['max_length']:
                return ValidationResult(
                    passed=False,
                    rule_code=f'{section.upper()}_{field.upper()}_MAX_LEN',
                    rule_name=f'{field.replace("_", " ").title()} Maximum Length',
                    severity=ValidationSeverity.WARNING,
                    message=f'{field.replace("_", " ").title()} should not exceed {rules["max_length"]} characters. Current: {len(value)}',
                    section=section,
                    field=field
                )

        return ValidationResult(
            passed=True,
            rule_code=f'{section.upper()}_{field.upper()}_VALID',
            rule_name=f'{field.replace("_", " ").title()} Valid',
            severity=ValidationSeverity.INFO,
            message='Field validation passed',
            section=section,
            field=field
        )

    def _check_mandatory_gates(self, use_case_data: Dict) -> List[GateResult]:
        """Check all mandatory gates."""
        results = []

        # Gate 1: Primary Key Required for all source tables
        results.append(self._check_pk_gate(use_case_data))

        # Gate 2: Foreign Keys Documented
        results.append(self._check_fk_gate(use_case_data))

        # Gate 3: DQ Rules Exist
        results.append(self._check_dq_gate(use_case_data))

        # Gate 4: Owners Identified
        results.append(self._check_owner_gate(use_case_data))

        # Gate 5: Approver Assigned
        results.append(self._check_approver_gate(use_case_data))

        return results

    def _check_pk_gate(self, use_case_data: Dict) -> GateResult:
        """
        Check that every source table has at least one Primary Key defined.
        This is MANDATORY for submission.
        """
        gate_info = self.MANDATORY_GATES['primary_key_all_sources']
        source_systems = use_case_data.get('source_systems', [])

        if not source_systems:
            return GateResult(
                gate_code='primary_key_all_sources',
                gate_name=gate_info['name'],
                passed=False,
                failure_reason='No source systems defined',
                severity=gate_info['severity']
            )

        tables_without_pk = []

        for system in source_systems:
            tables = system.get('tables', [])
            for table in tables:
                columns = table.get('columns', [])
                pk_columns = [c for c in columns if c.get('is_primary_key', False)]

                if not pk_columns:
                    tables_without_pk.append(
                        f"{system.get('system_name', 'Unknown')}.{table.get('table_name', 'Unknown')}"
                    )

            # Also check if source system itself has key_columns defined (alternative structure)
            if system.get('key_columns'):
                continue  # Has key columns defined

            # Check for legacy structure where PK is at system level
            if not tables and not system.get('primary_key_columns'):
                # Source system defined but no table details - require explicit PK definition
                if not system.get('key_columns') and not system.get('primary_keys'):
                    tables_without_pk.append(f"{system.get('system_name', 'Unknown')} (no PK defined)")

        if tables_without_pk:
            return GateResult(
                gate_code='primary_key_all_sources',
                gate_name=gate_info['name'],
                passed=False,
                failure_reason=f'{len(tables_without_pk)} source table(s) missing Primary Key definition',
                affected_items=tables_without_pk,
                severity=gate_info['severity']
            )

        return GateResult(
            gate_code='primary_key_all_sources',
            gate_name=gate_info['name'],
            passed=True,
            severity=gate_info['severity']
        )

    def _check_fk_gate(self, use_case_data: Dict) -> GateResult:
        """Check that foreign key relationships are documented."""
        gate_info = self.MANDATORY_GATES['foreign_key_documented']
        source_systems = use_case_data.get('source_systems', [])

        undocumented_fks = []

        for system in source_systems:
            tables = system.get('tables', [])
            for table in tables:
                columns = table.get('columns', [])
                for column in columns:
                    if column.get('is_foreign_key', False):
                        # FK marked but not documented
                        if not column.get('references_table') or not column.get('references_column'):
                            undocumented_fks.append(
                                f"{table.get('table_name', 'Unknown')}.{column.get('column_name', 'Unknown')}"
                            )

        if undocumented_fks:
            return GateResult(
                gate_code='foreign_key_documented',
                gate_name=gate_info['name'],
                passed=False,
                failure_reason=f'{len(undocumented_fks)} foreign key(s) not fully documented',
                affected_items=undocumented_fks,
                severity=gate_info['severity']
            )

        return GateResult(
            gate_code='foreign_key_documented',
            gate_name=gate_info['name'],
            passed=True,
            severity=gate_info['severity']
        )

    def _check_dq_gate(self, use_case_data: Dict) -> GateResult:
        """Check that at least one DQ rule is defined."""
        gate_info = self.MANDATORY_GATES['dq_rule_per_source']
        dq_rules = use_case_data.get('data_quality_rules', [])

        if not dq_rules:
            return GateResult(
                gate_code='dq_rule_per_source',
                gate_name=gate_info['name'],
                passed=False,
                failure_reason='No data quality rules defined',
                severity=gate_info['severity']
            )

        return GateResult(
            gate_code='dq_rule_per_source',
            gate_name=gate_info['name'],
            passed=True,
            severity=gate_info['severity']
        )

    def _check_owner_gate(self, use_case_data: Dict) -> GateResult:
        """Check that business and technical owners are identified."""
        gate_info = self.MANDATORY_GATES['owner_identified']

        business_owner = use_case_data.get('business_owner')
        technical_owner = use_case_data.get('technical_owner')

        missing = []
        if not business_owner:
            missing.append('Business Owner')
        if not technical_owner:
            missing.append('Technical Owner')

        if missing:
            return GateResult(
                gate_code='owner_identified',
                gate_name=gate_info['name'],
                passed=False,
                failure_reason=f'Missing: {", ".join(missing)}',
                affected_items=missing,
                severity=gate_info['severity']
            )

        return GateResult(
            gate_code='owner_identified',
            gate_name=gate_info['name'],
            passed=True,
            severity=gate_info['severity']
        )

    def _check_approver_gate(self, use_case_data: Dict) -> GateResult:
        """Check that at least one approver is assigned."""
        gate_info = self.MANDATORY_GATES['approver_assigned']
        stakeholders = use_case_data.get('stakeholders', [])

        approvers = [s for s in stakeholders if s.get('is_approver', False)]

        if not approvers:
            return GateResult(
                gate_code='approver_assigned',
                gate_name=gate_info['name'],
                passed=False,
                failure_reason='No approver assigned',
                severity=gate_info['severity']
            )

        return GateResult(
            gate_code='approver_assigned',
            gate_name=gate_info['name'],
            passed=True,
            severity=gate_info['severity']
        )

    def _calculate_overall_score(self, section_results: Dict[str, SectionValidation]) -> float:
        """Calculate weighted overall score."""
        total_weighted = 0.0
        total_weight = 0.0

        for section_key, result in section_results.items():
            weighted_score = result.completion_percentage * result.weight
            total_weighted += weighted_score
            total_weight += result.weight

        return (total_weighted / total_weight) if total_weight > 0 else 0

    def _generate_recommendation(
        self,
        score: float,
        sections: Dict[str, SectionValidation],
        gates: List[GateResult],
        status: GateStatus
    ) -> str:
        """Generate actionable recommendation based on validation results."""
        if status == GateStatus.PASSED:
            return (
                f"Use Case is {score:.0f}% complete and ready for submission. "
                f"All mandatory gates passed."
            )

        recommendations = []

        # Failed gates take priority
        failed_gates = [g for g in gates if not g.passed]
        if failed_gates:
            gate_names = [g.gate_name for g in failed_gates]
            recommendations.append(
                f"BLOCKED: {len(failed_gates)} mandatory gate(s) not passed: {', '.join(gate_names)}"
            )

            # Add specific fix suggestions
            for gate in failed_gates:
                if gate.failure_reason:
                    recommendations.append(f"  - {gate.gate_name}: {gate.failure_reason}")

        # Find lowest completion sections
        incomplete_sections = [
            (k, v) for k, v in sections.items()
            if v.completion_percentage < 100
        ]

        if incomplete_sections:
            incomplete_sections.sort(key=lambda x: x[1].completion_percentage)
            lowest = incomplete_sections[0]
            recommendations.append(
                f"Lowest section: '{lowest[1].section_name}' at {lowest[1].completion_percentage:.0f}%"
            )
            if lowest[1].missing_fields:
                missing_preview = lowest[1].missing_fields[:3]
                recommendations.append(f"  Missing: {', '.join(missing_preview)}")

        return " | ".join(recommendations)

    def _get_impacted_units(self, use_case_data: Dict) -> List[str]:
        """Extract list of impacted business units."""
        units = []

        # From basic info
        domain = use_case_data.get('business_domain')
        if domain:
            units.append(domain)

        # From implementations (if defined)
        implementations = use_case_data.get('implementations', [])
        for impl in implementations:
            unit = impl.get('business_unit')
            if unit and unit not in units:
                units.append(unit)

        return units

    def _get_required_transformations(self, use_case_data: Dict) -> List[str]:
        """Extract list of required transformations."""
        transformations = use_case_data.get('transformations', [])
        return [t.get('name', 'Unnamed') for t in transformations]

    def _get_governance_standards(self, use_case_data: Dict) -> List[str]:
        """Determine applicable governance standards based on data classification."""
        standards = []

        # Check for PII/sensitive data indicators
        if use_case_data.get('requires_masking', False):
            standards.append('Data Masking Policy Required')

        if use_case_data.get('requires_encryption', False):
            standards.append('Encryption at Rest/Transit Required')

        # Add based on domain
        domain = use_case_data.get('business_domain_code', '')
        if domain in ['FINANCE', 'CREDIT_RISK', 'COMPLIANCE']:
            standards.append('Financial Data Governance Standards')

        if not standards:
            standards.append('Standard Data Quality Guidelines')

        return standards

    def _section_to_dict(self, section: SectionValidation) -> Dict:
        """Convert SectionValidation to dictionary."""
        return {
            'section_name': section.section_name,
            'weight': section.weight,
            'fields_total': section.fields_total,
            'fields_completed': section.fields_completed,
            'fields_valid': section.fields_valid,
            'completion_percentage': section.completion_percentage,
            'validation_percentage': section.validation_percentage,
            'missing_fields': section.missing_fields,
            'failed_validations': [
                self._validation_to_dict(v) for v in section.failed_validations
            ],
            'is_complete': section.is_complete,
            'is_valid': section.is_valid
        }

    def _gate_to_dict(self, gate: GateResult) -> Dict:
        """Convert GateResult to dictionary."""
        return {
            'gate_code': gate.gate_code,
            'gate_name': gate.gate_name,
            'passed': gate.passed,
            'failure_reason': gate.failure_reason,
            'affected_items': gate.affected_items,
            'severity': gate.severity.value
        }

    def _validation_to_dict(self, validation: ValidationResult) -> Dict:
        """Convert ValidationResult to dictionary."""
        return {
            'passed': validation.passed,
            'rule_code': validation.rule_code,
            'rule_name': validation.rule_name,
            'severity': validation.severity.value,
            'message': validation.message,
            'section': validation.section,
            'field': validation.field,
            'affected_items': validation.affected_items,
            'is_mandatory_gate': validation.is_mandatory_gate
        }


class PKFKValidator:
    """
    Specialized validator for Primary Key and Foreign Key requirements.
    Provides detailed validation for source table schema definitions.
    """

    def validate_source_table_pk(self, source_table: Dict) -> ValidationResult:
        """
        Validate that a source table has at least one PK column defined.

        Args:
            source_table: Dictionary with table definition including columns

        Returns:
            ValidationResult indicating pass/fail with details
        """
        table_name = source_table.get('table_name', 'Unknown')
        columns = source_table.get('columns', [])

        pk_columns = [c for c in columns if c.get('is_primary_key', False)]

        if not pk_columns:
            return ValidationResult(
                passed=False,
                rule_code='PK_REQUIRED',
                rule_name='Primary Key Required',
                severity=ValidationSeverity.CRITICAL,
                message=f"Source table '{table_name}' must have at least one Primary Key column defined.",
                section='source_systems',
                field='primary_key',
                affected_items=[table_name],
                is_mandatory_gate=True
            )

        return ValidationResult(
            passed=True,
            rule_code='PK_VALID',
            rule_name='Primary Key Valid',
            severity=ValidationSeverity.INFO,
            message=f"Primary key defined: {', '.join(c['column_name'] for c in pk_columns)}",
            section='source_systems',
            field='primary_key'
        )

    def validate_fk_reference(self, column: Dict, available_tables: List[str]) -> ValidationResult:
        """
        Validate that a foreign key reference is complete and valid.

        Args:
            column: Column definition with FK attributes
            available_tables: List of available table names for reference validation

        Returns:
            ValidationResult indicating pass/fail with details
        """
        column_name = column.get('column_name', 'Unknown')

        if not column.get('is_foreign_key', False):
            return ValidationResult(
                passed=True,
                rule_code='FK_NA',
                rule_name='Not a Foreign Key',
                severity=ValidationSeverity.INFO,
                message='Column is not marked as foreign key',
                section='source_systems',
                field=column_name
            )

        ref_table = column.get('references_table')
        ref_column = column.get('references_column')

        if not ref_table or not ref_column:
            return ValidationResult(
                passed=False,
                rule_code='FK_INCOMPLETE',
                rule_name='Foreign Key Incomplete',
                severity=ValidationSeverity.CRITICAL,
                message=f"Foreign key column '{column_name}' must specify referenced table and column.",
                section='source_systems',
                field=column_name,
                affected_items=[column_name],
                is_mandatory_gate=True
            )

        # Optionally validate reference exists
        if available_tables and ref_table not in available_tables:
            return ValidationResult(
                passed=False,
                rule_code='FK_REF_INVALID',
                rule_name='Foreign Key Reference Invalid',
                severity=ValidationSeverity.WARNING,
                message=f"Foreign key references table '{ref_table}' which is not in the source system.",
                section='source_systems',
                field=column_name,
                affected_items=[ref_table]
            )

        return ValidationResult(
            passed=True,
            rule_code='FK_VALID',
            rule_name='Foreign Key Valid',
            severity=ValidationSeverity.INFO,
            message=f"Foreign key references {ref_table}.{ref_column}",
            section='source_systems',
            field=column_name
        )

    def validate_all_tables(self, source_systems: List[Dict]) -> List[ValidationResult]:
        """
        Validate PK/FK for all tables across all source systems.

        Args:
            source_systems: List of source system definitions

        Returns:
            List of all ValidationResults
        """
        results = []
        all_tables = []

        # First pass: collect all table names
        for system in source_systems:
            for table in system.get('tables', []):
                all_tables.append(table.get('table_name', ''))

        # Second pass: validate each table
        for system in source_systems:
            system_name = system.get('system_name', 'Unknown')

            for table in system.get('tables', []):
                # Validate PK
                pk_result = self.validate_source_table_pk(table)
                pk_result.message = f"[{system_name}] {pk_result.message}"
                results.append(pk_result)

                # Validate FKs
                for column in table.get('columns', []):
                    if column.get('is_foreign_key', False):
                        fk_result = self.validate_fk_reference(column, all_tables)
                        fk_result.message = f"[{system_name}.{table.get('table_name')}] {fk_result.message}"
                        results.append(fk_result)

        return results


# Convenience function for direct validation
def validate_intake(use_case_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate use case intake data.

    Args:
        use_case_data: Dictionary containing all form data

    Returns:
        Validation results dictionary
    """
    validator = IntakeValidator()
    return validator.validate(use_case_data)
