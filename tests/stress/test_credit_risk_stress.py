"""
NiData Credit Risk Analyst Stress Test Suite
Worst-Case Scenario Testing for Complex Many-to-Many Use Cases

Tests:
1. Multi-source metadata discovery with data quality issues
2. Agentic flow completeness scoring
3. Metric reconciliation across disparate sources
4. High-volume join performance (S&P Global Xpressfeed simulation)
5. PII detection in financial data
"""

import pytest
import json
import time
from datetime import datetime
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from decimal import Decimal
from unittest.mock import MagicMock, patch, AsyncMock
import hashlib


# =============================================================================
# COMPLETENESS SCORING SYSTEM
# =============================================================================

@dataclass
class CompletenessScore:
    """Completeness assessment for a use case."""
    overall_score: float  # 0-100
    dimension_scores: Dict[str, float]
    critical_gaps: List[str]
    warnings: List[str]
    recommendations: List[str]
    metadata_coverage: Dict[str, Any]

    def to_dict(self) -> Dict:
        return asdict(self)


class CompletenessScorer:
    """
    Scores completeness of discovered metadata for a use case.

    Dimensions:
    - Source Coverage: Are all declared sources discovered?
    - Schema Completeness: Are all tables/columns mapped?
    - Business Logic Capture: Are calculated fields documented?
    - Lineage Completeness: Is end-to-end lineage traced?
    - Data Quality Assessment: Are quality issues identified?
    - PII Coverage: Is sensitive data flagged?
    """

    DIMENSION_WEIGHTS = {
        "source_coverage": 0.20,
        "schema_completeness": 0.20,
        "business_logic": 0.20,
        "lineage_completeness": 0.15,
        "data_quality": 0.15,
        "pii_coverage": 0.10
    }

    def __init__(self):
        self.scores = {}
        self.gaps = []
        self.warnings = []
        self.recommendations = []

    def score_discovery(self, discovery_result: Dict) -> CompletenessScore:
        """
        Score the completeness of a discovery result.

        Args:
            discovery_result: Output from agentic discovery flow

        Returns:
            CompletenessScore with detailed breakdown
        """
        # Score each dimension
        self.scores["source_coverage"] = self._score_source_coverage(discovery_result)
        self.scores["schema_completeness"] = self._score_schema_completeness(discovery_result)
        self.scores["business_logic"] = self._score_business_logic(discovery_result)
        self.scores["lineage_completeness"] = self._score_lineage(discovery_result)
        self.scores["data_quality"] = self._score_data_quality(discovery_result)
        self.scores["pii_coverage"] = self._score_pii_coverage(discovery_result)

        # Calculate weighted overall score
        overall = sum(
            score * self.DIMENSION_WEIGHTS[dim]
            for dim, score in self.scores.items()
        )

        # Generate recommendations based on gaps
        self._generate_recommendations()

        return CompletenessScore(
            overall_score=round(overall, 2),
            dimension_scores=self.scores,
            critical_gaps=self.gaps,
            warnings=self.warnings,
            recommendations=self.recommendations,
            metadata_coverage=self._calculate_coverage(discovery_result)
        )

    def _score_source_coverage(self, result: Dict) -> float:
        """Score: Are all declared sources discovered?"""
        declared_sources = result.get("declared_sources", [])
        discovered_sources = result.get("discovered_sources", [])

        if not declared_sources:
            self.warnings.append("No sources declared - cannot assess coverage")
            return 50.0

        coverage = len(discovered_sources) / len(declared_sources) * 100

        # Check for connection failures
        failed_connections = result.get("failed_connections", [])
        if failed_connections:
            self.gaps.append(f"Failed to connect to {len(failed_connections)} sources: {failed_connections}")
            coverage -= 10 * len(failed_connections)

        return max(0, min(100, coverage))

    def _score_schema_completeness(self, result: Dict) -> float:
        """Score: Are all tables/columns mapped?"""
        total_tables = result.get("total_tables", 0)
        mapped_tables = result.get("mapped_tables", 0)
        total_columns = result.get("total_columns", 0)
        mapped_columns = result.get("mapped_columns", 0)

        if total_tables == 0:
            self.gaps.append("No tables discovered - schema extraction may have failed")
            return 0.0

        table_score = (mapped_tables / total_tables * 100) if total_tables > 0 else 0
        column_score = (mapped_columns / total_columns * 100) if total_columns > 0 else 0

        # Check for orphan references
        orphan_refs = result.get("orphan_references", [])
        if orphan_refs:
            self.warnings.append(f"Found {len(orphan_refs)} orphan foreign key references")
            column_score -= 5 * len(orphan_refs)

        return max(0, (table_score + column_score) / 2)

    def _score_business_logic(self, result: Dict) -> float:
        """Score: Are calculated fields documented?"""
        calc_fields = result.get("calculated_fields", [])
        documented_fields = [f for f in calc_fields if f.get("formula")]

        if not calc_fields:
            self.warnings.append("No calculated fields discovered")
            return 50.0

        documented_score = len(documented_fields) / len(calc_fields) * 100

        # Check for broken references in formulas
        broken_refs = result.get("broken_formula_references", [])
        if broken_refs:
            self.gaps.append(f"Found {len(broken_refs)} calculated fields with broken references")
            documented_score -= 15

        # Check for mismatched calculations
        calc_mismatches = result.get("calculation_mismatches", [])
        if calc_mismatches:
            self.gaps.append(f"Found {len(calc_mismatches)} metrics calculated differently across sources")
            documented_score -= 10

        return max(0, min(100, documented_score))

    def _score_lineage(self, result: Dict) -> float:
        """Score: Is end-to-end lineage traced?"""
        lineage_paths = result.get("lineage_paths", [])
        complete_paths = result.get("complete_lineage_paths", [])

        if not lineage_paths:
            self.warnings.append("No lineage paths discovered")
            return 30.0

        completeness = len(complete_paths) / len(lineage_paths) * 100

        # Check for gaps in lineage
        lineage_gaps = result.get("lineage_gaps", [])
        if lineage_gaps:
            self.gaps.append(f"Found {len(lineage_gaps)} breaks in data lineage")
            completeness -= 10 * len(lineage_gaps)

        return max(0, min(100, completeness))

    def _score_data_quality(self, result: Dict) -> float:
        """Score: Are quality issues identified?"""
        dq_checks_run = result.get("dq_checks_executed", 0)
        dq_checks_configured = result.get("dq_checks_configured", 0)

        if dq_checks_configured == 0:
            self.warnings.append("No data quality checks configured")
            return 40.0

        execution_score = (dq_checks_run / dq_checks_configured * 100) if dq_checks_configured > 0 else 0

        # Identify specific quality issues
        quality_issues = result.get("data_quality_issues", {})

        null_pks = quality_issues.get("null_primary_keys", 0)
        if null_pks > 0:
            self.gaps.append(f"CRITICAL: Found {null_pks} NULL primary key values")
            execution_score -= 20

        date_mismatches = quality_issues.get("date_format_mismatches", 0)
        if date_mismatches > 0:
            self.warnings.append(f"Found {date_mismatches} date format inconsistencies")
            execution_score -= 5

        duplicates = quality_issues.get("duplicate_records", 0)
        if duplicates > 0:
            self.warnings.append(f"Found {duplicates} potential duplicate records")
            execution_score -= 5

        return max(0, min(100, execution_score))

    def _score_pii_coverage(self, result: Dict) -> float:
        """Score: Is sensitive data flagged?"""
        columns_scanned = result.get("pii_columns_scanned", 0)
        total_columns = result.get("total_columns", 0)
        pii_detected = result.get("pii_fields_detected", [])

        if total_columns == 0:
            return 50.0

        scan_coverage = (columns_scanned / total_columns * 100) if total_columns > 0 else 0

        # Check if financial PII is detected
        financial_pii = ["ssn", "tax_id", "bank_account", "credit_card"]
        detected_types = [p.get("pii_type", "").lower() for p in pii_detected]

        for pii_type in financial_pii:
            if pii_type not in detected_types and result.get("has_financial_data", False):
                self.warnings.append(f"Financial data present but {pii_type} not detected - verify PII patterns")

        return scan_coverage

    def _generate_recommendations(self):
        """Generate actionable recommendations based on gaps."""
        if self.scores.get("source_coverage", 0) < 80:
            self.recommendations.append(
                "PRIORITY: Resolve source connection issues before proceeding"
            )

        if self.scores.get("business_logic", 0) < 70:
            self.recommendations.append(
                "Review calculated fields with broken references - may indicate schema drift"
            )

        if self.scores.get("data_quality", 0) < 60:
            self.recommendations.append(
                "CRITICAL: Address NULL primary keys before Gold Layer materialization"
            )

        if self.scores.get("lineage_completeness", 0) < 75:
            self.recommendations.append(
                "Manual lineage mapping required for incomplete paths"
            )

        if "calculation_mismatches" in str(self.gaps):
            self.recommendations.append(
                "RECONCILIATION REQUIRED: Same metric calculated differently across sources. "
                "Document business rules for each calculation method."
            )

    def _calculate_coverage(self, result: Dict) -> Dict[str, Any]:
        """Calculate metadata coverage statistics."""
        return {
            "sources": {
                "declared": len(result.get("declared_sources", [])),
                "discovered": len(result.get("discovered_sources", [])),
                "failed": len(result.get("failed_connections", []))
            },
            "schema": {
                "tables": result.get("total_tables", 0),
                "columns": result.get("total_columns", 0),
                "mapped_tables": result.get("mapped_tables", 0),
                "mapped_columns": result.get("mapped_columns", 0)
            },
            "business_logic": {
                "calculated_fields": len(result.get("calculated_fields", [])),
                "lod_expressions": len([f for f in result.get("calculated_fields", [])
                                       if "LOD" in f.get("calculation_type", "")]),
                "dax_measures": len([f for f in result.get("calculated_fields", [])
                                    if "DAX" in f.get("calculation_type", "")])
            },
            "data_quality": {
                "issues_found": sum(result.get("data_quality_issues", {}).values()),
                "checks_run": result.get("dq_checks_executed", 0)
            },
            "pii": {
                "columns_scanned": result.get("pii_columns_scanned", 0),
                "fields_detected": len(result.get("pii_fields_detected", []))
            }
        }


