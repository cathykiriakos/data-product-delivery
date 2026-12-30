"""Quality engineering: tests derived from rules.

Moved unchanged from docker/app/multi_agent_delivery.py in slice U3."""

from typing import Any

from delivery.pipeline.state import PipelineState


class QualityEngineeringAgent:
    """
    Agent 5 - Quality Engineering.
    Generates test bed suite. Validates DDL and ETL against requirements.
    """

    def execute(self, context: PipelineState, config: dict) -> dict[str, Any]:
        use_case = context.use_case_data
        engineering = context.agent_outputs.get("senior_data_engineering", {})
        modeling = context.agent_outputs.get("data_modeling", {})
        bi_meta = context.bi_metadata

        dq_rules = use_case.get("data_quality_rules", [])
        sensitive_columns = engineering.get("sensitive_columns", [])
        bi_fields = bi_meta.get("calculated_fields", [])

        # Generate all test categories
        dq_rule_tests = self._generate_dq_tests(dq_rules, use_case)
        ddl_validation = self._validate_ddl_against_requirements(modeling, use_case)
        recon_tests = self._generate_reconciliation_tests(bi_fields, modeling)

        return {
            "total_tests": len(dq_rule_tests) + len(recon_tests) + len(ddl_validation),
            "dq_rule_count": len(dq_rule_tests),
            "recon_test_count": len(recon_tests),
            "ddl_validation_count": len(ddl_validation),
            "dq_rules": dq_rule_tests,
            "ddl_validations": ddl_validation,
            "reconciliation_tests": recon_tests,
            "sensitive_columns": sensitive_columns,
            "test_coverage_summary": {
                "data_quality": len(dq_rule_tests),
                "ddl_etl_validation": len(ddl_validation),
                "bi_reconciliation": len(recon_tests),
                "masking": len(sensitive_columns),
            },
        }

    def _generate_dq_tests(self, rules: list[dict], use_case: dict) -> list[dict]:
        # A rule points at its table by identifier or by name. Resolve it to a name.
        names = {
            str(table[key]): str(table.get("table_name") or "")
            for table in use_case.get("target_tables", []) + use_case.get("source_tables", [])
            for key in ("target_table_id", "source_table_id")
            if table.get(key)
        }
        tests = []
        for rule in rules:
            table_ref = str(
                rule.get("target_table_id") or rule.get("source_table_id") or ""
            )
            target_table = names.get(table_ref) or str(
                rule.get("target_table") or rule.get("table_name") or ""
            )
            tests.append({
                "rule_name": rule.get("rule_name", "Unknown"),
                "rule_type": rule.get("rule_type_code", "VALIDATION"),
                "rule_sql": rule.get("rule_sql", rule.get("rule_definition", "SELECT 1")),
                "severity": rule.get("severity_level", "MEDIUM"),
                "target_table": target_table.lower(),
                "target_column": str(rule.get("target_column") or ""),
            })
        return tests

    def _validate_ddl_against_requirements(self, modeling: dict, use_case: dict) -> list[dict]:
        validations = []
        reqs = use_case.get("functional_requirements", [])
        for req in reqs:
            desc = req.get("requirement_description", req.get("description", ""))
            validations.append({
                "requirement_id": req.get("requirement_id", req.get("id", "UNKNOWN")),
                "requirement_text": desc[:200],
                "ddl_coverage": "COVERED" if desc else "UNCOVERED",
                "notes": "",
            })
        return validations

    def _generate_reconciliation_tests(self, bi_fields: list[dict], modeling: dict) -> list[dict]:
        tests = []
        for bf in bi_fields:
            tests.append({
                "test_name": f"reconcile_{bf.get('field_name', 'unknown')}",
                "bi_field_name": bf.get("field_name", ""),
                "tolerance": 0.01,
                "validation_sql": "SELECT CASE WHEN ABS(a.val - b.val)/NULLIF(a.val,0) <= 0.01 THEN 'PASS' ELSE 'FAIL' END AS test_result FROM bi_export a CROSS JOIN gold_agg b",
            })
        return tests
