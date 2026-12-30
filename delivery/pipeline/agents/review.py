"""Review and summary: alignment and findings.

Moved unchanged from docker/app/multi_agent_delivery.py in slice U3."""

from typing import Any

from delivery.pipeline.state import PipelineState


class ReviewSummaryAgent:
    """
    Agent 7 - Review & Summary.
    Provides final use-case summary, reviews prior agents, defines Path to 100% Alignment.
    """

    def execute(self, context: PipelineState, config: dict) -> dict[str, Any]:
        discovery = context.agent_outputs.get("assessment_discovery", {})
        context.agent_outputs.get("data_architect", {})
        modeling = context.agent_outputs.get("data_modeling", {})
        context.agent_outputs.get("senior_data_engineering", {})
        quality = context.agent_outputs.get("quality_engineering", {})
        context.agent_outputs.get("bsa", {})

        # Review each agent
        review_findings = self._review_agents(context)

        # Calculate alignment score
        alignment = self._calculate_alignment(context)

        # Build path to 100%
        path_items = self._build_path_to_100(review_findings, alignment)

        return {
            "status": "COMPLETE" if alignment["score"] >= 80 else "NEEDS_REVIEW",
            "alignment_score": alignment["score"],
            "alignment_breakdown": alignment["breakdown"],
            "review_status": "PASS" if not any(f["severity"] == "CRITICAL" for f in review_findings) else "FAIL",
            "review_findings": review_findings,
            "path_to_100": path_items,
            "executive_summary": (
                f"Use case '{discovery.get('use_case_name', '')}' has been processed through "
                f"the 7-agent delivery pipeline. Completeness: {discovery.get('completeness_score', 0)}%. "
                f"Model: {len(modeling.get('dimensions', []))} dimensions, {len(modeling.get('facts', []))} facts. "
                f"Tests: {quality.get('total_tests', 0)} total. "
                f"Alignment: {alignment['score']}%."
            ),
            "agent_summary": {
                name: {"status": "COMPLETED", "key_metric": self._agent_key_metric(name, context.agent_outputs.get(name, {}))}
                for name in ["assessment_discovery", "data_architect", "data_modeling", "senior_data_engineering", "quality_engineering", "bsa"]
            },
        }

    def _review_agents(self, context: PipelineState) -> list[dict]:
        findings = []
        discovery = context.agent_outputs.get("assessment_discovery", {})
        modeling = context.agent_outputs.get("data_modeling", {})
        quality = context.agent_outputs.get("quality_engineering", {})

        if discovery.get("completeness_score", 0) < 50:
            findings.append({"severity": "CRITICAL", "agent": "assessment_discovery", "finding": "Use case completeness below 50%"})
        if not modeling.get("dimensions"):
            findings.append({"severity": "HIGH", "agent": "data_modeling", "finding": "No dimensions defined"})
        if not modeling.get("facts"):
            findings.append({"severity": "HIGH", "agent": "data_modeling", "finding": "No fact tables defined"})
        if quality.get("total_tests", 0) < 5:
            findings.append({"severity": "MEDIUM", "agent": "quality_engineering", "finding": "Fewer than 5 test cases generated"})

        # Check for gaps
        for gap in discovery.get("gaps", []):
            if gap.get("severity") == "CRITICAL":
                findings.append({"severity": "CRITICAL", "agent": "assessment_discovery", "finding": gap.get("description", "")})

        return findings

    def _calculate_alignment(self, context: PipelineState) -> dict[str, Any]:
        breakdown = {}
        total = 0
        count = 0

        # Discovery completeness
        cs = context.agent_outputs.get("assessment_discovery", {}).get("completeness_score", 0)
        breakdown["requirements_completeness"] = cs
        total += cs
        count += 1

        # Architecture coverage
        arch = context.agent_outputs.get("data_architect", {})
        arch_score = 100 if arch.get("networking") and arch.get("security") and arch.get("rbac") else 60
        breakdown["architecture_coverage"] = arch_score
        total += arch_score
        count += 1

        # Modeling
        modeling = context.agent_outputs.get("data_modeling", {})
        model_score = min(100, (len(modeling.get("dimensions", [])) + len(modeling.get("facts", []))) * 20)
        breakdown["data_model"] = model_score
        total += model_score
        count += 1

        # Engineering
        eng = context.agent_outputs.get("senior_data_engineering", {})
        eng_score = 80 if eng.get("pipelines") and eng.get("sensitive_columns") is not None else 40
        breakdown["engineering_design"] = eng_score
        total += eng_score
        count += 1

        # Testing
        quality = context.agent_outputs.get("quality_engineering", {})
        test_score = min(100, quality.get("total_tests", 0) * 10)
        breakdown["test_coverage"] = test_score
        total += test_score
        count += 1

        # SDLC
        bsa = context.agent_outputs.get("bsa", {})
        bsa_score = 100 if bsa.get("epics") else 0
        breakdown["sdlc_artifacts"] = bsa_score
        total += bsa_score
        count += 1

        overall = round(total / max(count, 1), 1)
        return {"score": overall, "breakdown": breakdown}

    def _build_path_to_100(self, findings: list[dict], alignment: dict) -> list[dict]:
        path = []
        for finding in findings:
            path.append({
                "action": f"Resolve: {finding['finding']}",
                "owner": "TBD",
                "priority": finding["severity"],
                "agent": finding.get("agent", ""),
            })
        for area, score in alignment.get("breakdown", {}).items():
            if score < 80:
                path.append({
                    "action": f"Improve {area.replace('_', ' ')} (currently {score}%)",
                    "owner": "TBD",
                    "priority": "HIGH" if score < 50 else "MEDIUM",
                    "agent": "",
                })
        return path

    def _agent_key_metric(self, name: str, output: dict) -> str:
        metrics = {
            "assessment_discovery": f"Completeness: {output.get('completeness_score', 'N/A')}%",
            "data_architect": "Layers: Bronze/Silver/Gold/Semantic",
            "data_modeling": f"Dims: {len(output.get('dimensions', []))}, Facts: {len(output.get('facts', []))}",
            "senior_data_engineering": f"Pipelines: {len(output.get('pipelines', []))}, Sensitive: {len(output.get('sensitive_columns', []))} cols",
            "quality_engineering": f"Tests: {output.get('total_tests', 0)}",
            "bsa": f"Epics: {len(output.get('epics', []))}",
        }
        return metrics.get(name, "Completed")