# =============================================================================
# STRESS TEST CASES
# =============================================================================

class TestCreditRiskStressScenario:
    """Stress tests for Credit Risk Analyst worst-case scenario."""

    def test_multi_source_discovery(self, credit_risk_test_scenario):
        """Test discovery across all sources with data quality issues."""
        sources = credit_risk_test_scenario["sources"]

        # Verify all sources are present
        assert len(sources) == 4, "Expected 4 data sources"
        assert "source_a" in sources  # Tableau/PostgreSQL
        assert "source_b_1" in sources  # S&P Global SQL Server
        assert "source_b_2" in sources  # Legacy SQL Server
        assert "source_c" in sources  # Power BI

        # Verify complexity factors
        complexity = credit_risk_test_scenario["complexity_factors"]
        assert complexity["total_tables"] > 50, "Stress test requires significant table count"
        assert complexity["cross_source_joins"] > 10, "Stress test requires cross-source complexity"

    def test_null_primary_key_detection(self, credit_risk_test_scenario):
        """Test detection of NULL primary keys."""
        dq_issues = credit_risk_test_scenario["data_quality_issues"]

        null_pk_record = dq_issues["null_pks"]
        assert null_pk_record["counterparty_id"] is None, "Should have NULL PK for testing"

        # Simulate detection
        detected_nulls = self._detect_null_pks(
            [null_pk_record] + [{"counterparty_id": f"CP{i}"} for i in range(100)]
        )
        assert detected_nulls == 1, "Should detect exactly 1 NULL PK"

    def test_date_format_mismatch_detection(self, credit_risk_test_scenario):
        """Test detection of inconsistent date formats."""
        dq_issues = credit_risk_test_scenario["data_quality_issues"]

        date_records = dq_issues["date_mismatches"]
        assert len(date_records) == 6, "Should have 6 different date format samples"

        # Verify format detection
        formats_detected = self._detect_date_formats(date_records)
        assert len(formats_detected) >= 5, "Should detect multiple date formats"
        assert "NULL" in formats_detected, "Should detect NULL dates"

    def test_metric_calculation_mismatch(self, credit_risk_test_scenario):
        """Test detection of mismatched metric calculations."""
        dq_issues = credit_risk_test_scenario["data_quality_issues"]

        metric_calcs = dq_issues["metric_mismatches"]
        assert len(metric_calcs) == 4, "Should have 4 different calculation methods"

        # Calculate variance
        values = [calc["total_exposure"] for calc in metric_calcs.values()]
        max_val = max(values)
        min_val = min(values)
        variance_pct = (max_val - min_val) / min_val * 100

        assert variance_pct > 5, f"Should have >5% variance, got {variance_pct:.2f}%"

        # Generate reconciliation report
        recon_report = self._generate_reconciliation_report(metric_calcs)
        assert "Excel includes 5% buffer" in recon_report or "management buffer" in recon_report.lower()

    def test_tableau_lod_extraction(self, mock_tableau_repository):
        """Test extraction of Tableau LOD expressions."""
        calc_fields = mock_tableau_repository.calculated_fields

        lod_fields = [f for f in calc_fields if "LOD" in f.get("calculation_type", "")]
        assert len(lod_fields) >= 3, "Should have multiple LOD expressions"

        # Verify FIXED LOD parsing
        fixed_lod = next((f for f in lod_fields if f["calculation_type"] == "LOD_FIXED"), None)
        assert fixed_lod is not None, "Should have FIXED LOD expression"
        assert "FIXED" in fixed_lod["formula"], "Formula should contain FIXED keyword"

        # Verify field references extracted
        assert len(fixed_lod["referenced_fields"]) > 0, "Should extract referenced fields"

    def test_powerbi_dax_extraction(self, mock_powerbi_metadata):
        """Test extraction of Power BI DAX measures."""
        measures = mock_powerbi_metadata.measures

        assert len(measures) >= 3, "Should have multiple DAX measures"

        # Verify DAX parsing
        sum_measure = next((m for m in measures if "SUM" in m["expression"]), None)
        assert sum_measure is not None, "Should have SUM-based measure"

        # Check for broken measures
        broken = [m for m in measures if "MAY BE BROKEN" in m.get("description", "")]
        assert len(broken) > 0, "Should identify potentially broken measures"

    def test_sp_global_xpressfeed_volume(self, mock_sqlserver_spglobal):
        """Test handling of high-volume S&P Global data."""
        tables = mock_sqlserver_spglobal.tables

        # Verify high volume
        total_records = sum(len(records) for records in tables.values())
        assert total_records > 50000, f"Expected >50K records, got {total_records}"

        # Verify entity table
        entities = tables.get("gvkey_entity", [])
        assert len(entities) >= 5000, "Should have significant entity count"

        # Check for NULL gvkeys (intentional data quality issue)
        null_gvkeys = [e for e in entities if e.get("gvkey") is None]
        assert len(null_gvkeys) > 0, "Should have NULL gvkey records for testing"

    def test_orphan_foreign_key_detection(self, credit_risk_test_scenario):
        """Test detection of orphan foreign key references."""
        dq_issues = credit_risk_test_scenario["data_quality_issues"]

        orphans = dq_issues["orphan_fks"]
        assert len(orphans) == 3, "Should have 3 orphan FK records"

        # Verify orphan detection logic
        detected_orphans = self._detect_orphan_fks(orphans, valid_counterparties={"CP001", "CP002"})
        assert len(detected_orphans) == 3, "All records should be detected as orphans"

    def test_duplicate_record_detection(self, credit_risk_test_scenario):
        """Test detection of duplicate/near-duplicate records."""
        dq_issues = credit_risk_test_scenario["data_quality_issues"]

        duplicates = dq_issues["duplicates"]
        assert len(duplicates) == 4, "Should have 4 duplicate variants"

        # Test fuzzy matching
        potential_dupes = self._detect_fuzzy_duplicates(duplicates)
        assert len(potential_dupes) >= 3, "Should detect at least 3 as duplicates"

    def test_completeness_scoring(self, credit_risk_test_scenario):
        """Test the completeness scoring system."""
        # Simulate discovery result
        discovery_result = {
            "declared_sources": ["postgres_tableau", "sqlserver_spglobal", "sqlserver_legacy", "powerbi"],
            "discovered_sources": ["postgres_tableau", "sqlserver_spglobal", "sqlserver_legacy"],
            "failed_connections": ["powerbi"],  # Simulated failure
            "total_tables": 85,
            "mapped_tables": 72,
            "total_columns": 1358,
            "mapped_columns": 1180,
            "calculated_fields": [
                {"name": "Total Exposure", "formula": "SUM(...)", "calculation_type": "LOD_FIXED"},
                {"name": "EAD", "formula": "...", "calculation_type": "LOD_FIXED"},
                {"name": "Legacy Metric", "formula": "[DELETED_FIELD]", "calculation_type": "SIMPLE"}
            ],
            "broken_formula_references": ["Legacy Metric"],
            "calculation_mismatches": [
                {"metric": "Total Exposure", "sources": ["Excel", "SQL", "Tableau"]}
            ],
            "lineage_paths": [{"id": 1}, {"id": 2}, {"id": 3}, {"id": 4}, {"id": 5}],
            "complete_lineage_paths": [{"id": 1}, {"id": 2}, {"id": 3}],
            "lineage_gaps": [{"path_id": 4, "gap": "Missing transformation"}],
            "dq_checks_configured": 25,
            "dq_checks_executed": 20,
            "data_quality_issues": {
                "null_primary_keys": 15,
                "date_format_mismatches": 45,
                "duplicate_records": 8
            },
            "pii_columns_scanned": 1000,
            "pii_fields_detected": [
                {"column": "ssn", "pii_type": "SSN"},
                {"column": "email", "pii_type": "EMAIL"}
            ],
            "has_financial_data": True
        }

        scorer = CompletenessScorer()
        score = scorer.score_discovery(discovery_result)

        # Verify scoring
        assert 0 <= score.overall_score <= 100, "Score should be 0-100"
        assert len(score.critical_gaps) > 0, "Should identify critical gaps"
        assert len(score.recommendations) > 0, "Should provide recommendations"

        # Verify specific gap detection
        assert any("NULL primary key" in gap for gap in score.critical_gaps), \
            "Should flag NULL PK as critical"
        assert any("connection" in rec.lower() for rec in score.recommendations), \
            "Should recommend fixing connection issues"

    def test_cross_source_join_complexity(self, mock_sqlserver_spglobal, mock_sqlserver_legacy):
        """Test handling of complex cross-source joins."""
        # Get table counts
        spglobal_tables = len(mock_sqlserver_spglobal.tables)
        legacy_tables = len(mock_sqlserver_legacy.tables)

        # Simulate join complexity analysis
        join_analysis = self._analyze_join_complexity(
            mock_sqlserver_spglobal,
            mock_sqlserver_legacy
        )

        assert join_analysis["total_potential_joins"] > 0
        assert join_analysis["cross_source_joins"] > 0
        assert "circular_risk" in join_analysis

    def test_pii_detection_financial_data(self, mock_sqlserver_spglobal):
        """Test PII detection in financial data context."""
        # Financial data typically contains sensitive identifiers
        entities = mock_sqlserver_spglobal.tables.get("gvkey_entity", [])

        # Mock PII scanner
        pii_results = self._scan_for_pii(entities[:100])

        # Should flag potential PII in financial context
        assert "analysis_complete" in pii_results
        # Note: Our mock data doesn't have real PII columns, but scanner should complete

    # ==========================================================================
    # HELPER METHODS
    # ==========================================================================

    def _detect_null_pks(self, records: List[Dict]) -> int:
        """Detect records with NULL primary keys."""
        return sum(1 for r in records if r.get("counterparty_id") is None)

    def _detect_date_formats(self, records: List[Dict]) -> List[str]:
        """Detect different date formats in records."""
        formats = []
        for r in records:
            date_val = r.get("trade_date")
            if date_val is None:
                formats.append("NULL")
            elif "-" in str(date_val) and len(str(date_val)) == 10:
                if str(date_val)[4] == "-":
                    formats.append("ISO")
                else:
                    formats.append("EU")
            elif "/" in str(date_val):
                formats.append("US")
            elif "," in str(date_val):
                formats.append("LONG")
            else:
                formats.append("COMPACT")
        return list(set(formats))

    def _generate_reconciliation_report(self, metric_calcs: Dict) -> str:
        """Generate a reconciliation report for mismatched metrics."""
        report_lines = ["METRIC RECONCILIATION REPORT", "=" * 50]

        for source, calc in metric_calcs.items():
            report_lines.append(f"\n{source}:")
            report_lines.append(f"  Value: ${calc['total_exposure']:,.2f}")
            report_lines.append(f"  Formula: {calc['formula']}")
            report_lines.append(f"  Notes: {calc['notes']}")

        # Calculate variance
        values = [calc["total_exposure"] for calc in metric_calcs.values()]
        report_lines.append(f"\nVariance: ${max(values) - min(values):,.2f}")
        report_lines.append(f"Variance %: {(max(values) - min(values)) / min(values) * 100:.2f}%")

        return "\n".join(report_lines)

    def _detect_orphan_fks(self, records: List[Dict], valid_counterparties: set) -> List[Dict]:
        """Detect orphan foreign key references."""
        orphans = []
        for r in records:
            cp_id = r.get("counterparty_id", "")
            if cp_id not in valid_counterparties:
                orphans.append(r)
        return orphans

    def _detect_fuzzy_duplicates(self, records: List[Dict]) -> List[Dict]:
        """Detect fuzzy/near duplicates."""
        duplicates = []
        seen = {}

        for r in records:
            # Normalize key for comparison
            key = f"{r.get('trade_id', '').strip()}_{r.get('counterparty', '').lower()}"

            if key in seen:
                duplicates.append(r)
            else:
                seen[key] = r

        return duplicates

    def _analyze_join_complexity(self, source1, source2) -> Dict:
        """Analyze join complexity between sources."""
        tables1 = set(source1.tables.keys())
        tables2 = set(source2.tables.keys())

        # Find potential join points based on column naming
        join_points = []
        for t1 in tables1:
            for t2 in tables2:
                # Check for common column patterns
                cols1 = set(source1.tables[t1][0].keys()) if source1.tables[t1] else set()
                cols2 = set(source2.tables[t2][0].keys()) if source2.tables[t2] else set()
                common = cols1 & cols2
                if common:
                    join_points.append((t1, t2, list(common)))

        return {
            "total_potential_joins": len(join_points),
            "cross_source_joins": len(join_points),
            "join_points": join_points[:10],  # Sample
            "circular_risk": len(join_points) > 5  # High join count = circular risk
        }

    def _scan_for_pii(self, records: List[Dict]) -> Dict:
        """Mock PII scanner."""
        pii_patterns = {
            "ssn": ["ssn", "social_security", "ss_number"],
            "email": ["email", "e_mail", "email_address"],
            "phone": ["phone", "telephone", "mobile"],
            "tax_id": ["tax_id", "ein", "tin"]
        }

        detections = []
        if records:
            columns = records[0].keys()
            for col in columns:
                col_lower = col.lower()
                for pii_type, patterns in pii_patterns.items():
                    if any(p in col_lower for p in patterns):
                        detections.append({"column": col, "pii_type": pii_type})

        return {
            "analysis_complete": True,
            "columns_scanned": len(records[0].keys()) if records else 0,
            "records_sampled": len(records),
            "detections": detections
        }


