# NiData Use Case Intake Gate - Implementation Plan

## Executive Summary

This document outlines the implementation plan for transforming the NiData frontend into a rigorous **"Use Case Intake Gate"** - a validation-first system that ensures all requirements are complete before passing to downstream agentic engineering flows.

---

## Current State Analysis

### Existing Assets

| Component | Location | Status |
|-----------|----------|--------|
| Streamlit App | `docker/app/streamlit_app.py` | 9-step wizard, needs enhancement |
| Schema DDL | `databricks/sql/schema_databricks.sql` | Comprehensive, needs M:M tables |
| Agent Framework | `docker/app/agent_orchestration.py` | 8 agents, needs Source Discovery |
| Reference Data | Various `ref_*` tables | Complete |

### Gap Analysis

| Requirement | Current State | Gap |
|-------------|---------------|-----|
| Many-to-Many (Use Case <-> Data Impl) | One-to-Many only | Need junction tables |
| PK/FK Validation | Declarative only (NOT ENFORCED) | Need app-level validation |
| Completion Scoring | None | Full implementation needed |
| Gatekeeper Summary | None | Full implementation needed |
| UX Tooltips/Guides | Minimal help text | Interactive guides needed |
| Agentic Source Discovery | No trigger-based agent | Full implementation needed |

---

## Architecture Design

### Many-to-Many Data Model

```
+-------------------+       +-------------------------+       +----------------------+
| use_case_master   |       | use_case_implementation |       | data_implementation  |
+-------------------+       +-------------------------+       +----------------------+
| use_case_id (PK)  |<----->| use_case_id (FK)        |<----->| implementation_id    |
| use_case_name     |       | implementation_id (FK)  |       | (PK)                 |
| business_domain   |       | business_unit_code (FK) |       | implementation_name  |
| ...               |       | mapping_type            |       | implementation_type  |
+-------------------+       | is_primary              |       | target_catalog       |
                            | created_at              |       | target_schema        |
                            +-------------------------+       | ...                  |
                                      |                       +----------------------+
                                      v
                            +-------------------------+
                            | ref_business_units      |
                            +-------------------------+
                            | unit_code (PK)          |
                            | unit_name               |
                            | parent_unit_code        |
                            +-------------------------+
```

### Completion Scoring Model

```
+---------------------------+
| INTAKE VALIDATION RULES   |
+---------------------------+
| Section               | Weight | Required Fields                    |
|-----------------------|--------|-----------------------------------|
| Basic Information     | 15%    | name, domain, priority, type,     |
|                       |        | description (50+ chars)           |
| Source Systems        | 15%    | At least 1 system with PK defined |
| Functional Reqs       | 10%    | At least 1 requirement            |
| Data Quality Rules    | 10%    | At least 1 DQ rule                |
| Technical Reqs        | 10%    | frequency, format, volume         |
| Transformations       | 10%    | At least 1 transformation         |
| Dimensional Model     | 10%    | target table, grain, PK columns   |
| Performance & SLA     | 10%    | latency, throughput, availability |
| Stakeholders          | 10%    | At least 1 approver               |
+---------------------------+

MANDATORY GATES (Must be 100%):
- Primary Key defined for ALL source tables
- Foreign Key relationships documented
- At least 1 Data Quality rule per source table
- Business owner identified
- Technical owner identified
```

---

## Implementation Phases

### Phase 1: Schema Enhancement (Priority: HIGH)

#### 1.1 New Tables Required

