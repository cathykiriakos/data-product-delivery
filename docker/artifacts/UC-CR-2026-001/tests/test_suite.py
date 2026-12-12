"""
Auto-Generated Test Suite for Use Case: UC-CR-2026-001
Generated: 2026-03-13 21:40:07
Framework: pytest
"""

import pytest
from datetime import datetime, date
from decimal import Decimal


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def spark_session():
    """Create or get a Spark session for testing."""
    try:
        from pyspark.sql import SparkSession
        return SparkSession.builder.appName("test").getOrCreate()
    except ImportError:
        pytest.skip('PySpark not available')


# ---------------------------------------------------------------------------
# Data Quality Tests
# ---------------------------------------------------------------------------

class TestDataQuality:
    """Data quality tests for UC-CR-2026-001."""

    def test_trade_id_not_null(self, spark_session):
        """DQ Rule: Trade ID Not Null [CRITICAL]"""
        sql = '''SELECT COUNT(*) FROM raw_trades WHERE trade_id IS NULL'''
        result = spark_session.sql(sql)
        violations = result.count()
        assert violations == 0, (
            f"DQ rule \"Trade ID Not Null\": {violations} violations found"
        )

    def test_trade_id_uniqueness(self, spark_session):
        """DQ Rule: Trade ID Uniqueness [CRITICAL]"""
        sql = '''SELECT trade_id FROM raw_trades GROUP BY trade_id HAVING COUNT(*) > 1'''
        result = spark_session.sql(sql)
        violations = result.count()
        assert violations == 0, (
            f"DQ rule \"Trade ID Uniqueness\": {violations} violations found"
        )

    def test_counterparty_fk_validity(self, spark_session):
        """DQ Rule: Counterparty FK Validity [HIGH]"""
        sql = '''SELECT COUNT(*) FROM raw_trades t LEFT JOIN raw_counterparties c ON t.counterparty_id = c.counterparty_id WHERE c.counterparty_id IS NULL'''
        result = spark_session.sql(sql)
        violations = result.count()
        assert violations == 0, (
            f"DQ rule \"Counterparty FK Validity\": {violations} violations found"
        )

    def test_trade_date_format(self, spark_session):
        """DQ Rule: Trade Date Format [HIGH]"""
        sql = '''SELECT COUNT(*) FROM raw_trades WHERE TRY_CAST(trade_date AS DATE) IS NULL'''
        result = spark_session.sql(sql)
        violations = result.count()
        assert violations == 0, (
            f"DQ rule \"Trade Date Format\": {violations} violations found"
        )

    def test_notional_value_range(self, spark_session):
        """DQ Rule: Notional Value Range [MEDIUM]"""
        sql = '''SELECT COUNT(*) FROM raw_trades WHERE notional_value <= 0 OR notional_value > 1000000000'''
        result = spark_session.sql(sql)
        violations = result.count()
        assert violations == 0, (
            f"DQ rule \"Notional Value Range\": {violations} violations found"
        )

    def test_counterparty_id_not_null(self, spark_session):
        """DQ Rule: Counterparty ID Not Null [CRITICAL]"""
        sql = '''SELECT COUNT(*) FROM raw_counterparties WHERE counterparty_id IS NULL'''
        result = spark_session.sql(sql)
        violations = result.count()
        assert violations == 0, (
            f"DQ rule \"Counterparty ID Not Null\": {violations} violations found"
        )

    def test_credit_rating_valid(self, spark_session):
        """DQ Rule: Credit Rating Valid [MEDIUM]"""
        sql = '''SELECT COUNT(*) FROM dim_counterparty WHERE credit_rating NOT RLIKE rating_pattern'''
        result = spark_session.sql(sql)
        violations = result.count()
        assert violations == 0, (
            f"DQ rule \"Credit Rating Valid\": {violations} violations found"
        )

    def test_duplicate_trade_detection(self, spark_session):
        """DQ Rule: Duplicate Trade Detection [HIGH]"""
        sql = '''SELECT trade_date and counterparty_id and security_id and quantity and price and COUNT(*) as cnt FROM raw_trades GROUP BY all HAVING COUNT(*) > 1'''
        result = spark_session.sql(sql)
        violations = result.count()
        assert violations == 0, (
            f"DQ rule \"Duplicate Trade Detection\": {violations} violations found"
        )

    def test_exposure_reconciliation(self, spark_session):
        """DQ Rule: Exposure Reconciliation [HIGH]"""
        sql = '''SELECT ABS(SUM(exposure_diff)) / NULLIF(SUM(total_exposure) and 0) * 100 AS variance_pct FROM fact_credit_exposure'''
        result = spark_session.sql(sql)
        violations = result.count()
        assert violations == 0, (
            f"DQ rule \"Exposure Reconciliation\": {violations} violations found"
        )

    def test_data_freshness_check(self, spark_session):
        """DQ Rule: Data Freshness Check [MEDIUM]"""
        sql = '''SELECT COUNT(*) FROM raw_trades WHERE TIMESTAMPDIFF(HOUR and trade_date and _load_timestamp) > 4'''
        result = spark_session.sql(sql)
        violations = result.count()
        assert violations == 0, (
            f"DQ rule \"Data Freshness Check\": {violations} violations found"
        )

    def test_lei_format_validation(self, spark_session):
        """DQ Rule: LEI Format Validation [LOW]"""
        sql = '''SELECT COUNT(*) FROM dim_counterparty WHERE lei NOT RLIKE lei_pattern'''
        result = spark_session.sql(sql)
        violations = result.count()
        assert violations == 0, (
            f"DQ rule \"LEI Format Validation\": {violations} violations found"
        )

    def test_utilization_calculation(self, spark_session):
        """DQ Rule: Utilization Calculation [HIGH]"""
        sql = '''SELECT COUNT(*) FROM fact_credit_exposure WHERE utilization_pct > 200'''
        result = spark_session.sql(sql)
        violations = result.count()
        assert violations == 0, (
            f"DQ rule \"Utilization Calculation\": {violations} violations found"
        )


# ---------------------------------------------------------------------------
# Pipeline Validation Tests
# ---------------------------------------------------------------------------

class TestPipelineValidation:
    """Validate ETL pipeline transformations."""

    def test_test_bronze_ingestion_row_count(self, spark_session):
        """Verify row count for bronze_ingestion pipeline"""
        sql = '''SELECT COUNT(*) as cnt FROM bronze_layer.* WHERE _processed_ts >= CURRENT_DATE'''
        result = spark_session.sql(sql)
        assert result.count() > 0

    def test_test_silver_transformation_row_count(self, spark_session):
        """Verify row count for silver_transformation pipeline"""
        sql = '''SELECT COUNT(*) as cnt FROM silver_layer.* WHERE _processed_ts >= CURRENT_DATE'''
        result = spark_session.sql(sql)
        assert result.count() > 0

    def test_test_gold_aggregation_row_count(self, spark_session):
        """Verify row count for gold_aggregation pipeline"""
        sql = '''SELECT COUNT(*) as cnt FROM gold_layer.* WHERE _processed_ts >= CURRENT_DATE'''
        result = spark_session.sql(sql)
        assert result.count() > 0