class TestAgenticDiscoveryFlow:
    """Test the Agentic Discovery flow for credit risk scenario."""

    @pytest.fixture
    def mock_orchestrator(self):
        """Create mock orchestrator for testing."""
        orchestrator = MagicMock()
        orchestrator.execute = MagicMock(return_value={
            "status": "COMPLETED",
            "discovered_sources": 4,
            "calculated_fields": 15,
            "data_quality_issues": 23,
            "completeness_score": 72.5
        })
        return orchestrator

    def test_discovery_flow_execution(self, mock_orchestrator, credit_risk_test_scenario):
        """Test full discovery flow execution."""
        # Execute discovery
        result = mock_orchestrator.execute(
            use_case_id="UC_CREDIT_RISK_001",
            sources=credit_risk_test_scenario["sources"]
        )

        assert result["status"] == "COMPLETED"
        assert result["discovered_sources"] > 0

    def test_discovery_with_connection_failures(self, mock_orchestrator):
        """Test discovery handles connection failures gracefully."""
        # Simulate partial failure
        mock_orchestrator.execute.return_value = {
            "status": "PARTIAL",
            "discovered_sources": 3,
            "failed_connections": ["powerbi_legacy"],
            "error_message": "Connection timeout to Power BI"
        }

        result = mock_orchestrator.execute(use_case_id="UC_001")

        assert result["status"] == "PARTIAL"
        assert len(result["failed_connections"]) > 0

    def test_completeness_report_generation(self, credit_risk_test_scenario):
        """Test generation of completeness recommendation report."""
        # Create discovery result with known issues
        discovery_result = {
            "declared_sources": list(credit_risk_test_scenario["sources"].keys()),
            "discovered_sources": ["source_a", "source_b_1", "source_b_2"],
            "failed_connections": ["source_c"],
            "total_tables": credit_risk_test_scenario["complexity_factors"]["total_tables"],
            "mapped_tables": 65,
            "total_columns": credit_risk_test_scenario["complexity_factors"]["total_columns"],
            "mapped_columns": 1100,
            "calculated_fields": [
                {"name": f"Calc_{i}", "formula": "...", "calculation_type": "LOD_FIXED"}
                for i in range(credit_risk_test_scenario["complexity_factors"]["total_calculated_fields"])
            ],
            "broken_formula_references": ["cf_legacy_metric_006"],
            "calculation_mismatches": credit_risk_test_scenario["data_quality_issues"]["metric_mismatches"],
            "lineage_paths": [{"id": i} for i in range(20)],
            "complete_lineage_paths": [{"id": i} for i in range(14)],
            "lineage_gaps": [{"id": i} for i in range(6)],
            "dq_checks_configured": 30,
            "dq_checks_executed": 25,
            "data_quality_issues": {
                "null_primary_keys": 10,
                "date_format_mismatches": 250,
                "duplicate_records": 45,
                "orphan_fks": len(credit_risk_test_scenario["data_quality_issues"]["orphan_fks"])
            },
            "pii_columns_scanned": 1200,
            "pii_fields_detected": [
                {"column": "counterparty_tax_id", "pii_type": "TAX_ID"},
                {"column": "contact_email", "pii_type": "EMAIL"}
            ],
            "has_financial_data": True
        }

        scorer = CompletenessScorer()
        score = scorer.score_discovery(discovery_result)

        # Generate report
        report = self._generate_completeness_report(score, credit_risk_test_scenario)

        assert "COMPLETENESS RECOMMENDATION REPORT" in report
        assert "Credit Risk Analyst" in report
        assert score.overall_score > 0


    def _generate_completeness_report(self, score: CompletenessScore, scenario: Dict) -> str:
        """Generate formatted completeness recommendation report."""
        report = []
        report.append("=" * 80)
        report.append("COMPLETENESS RECOMMENDATION REPORT")
        report.append("=" * 80)
        report.append(f"\nPersona: {scenario['persona']}")
        report.append(f"Use Case: {scenario['use_case']}")
        report.append(f"Report Generated: {datetime.now().isoformat()}")

        report.append("\n" + "-" * 40)
        report.append("OVERALL SCORE")
        report.append("-" * 40)
        report.append(f"\n  Overall Completeness: {score.overall_score:.1f}%")

        # Score interpretation
        if score.overall_score >= 80:
            status = "READY FOR REVIEW"
        elif score.overall_score >= 60:
            status = "NEEDS ATTENTION"
        else:
            status = "CRITICAL GAPS"
        report.append(f"  Status: {status}")

        report.append("\n" + "-" * 40)
        report.append("DIMENSION SCORES")
        report.append("-" * 40)
        for dim, dim_score in score.dimension_scores.items():
            indicator = "✓" if dim_score >= 70 else "⚠" if dim_score >= 50 else "✗"
            report.append(f"  {indicator} {dim.replace('_', ' ').title()}: {dim_score:.1f}%")

        if score.critical_gaps:
            report.append("\n" + "-" * 40)
            report.append("CRITICAL GAPS")
            report.append("-" * 40)
            for gap in score.critical_gaps:
                report.append(f"  ✗ {gap}")

        if score.warnings:
            report.append("\n" + "-" * 40)
            report.append("WARNINGS")
            report.append("-" * 40)
            for warning in score.warnings:
                report.append(f"  ⚠ {warning}")

        report.append("\n" + "-" * 40)
        report.append("RECOMMENDATIONS")
        report.append("-" * 40)
        for i, rec in enumerate(score.recommendations, 1):
            report.append(f"  {i}. {rec}")

        report.append("\n" + "-" * 40)
        report.append("METADATA COVERAGE")
        report.append("-" * 40)
        coverage = score.metadata_coverage
        report.append(f"  Sources: {coverage['sources']['discovered']}/{coverage['sources']['declared']} discovered")
        report.append(f"  Tables: {coverage['schema']['mapped_tables']}/{coverage['schema']['tables']} mapped")
        report.append(f"  Columns: {coverage['schema']['mapped_columns']}/{coverage['schema']['columns']} mapped")
        report.append(f"  Calculated Fields: {coverage['business_logic']['calculated_fields']} total")
        report.append(f"    - LOD Expressions: {coverage['business_logic']['lod_expressions']}")
        report.append(f"    - DAX Measures: {coverage['business_logic']['dax_measures']}")
        report.append(f"  Data Quality Issues: {coverage['data_quality']['issues_found']}")
        report.append(f"  PII Fields Detected: {coverage['pii']['fields_detected']}")

        report.append("\n" + "=" * 80)
        report.append("END OF REPORT")
        report.append("=" * 80)

        return "\n".join(report)