```sql
-- Business Units Reference Table
CREATE TABLE ref_business_units (
    unit_code STRING NOT NULL,
    unit_name STRING NOT NULL,
    parent_unit_code STRING,
    description STRING,
    is_active BOOLEAN DEFAULT TRUE,
    sort_order INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP(),
    CONSTRAINT pk_ref_business_units PRIMARY KEY (unit_code) NOT ENFORCED
);

-- Data Implementation Master Table
CREATE TABLE data_implementation (
    implementation_id STRING NOT NULL,
    implementation_name STRING NOT NULL,
    implementation_type STRING,  -- INGESTION, TRANSFORMATION, MART, REPORT
    target_catalog STRING,
    target_schema STRING,
    target_table_prefix STRING,
    description STRING,
    is_active BOOLEAN DEFAULT TRUE,
    created_by STRING,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP(),
    CONSTRAINT pk_data_implementation PRIMARY KEY (implementation_id) NOT ENFORCED
);

-- Junction Table: Use Case <-> Data Implementation (Many-to-Many)
CREATE TABLE use_case_implementation (
    mapping_id STRING NOT NULL,
    use_case_id STRING NOT NULL,
    implementation_id STRING NOT NULL,
    business_unit_code STRING NOT NULL,
    mapping_type STRING,  -- PRIMARY, SECONDARY, DERIVED
    is_primary BOOLEAN DEFAULT FALSE,
    effective_start_date DATE,
    effective_end_date DATE,
    created_by STRING,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP(),
    CONSTRAINT pk_use_case_impl PRIMARY KEY (mapping_id) NOT ENFORCED,
    CONSTRAINT fk_uci_use_case FOREIGN KEY (use_case_id)
        REFERENCES use_case_master(use_case_id) NOT ENFORCED,
    CONSTRAINT fk_uci_impl FOREIGN KEY (implementation_id)
        REFERENCES data_implementation(implementation_id) NOT ENFORCED,
    CONSTRAINT fk_uci_unit FOREIGN KEY (business_unit_code)
        REFERENCES ref_business_units(unit_code) NOT ENFORCED
);

-- Intake Validation Results Table (for audit trail)
CREATE TABLE intake_validation_results (
    validation_id STRING NOT NULL,
    use_case_id STRING NOT NULL,
    validation_timestamp TIMESTAMP NOT NULL,
    section_name STRING NOT NULL,
    section_weight DECIMAL(5,2),
    fields_total INT,
    fields_completed INT,
    completion_percentage DECIMAL(5,2),
    missing_fields STRING,  -- JSON array
    validation_messages STRING,  -- JSON array
    is_gate_passed BOOLEAN,
    validated_by STRING,
    CONSTRAINT pk_validation_results PRIMARY KEY (validation_id) NOT ENFORCED
);

-- Intake Completion Score Table (aggregated)
CREATE TABLE intake_completion_score (
    score_id STRING NOT NULL,
    use_case_id STRING NOT NULL,
    calculation_timestamp TIMESTAMP NOT NULL,
    overall_percentage DECIMAL(5,2),
    gate_status STRING,  -- PASSED, BLOCKED, PENDING_REVIEW
    mandatory_gates_passed INT,
    mandatory_gates_total INT,
    recommendation STRING,
    impacted_units STRING,  -- JSON array
    required_transformations STRING,  -- JSON array
    governance_standards STRING,  -- JSON array
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP(),
    CONSTRAINT pk_completion_score PRIMARY KEY (score_id) NOT ENFORCED
);
```

### Phase 2: Validation Service (Priority: HIGH)

#### 2.1 Intake Validation Module

Create `docker/app/intake_validator.py`:

```python
class IntakeValidator:
    """
    Validates use case intake forms against mandatory requirements.
    Enforces PK/FK rules at application level since Unity Catalog
    constraints are declarative only.
    """

    VALIDATION_SECTIONS = {
        'basic_info': {
            'weight': 0.15,
            'required_fields': ['use_case_name', 'business_domain_code',
                               'priority', 'use_case_type', 'description'],
            'field_validations': {
                'use_case_name': {'min_length': 10},
                'description': {'min_length': 50},
                'business_justification': {'min_length': 50}
            }
        },
        'source_systems': {
            'weight': 0.15,
            'required_fields': ['system_name', 'system_type'],
            'mandatory_gates': ['primary_key_defined']
        },
        # ... (all 9 sections)
    }

    MANDATORY_GATES = [
        'primary_key_all_sources',
        'foreign_key_documented',
        'dq_rule_per_source',
        'business_owner_identified',
        'technical_owner_identified'
    ]
```

