"""BSA: epics, features, stories and spikes.

Moved unchanged from docker/app/multi_agent_delivery.py in slice U3."""

from typing import Any

from delivery.pipeline.state import PipelineState


class BSAAgent:
    """
    Agent 6 - Business Systems Analyst.
    Converts the process into SDLC artifacts: Epics, Features, User Stories, Spikes.
    """

    def execute(self, context: PipelineState, config: dict) -> dict[str, Any]:
        use_case = context.use_case_data
        discovery = context.agent_outputs.get("assessment_discovery", {})
        modeling = context.agent_outputs.get("data_modeling", {})
        engineering = context.agent_outputs.get("senior_data_engineering", {})

        uc_name = discovery.get("use_case_name", context.use_case_id)
        dims = modeling.get("dimensions", [])
        facts = modeling.get("facts", [])
        engineering.get("pipelines", [])

        epics = [
            {
                "title": f"Data Ingestion & Delivery: {uc_name}",
                "description": f"End-to-end data delivery for use case {uc_name}",
                "business_value": discovery.get("business_objective", "Enable data-driven decisions"),
                "features": [
                    {
                        "title": "Bronze Layer Ingestion",
                        "description": "Ingest raw data from source systems",
                        "user_stories": [
                            {
                                "title": f"Ingest {st.get('table_name', 'source')} data",
                                "persona": "data engineer",
                                "want": f"to ingest {st.get('table_name', 'source')} into the Bronze layer",
                                "so_that": "raw data is available for downstream processing",
                                "acceptance_criteria": f"Data from {st.get('table_name', 'source')} lands in Bronze with metadata columns",
                                "acceptance_criteria_list": [
                                    f"Data from {st.get('table_name', 'source')} is ingested into bronze layer",
                                    "Metadata columns (_record_id, _source_file, _ingestion_ts) are populated",
                                    "Ingestion job completes without errors",
                                    "Row count matches source within tolerance",
                                ],
                                "story_points": 3,
                                "priority": "HIGH",
                            }
                            for st in use_case.get("source_tables", [])[:5]
                        ],
                    },
                    {
                        "title": "Silver Layer Transformation",
                        "description": "Cleanse, validate, and conform data",
                        "user_stories": [
                            {
                                "title": "Apply DQ rules at Silver layer",
                                "persona": "data engineer",
                                "want": "to apply data quality rules during Silver transformation",
                                "so_that": "only validated data proceeds to Gold",
                                "acceptance_criteria": "DQ rules applied and _is_valid flag set",
                                "acceptance_criteria_list": [
                                    "All DQ rules execute without errors",
                                    "_is_valid flag correctly set on all records",
                                    "DQ metrics logged to monitoring table",
                                ],
                                "story_points": 5,
                                "priority": "HIGH",
                            },
                            {
                                "title": "Mask sensitive columns at Silver layer",
                                "persona": "data engineer",
                                "want": "to mask sensitive columns in Silver layer views",
                                "so_that": "sensitive data is protected per governance policy",
                                "acceptance_criteria": "Flagged columns masked in _masked views",
                                "acceptance_criteria_list": [
                                    "Every flagged column is masked in its table's view",
                                    "RBAC controls enforce masked vs raw access",
                                    "Access to unmasked columns is logged",
                                ],
                                "story_points": 5,
                                "priority": "CRITICAL",
                            },
                        ],
                    },
                    {
                        "title": "Gold Layer Dimensional Model",
                        "description": "Build dimensional model with Facts and Dimensions",
                        "user_stories": [
                            {
                                "title": f"Build {d['table_name']} dimension",
                                "persona": "data engineer",
                                "want": f"to build the {d['table_name']} dimension with SCD {d.get('scd_type', 'Type 1')}",
                                "so_that": "business users can analyze data by this dimension",
                                "acceptance_criteria": f"Dimension {d['table_name']} populated with SCD tracking",
                                "acceptance_criteria_list": [
                                    f"{d['table_name']} table created in Gold schema",
                                    f"SCD {d.get('scd_type', 'Type 1')} logic correctly applied",
                                    "Surrogate keys generated",
                                ],
                                "story_points": 3,
                                "priority": "HIGH",
                            }
                            for d in dims[:5]
                        ] + [
                            {
                                "title": f"Build {f['table_name']} fact table",
                                "persona": "data engineer",
                                "want": f"to build the {f['table_name']} fact table at grain: {f.get('grain', 'TBD')}",
                                "so_that": "business metrics are available for reporting",
                                "acceptance_criteria": f"Fact {f['table_name']} populated and partitioned",
                                "acceptance_criteria_list": [
                                    f"{f['table_name']} table created with correct grain",
                                    "FK integrity to dimensions validated",
                                    f"Partitioned by {f.get('partition_column', 'event_date')}",
                                ],
                                "story_points": 5,
                                "priority": "HIGH",
                            }
                            for f in facts[:3]
                        ],
                    },
                    {
                        "title": "Testing & Validation",
                        "description": "Execute test suite and validate delivery",
                        "user_stories": [
                            {
                                "title": "Execute DQ test suite",
                                "persona": "QA engineer",
                                "want": "to execute the auto-generated test suite",
                                "so_that": "data quality is verified before the data is shared",
                                "acceptance_criteria": "All DQ tests pass",
                                "acceptance_criteria_list": [
                                    "Pytest suite executes without failures",
                                    "DQ pass rate meets threshold",
                                    "Test report generated and stored",
                                ],
                                "story_points": 3,
                                "priority": "HIGH",
                            },
                            {
                                "title": "Gold-BI reconciliation testing",
                                "persona": "data analyst",
                                "want": "to reconcile Gold layer with existing BI reports",
                                "so_that": "numbers match between the new pipeline and existing dashboards",
                                "acceptance_criteria": "Reconciliation tests pass within tolerance",
                                "acceptance_criteria_list": [
                                    "Reconciliation queries execute successfully",
                                    "Variance within 1% tolerance",
                                    "Discrepancies documented and resolved",
                                ],
                                "story_points": 5,
                                "priority": "CRITICAL",
                            },
                        ],
                    },
                ],
            },
        ]

        spikes = [
            {
                "title": "Source System Connectivity Spike",
                "description": "Validate network and auth connectivity to all source systems",
                "timebox": "1 sprint",
                "expected_outcome": "Connectivity confirmed or blockers documented",
            },
        ]

        # Add spike if BI metadata was found
        if context.bi_metadata.get("calculated_fields"):
            spikes.append({
                "title": "BI Calculated Field Mapping Spike",
                "description": "Map all BI calculated fields to Gold layer SQL equivalents",
                "timebox": "1 sprint",
                "expected_outcome": "Mapping document with SQL equivalents for each calculated field",
            })

        return {"epics": epics, "spikes": spikes}
