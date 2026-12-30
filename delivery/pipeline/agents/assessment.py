"""Assessment and discovery: completeness and gaps.

Moved unchanged from docker/app/multi_agent_delivery.py in slice U3."""

from typing import Any

from delivery.pipeline.state import PipelineState


class AssessmentDiscoveryAgent:
    """
    Agent 1 - Assessment & Discovery.
    Ingests BI requirements and evaluates use-case completeness.
    """

    def execute(self, context: PipelineState, config: dict) -> dict[str, Any]:
        use_case = context.use_case_data
        bi_meta = context.bi_metadata

        # Evaluate completeness
        completeness = self._score_completeness(use_case)

        # Identify gaps
        gaps = self._identify_gaps(use_case, bi_meta)

        # Extract BI alignment
        bi_platforms = []
        if bi_meta.get("workbooks"):
            bi_platforms = list(set(
                wb.get("source_platform", "Unknown")
                for wb in bi_meta.get("workbooks", [])
            ))

        return {
            "use_case_name": use_case.get("use_case_name", context.use_case_id),
            "business_objective": use_case.get("description", ""),
            "completeness_score": completeness["score"],
            "completeness_breakdown": completeness["breakdown"],
            "bi_platforms": bi_platforms,
            "bi_calculated_fields_count": len(bi_meta.get("calculated_fields", [])),
            "gaps": gaps,
            "source_systems_count": len(use_case.get("source_systems", [])),
            "source_tables_count": len(use_case.get("source_tables", [])),
            "functional_requirements_count": len(use_case.get("functional_requirements", [])),
            "nonfunctional_requirements_count": len(use_case.get("nonfunctional_requirements", [])),
            "recommendation": "PROCEED" if completeness["score"] >= 60 else "NEEDS_REVIEW",
        }

    def _score_completeness(self, use_case: dict) -> dict[str, Any]:
        checks = {
            "use_case_name": bool(use_case.get("use_case_name")),
            "description": bool(use_case.get("description")) and len(use_case.get("description", "")) >= 20,
            "source_systems": len(use_case.get("source_systems", [])) > 0,
            "source_tables": len(use_case.get("source_tables", [])) > 0,
            "source_columns": len(use_case.get("source_columns", [])) > 0,
            "target_tables": len(use_case.get("target_tables", [])) > 0,
            "functional_requirements": len(use_case.get("functional_requirements", [])) > 0,
            "nonfunctional_requirements": len(use_case.get("nonfunctional_requirements", [])) > 0,
            "data_quality_rules": len(use_case.get("data_quality_rules", [])) > 0,
            "transformation_rules": len(use_case.get("transformation_rules", [])) > 0,
            "stakeholders": len(use_case.get("stakeholders", [])) > 0,
        }
        passed = sum(1 for v in checks.values() if v)
        return {
            "score": round((passed / len(checks)) * 100, 1),
            "breakdown": {k: v for k, v in checks.items()},
        }

    def _identify_gaps(self, use_case: dict, bi_meta: dict) -> list[dict]:
        gaps = []
        if not use_case.get("source_tables"):
            gaps.append({"severity": "CRITICAL", "description": "No source tables defined"})
        if not use_case.get("functional_requirements"):
            gaps.append({"severity": "HIGH", "description": "No functional requirements defined"})
        if not use_case.get("nonfunctional_requirements"):
            gaps.append({"severity": "MEDIUM", "description": "No non-functional requirements defined"})
        if not use_case.get("data_quality_rules"):
            gaps.append({"severity": "MEDIUM", "description": "No data quality rules defined"})
        if not use_case.get("target_tables"):
            gaps.append({"severity": "HIGH", "description": "No target tables defined"})
        if not use_case.get("stakeholders"):
            gaps.append({"severity": "LOW", "description": "No stakeholders identified"})

        # BI gaps
        bi_fields = bi_meta.get("calculated_fields", [])
        req_texts = " ".join(
            r.get("requirement_description", r.get("description", ""))
            for r in use_case.get("functional_requirements", [])
        ).lower()
        for bf in bi_fields:
            fname = bf.get("field_name", "").lower().replace("_", " ")
            if fname and fname not in req_texts:
                gaps.append({
                    "severity": "MEDIUM",
                    "description": f"BI calculated field '{bf.get('field_name')}' has no matching requirement",
                })
        return gaps