#### 2.2 PK/FK Enforcement Rules

```python
class PKFKValidator:
    """
    Validates Primary Key and Foreign Key requirements.
    """

    def validate_source_table_pk(self, source_table: dict) -> ValidationResult:
        """
        Validate that every source table has at least one PK column defined.
        This is MANDATORY for submission.
        """
        pk_columns = [c for c in source_table.get('columns', [])
                      if c.get('is_primary_key', False)]

        if not pk_columns:
            return ValidationResult(
                passed=False,
                gate='primary_key_defined',
                message=f"Source table '{source_table['table_name']}' "
                        f"must have at least one Primary Key column defined.",
                severity='CRITICAL'
            )
        return ValidationResult(passed=True, gate='primary_key_defined')

    def validate_fk_references(self, use_case_data: dict) -> List[ValidationResult]:
        """
        Validate that FK references are properly documented and valid.
        """
        results = []
        for source in use_case_data.get('source_systems', []):
            for table in source.get('tables', []):
                for column in table.get('columns', []):
                    if column.get('is_foreign_key', False):
                        if not column.get('references_table') or \
                           not column.get('references_column'):
                            results.append(ValidationResult(
                                passed=False,
                                gate='foreign_key_documented',
                                message=f"FK column '{column['column_name']}' "
                                        f"must specify referenced table and column.",
                                severity='CRITICAL'
                            ))
        return results
```

### Phase 3: Completion Scoring Engine (Priority: HIGH)

#### 3.1 Scoring Calculator

```python
class CompletionScorer:
    """
    Calculates completion percentage and generates recommendations.
    """

    def calculate_score(self, use_case_data: dict) -> CompletionScore:
        """
        Calculate overall completion score with section breakdown.
        """
        section_scores = {}
        total_weighted_score = 0.0

        for section_name, section_config in self.SECTIONS.items():
            section_data = use_case_data.get(section_name, {})

            # Calculate section completion
            completed_fields = self._count_completed_fields(
                section_data,
                section_config['required_fields']
            )
            total_fields = len(section_config['required_fields'])

            section_pct = (completed_fields / total_fields) * 100 if total_fields > 0 else 0
            weighted_score = section_pct * section_config['weight']

            section_scores[section_name] = {
                'percentage': section_pct,
                'weighted_contribution': weighted_score,
                'completed_fields': completed_fields,
                'total_fields': total_fields,
                'missing_fields': self._get_missing_fields(
                    section_data,
                    section_config['required_fields']
                )
            }

            total_weighted_score += weighted_score

        # Check mandatory gates
        gate_results = self._check_mandatory_gates(use_case_data)

        return CompletionScore(
            overall_percentage=total_weighted_score,
            section_scores=section_scores,
            gate_results=gate_results,
            gate_status=self._determine_gate_status(gate_results),
            recommendation=self._generate_recommendation(
                total_weighted_score,
                section_scores,
                gate_results
            )
        )

    def _generate_recommendation(self, score, sections, gates) -> str:
        """
        Generate actionable recommendation based on completion state.
        """
        if score >= 90 and all(g.passed for g in gates):
            return "Use Case is ready for submission to agentic engineering flow."

        # Find critical gaps
        failed_gates = [g for g in gates if not g.passed]
        incomplete_sections = [
            (name, data) for name, data in sections.items()
            if data['percentage'] < 100
        ]

        recommendations = []

        if failed_gates:
            recommendations.append(
                f"CRITICAL: {len(failed_gates)} mandatory gate(s) not passed: "
                f"{', '.join(g.gate for g in failed_gates)}"
            )

        if incomplete_sections:
            lowest = min(incomplete_sections, key=lambda x: x[1]['percentage'])
            recommendations.append(
                f"Lowest completion: '{lowest[0]}' at {lowest[1]['percentage']:.0f}%. "
                f"Missing: {', '.join(lowest[1]['missing_fields'][:3])}"
            )

        return " | ".join(recommendations)
```