# =============================================================================
# PERFORMANCE STRESS TESTS
# =============================================================================

class TestPerformanceStress:
    """Performance stress tests for high-volume scenarios."""

    @pytest.mark.slow
    def test_large_volume_entity_processing(self, mock_sqlserver_spglobal):
        """Test processing of large entity volumes."""
        entities = mock_sqlserver_spglobal.tables.get("gvkey_entity", [])

        start_time = time.time()

        # Process all entities
        processed = 0
        null_gvkeys = 0
        for entity in entities:
            processed += 1
            if entity.get("gvkey") is None:
                null_gvkeys += 1

        elapsed = time.time() - start_time

        assert processed >= 5000, f"Should process 5000+ entities, got {processed}"
        assert elapsed < 5.0, f"Processing should complete in <5s, took {elapsed:.2f}s"
        assert null_gvkeys > 0, "Should find NULL gvkeys"

    @pytest.mark.slow
    def test_large_volume_security_processing(self, mock_sqlserver_spglobal):
        """Test processing of large security volumes."""
        securities = mock_sqlserver_spglobal.tables.get("security_master", [])

        start_time = time.time()

        # Process with validation
        valid = 0
        invalid = 0
        for sec in securities:
            if sec.get("gvkey") and sec.get("security_id"):
                valid += 1
            else:
                invalid += 1

        elapsed = time.time() - start_time

        assert valid + invalid >= 15000, "Should process 15000+ securities"
        assert elapsed < 10.0, f"Processing should complete in <10s, took {elapsed:.2f}s"

    @pytest.mark.slow
    def test_completeness_scoring_performance(self, credit_risk_test_scenario):
        """Test completeness scoring performance."""
        # Create large discovery result
        discovery_result = {
            "declared_sources": ["s1", "s2", "s3", "s4"],
            "discovered_sources": ["s1", "s2", "s3"],
            "failed_connections": ["s4"],
            "total_tables": 500,
            "mapped_tables": 450,
            "total_columns": 10000,
            "mapped_columns": 9200,
            "calculated_fields": [
                {"name": f"calc_{i}", "formula": "...", "calculation_type": "LOD_FIXED"}
                for i in range(500)
            ],
            "broken_formula_references": [f"calc_{i}" for i in range(50)],
            "calculation_mismatches": [{"metric": f"m_{i}"} for i in range(20)],
            "lineage_paths": [{"id": i} for i in range(1000)],
            "complete_lineage_paths": [{"id": i} for i in range(750)],
            "lineage_gaps": [{"id": i} for i in range(250)],
            "dq_checks_configured": 100,
            "dq_checks_executed": 95,
            "data_quality_issues": {
                "null_primary_keys": 100,
                "date_format_mismatches": 500,
                "duplicate_records": 200
            },
            "pii_columns_scanned": 9000,
            "pii_fields_detected": [
                {"column": f"pii_{i}", "pii_type": "EMAIL"} for i in range(100)
            ],
            "has_financial_data": True
        }

        start_time = time.time()

        scorer = CompletenessScorer()
        score = scorer.score_discovery(discovery_result)

        elapsed = time.time() - start_time

        assert elapsed < 2.0, f"Scoring should complete in <2s, took {elapsed:.2f}s"
        assert 0 <= score.overall_score <= 100


# =============================================================================
# RUN CONFIGURATION
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short", "-m", "not slow"])