### Phase 4: Gatekeeper Summary Component (Priority: MEDIUM)

#### 4.1 UI Component

```python
def render_gatekeeper_summary(self, use_case_data: dict):
    """
    Render the Gatekeeper Summary panel with completion metrics.
    """
    scorer = CompletionScorer()
    score = scorer.calculate_score(use_case_data)

    st.markdown("## Intake Gate Status")

    # Overall progress
    col1, col2, col3 = st.columns(3)

    with col1:
        self._render_completion_gauge(score.overall_percentage)
        st.metric("Overall Completion", f"{score.overall_percentage:.1f}%")

    with col2:
        gate_color = "green" if score.gate_status == "PASSED" else "red"
        st.markdown(f"### Gate Status: :{gate_color}[{score.gate_status}]")
        st.write(f"Mandatory Gates: {score.gates_passed}/{score.gates_total}")

    with col3:
        st.markdown("### Impacted Business Units")
        for unit in score.impacted_units:
            st.write(f"- {unit}")

    # Section breakdown
    st.markdown("### Section Completion")
    for section_name, section_data in score.section_scores.items():
        col1, col2 = st.columns([3, 1])
        with col1:
            st.progress(section_data['percentage'] / 100)
        with col2:
            st.write(f"{section_data['percentage']:.0f}%")

    # Recommendations
    st.markdown("### Recommendations")
    st.info(score.recommendation)

    # Required transformations
    if score.required_transformations:
        with st.expander("Required Transformations"):
            for transform in score.required_transformations:
                st.write(f"- {transform}")

    # Governance standards
    if score.governance_standards:
        with st.expander("Data Governance Standards"):
            for standard in score.governance_standards:
                st.write(f"- {standard}")
```

### Phase 5: UX Enhancements (Priority: MEDIUM)

#### 5.1 Interactive Tooltips System

```python
FIELD_TOOLTIPS = {
    'use_case_name': {
        'title': 'Use Case Name',
        'description': 'A clear, descriptive name for this data ingestion use case.',
        'examples': ['Customer 360 Data Integration', 'Sales Pipeline Analytics Feed'],
        'best_practices': [
            'Use business-friendly terminology',
            'Include the data domain',
            'Keep it concise but descriptive (10-50 characters)'
        ]
    },
    'primary_key': {
        'title': 'Primary Key (MANDATORY)',
        'description': 'The column(s) that uniquely identify each row in this table.',
        'examples': ['customer_id', 'order_id + line_number'],
        'warning': 'Every source table MUST have a Primary Key defined to proceed.',
        'best_practices': [
            'Choose stable, immutable columns',
            'Prefer surrogate keys for dimension tables',
            'Document composite keys clearly'
        ]
    },
    # ... more tooltips
}

def render_field_with_tooltip(self, field_name: str, widget_func, **kwargs):
    """
    Render a form field with an interactive tooltip.
    """
    tooltip = FIELD_TOOLTIPS.get(field_name, {})

    col1, col2 = st.columns([10, 1])

    with col1:
        result = widget_func(**kwargs)

    with col2:
        if tooltip:
            with st.popover("?"):
                st.markdown(f"**{tooltip.get('title', field_name)}**")
                st.write(tooltip.get('description', ''))

                if tooltip.get('warning'):
                    st.warning(tooltip['warning'])

                if tooltip.get('examples'):
                    st.markdown("**Examples:**")
                    for ex in tooltip['examples']:
                        st.write(f"- `{ex}`")

                if tooltip.get('best_practices'):
                    st.markdown("**Best Practices:**")
                    for bp in tooltip['best_practices']:
                        st.write(f"- {bp}")

    return result
```

#### 5.2 Step-by-Step Guide

```python
def render_step_guide(self, step_number: int):
    """
    Render contextual guide for current step.
    """
    guides = {
        1: {
            'title': 'Getting Started',
            'description': 'Begin by providing basic information about your use case.',
            'tips': [
                'Choose a descriptive name that reflects the business purpose',
                'Select the correct business domain for proper routing',
                'Priority determines SLA and resource allocation'
            ],
            'next_step': 'You will define source systems next'
        },
        2: {
            'title': 'Defining Source Systems',
            'description': 'Identify all data sources for this use case.',
            'tips': [
                'CRITICAL: Define Primary Keys for each table',
                'Document connection details accurately',
                'Include all tables you need to access'
            ],
            'warning': 'Primary Keys are MANDATORY for submission'
        },
        # ... guides for all 9 steps
    }

    guide = guides.get(step_number, {})

    with st.sidebar:
        st.markdown(f"### {guide.get('title', '')}")
        st.write(guide.get('description', ''))

        if guide.get('tips'):
            st.markdown("**Tips:**")
            for tip in guide['tips']:
                st.write(f"- {tip}")

        if guide.get('warning'):
            st.warning(guide['warning'])
```

### Phase 6: Agentic Source Discovery (Priority: HIGH)

#### 6.1 Source Discovery Agent

```python
class SourceDiscoveryAgent(BaseAgent):
    """
    Trigger-based agent that crawls submitted metadata and suggests
    source connections or requests samples to fill gaps.
    """

    def __init__(self, config: dict):
        super().__init__(
            name="source_discovery_agent",
            model=config.get('model', 'databricks-meta-llama-3-3-70b-instruct'),
            system_prompt=self._load_system_prompt()
        )
        self.sql_connector = None
        self.tableau_client = None

    def analyze_metadata(self, use_case_data: dict) -> DiscoveryResult:
        """
        Analyze submitted metadata and identify gaps/suggestions.
        """
        results = DiscoveryResult()

        # 1. Check for incomplete source definitions
        for source in use_case_data.get('source_systems', []):
            if not source.get('tables'):
                results.add_gap(
                    type='MISSING_TABLES',
                    source=source['system_name'],
                    suggestion=f"Connect to {source['system_name']} to discover available tables"
                )

        # 2. Attempt auto-discovery based on connection type
        for source in use_case_data.get('source_systems', []):
            if source.get('connection_type') == 'SQL_SERVER':
                suggestions = self._discover_sql_server_metadata(source)
                results.add_suggestions(suggestions)

            elif source.get('connection_type') == 'TABLEAU':
                suggestions = self._discover_tableau_metadata(source)
                results.add_suggestions(suggestions)

        # 3. Use LLM to suggest potential sources based on use case description
        llm_suggestions = self._get_llm_suggestions(use_case_data)
        results.add_suggestions(llm_suggestions)

        return results

    def _discover_sql_server_metadata(self, source: dict) -> List[Suggestion]:
        """
        Connect to SQL Server and discover table metadata.
        """
        suggestions = []

        try:
            # Use INFORMATION_SCHEMA to discover tables
            query = """
                SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME, DATA_TYPE,
                       IS_NULLABLE, COLUMN_DEFAULT
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_CATALOG = ?
                ORDER BY TABLE_SCHEMA, TABLE_NAME, ORDINAL_POSITION
            """
            # Execute and parse results
            # ...

        except Exception as e:
            suggestions.append(Suggestion(
                type='SAMPLE_REQUEST',
                message=f"Could not auto-discover from {source['system_name']}. "
                        f"Please provide a sample query or DDL export.",
                action='REQUEST_SAMPLE'
            ))

        return suggestions

    def _discover_tableau_metadata(self, source: dict) -> List[Suggestion]:
        """
        Extract metadata from Tableau/PowerBI.
        """
        # Use existing tableau_integration.py
        from tableau_integration import TableauIntegration

        tableau = TableauIntegration(source)
        workbooks = tableau.get_workbooks()

        suggestions = []
        for wb in workbooks:
            datasources = tableau.get_datasources(wb['id'])
            for ds in datasources:
                suggestions.append(Suggestion(
                    type='TABLEAU_SOURCE',
                    message=f"Found Tableau datasource: {ds['name']}",
                    metadata=ds,
                    action='ADD_AS_SOURCE'
                ))

        return suggestions

    def request_sample(self, source: dict, sample_type: str) -> SampleRequest:
        """
        Generate a sample request for the user.
        """
        requests = {
            'SQL_QUERY': {
                'title': 'SQL Query Output',
                'instruction': f"Please run the following query on {source['system_name']} "
                              f"and upload the results:",
                'template': f"""
                    SELECT TOP 100 *
                    FROM {source.get('database_name', 'your_database')}.{source.get('schema_name', 'dbo')}.your_table
                """
            },
            'DDL_EXPORT': {
                'title': 'DDL Export',
                'instruction': f"Please export the table DDL from {source['system_name']}:",
                'template': "EXEC sp_help 'your_table'"
            },
            'SAMPLE_FILE': {
                'title': 'Sample Data File',
                'instruction': 'Please upload a sample CSV/Excel file with headers',
                'template': None
            }
        }

        return SampleRequest(**requests.get(sample_type, requests['SAMPLE_FILE']))
```

---

## Implementation Timeline

| Phase | Component | Priority | Complexity |
|-------|-----------|----------|------------|
| 1 | Schema Enhancement (M:M tables) | HIGH | Medium |
| 2 | Intake Validation Service | HIGH | High |
| 3 | Completion Scoring Engine | HIGH | Medium |
| 4 | Gatekeeper Summary UI | MEDIUM | Medium |
| 5 | UX Tooltips & Guides | MEDIUM | Low |
| 6 | Agentic Source Discovery | HIGH | High |

---

## File Structure (New/Modified)

```
NiData/
├── databricks/
│   └── sql/
│       ├── schema_databricks.sql        # MODIFY: Add new tables
│       └── 03_intake_gate_tables.sql    # NEW: Junction & validation tables
│
├── docker/
│   └── app/
│       ├── streamlit_app.py             # MODIFY: Integrate new components
│       ├── intake_validator.py          # NEW: Validation service
│       ├── completion_scorer.py         # NEW: Scoring engine
│       ├── gatekeeper_summary.py        # NEW: Summary component
│       ├── source_discovery_agent.py    # NEW: Discovery agent
│       ├── tooltips.py                  # NEW: Tooltip definitions
│       └── ui_guides.py                 # NEW: Step guides
│
├── config/
│   └── validation_rules.yaml            # NEW: Configurable validation rules
│
└── docs/
    └── INTAKE_GATE_IMPLEMENTATION_PLAN.md  # THIS FILE
```

---

## Next Steps

1. **Review this plan** with stakeholders
2. **Confirm schema changes** before implementation
3. **Prioritize** based on immediate needs
4. **Begin Phase 1** (Schema Enhancement)

---

## Questions for Clarification

Before proceeding, please confirm:

1. **Business Units**: Do you have an existing list of business units, or should we seed reference data?

2. **Data Implementations**: What are the typical implementation types? (e.g., Data Lake, Data Warehouse, Data Mart, Report)

3. **Validation Strictness**: Should PK/FK validation be a "hard block" (cannot submit) or "soft warning" (can submit with override)?

4. **Source Discovery**: Which source systems should we prioritize for auto-discovery?
   - SQL Server
   - PostgreSQL
   - Tableau
   - PowerBI
   - Snowflake
   - Other?

5. **Completion Thresholds**: What percentage should be the minimum for submission?
   - Suggested: 80% overall + all mandatory gates passed

---

*Document Version: 1.0*
*Created: 2026-01-25*
*Author: Claude (Senior Data Architect)*
