"""
NiData Stress Test Configuration
Credit Risk Analyst Worst-Case Scenario Testing

This module provides pytest fixtures for stress testing with:
- Mocked PostgreSQL (Tableau metadata, S&P Global exposure)
- Mocked SQL Server instances (legacy systems with complex joins)
- Mocked Power BI metadata (legacy reporting)
- Intentionally poor data quality scenarios
"""

import pytest
import json
import uuid
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Generator
from dataclasses import dataclass, field, asdict
from unittest.mock import MagicMock, patch
from decimal import Decimal
import hashlib


# =============================================================================
# DATA QUALITY ISSUES - Intentional Problems
# =============================================================================

class DataQualityIssues:
    """Factory for generating intentionally problematic data."""

    @staticmethod
    def null_primary_key() -> Dict[str, Any]:
        """Generate record with NULL primary key."""
        return {
            "counterparty_id": None,  # NULL PK - violation
            "counterparty_name": "Acme Corp",
            "exposure_amount": 1500000.00
        }

    @staticmethod
    def date_format_mismatch() -> List[Dict[str, Any]]:
        """Generate records with inconsistent date formats."""
        return [
            {"trade_date": "2025-01-15", "format": "ISO"},
            {"trade_date": "01/15/2025", "format": "US"},
            {"trade_date": "15-01-2025", "format": "EU"},
            {"trade_date": "Jan 15, 2025", "format": "LONG"},
            {"trade_date": "20250115", "format": "COMPACT"},
            {"trade_date": None, "format": "NULL"},
        ]

    @staticmethod
    def metric_calculation_mismatch() -> Dict[str, Dict]:
        """Generate same metric calculated differently across sources."""
        base_exposure = 10000000.00

        return {
            "excel_calculation": {
                "total_exposure": base_exposure * 1.05,  # With 5% buffer
                "formula": "=SUM(exposure) * 1.05",
                "notes": "Includes management buffer"
            },
            "sql_calculation": {
                "total_exposure": base_exposure,  # Raw sum
                "formula": "SUM(exposure_amount)",
                "notes": "Direct aggregation"
            },
            "tableau_lod": {
                "total_exposure": base_exposure * 0.98,  # After netting
                "formula": "{FIXED [Region] : SUM([Exposure]) - SUM([Collateral])}",
                "notes": "Net exposure after collateral"
            },
            "powerbi_dax": {
                "total_exposure": base_exposure * 1.02,  # With FX adjustment
                "formula": "SUMX(Exposures, [Amount] * [FXRate])",
                "notes": "FX-adjusted exposure"
            }
        }

    @staticmethod
    def orphan_foreign_keys() -> List[Dict[str, Any]]:
        """Generate records with orphan FK references."""
        return [
            {"trade_id": "T001", "counterparty_id": "CP_DELETED_001"},
            {"trade_id": "T002", "counterparty_id": "CP_NEVER_EXISTED"},
            {"trade_id": "T003", "counterparty_id": ""},  # Empty string
        ]

    @staticmethod
    def duplicate_records() -> List[Dict[str, Any]]:
        """Generate duplicate records with slight variations."""
        base = {
            "trade_id": "T100",
            "counterparty": "Global Finance Ltd",
            "amount": 5000000.00,
            "trade_date": "2025-01-15"
        }
        return [
            {**base},  # Original
            {**base, "amount": 5000000.01},  # Penny difference
            {**base, "counterparty": "Global Finance LTD"},  # Case difference
            {**base, "trade_id": "T100 "},  # Trailing space
        ]


# =============================================================================
# MOCK DATABASE FIXTURES
# =============================================================================

@dataclass
class MockTableauRepository:
    """Mock Tableau PostgreSQL Repository (port 8060)."""

    workbooks: List[Dict] = field(default_factory=list)
    datasources: List[Dict] = field(default_factory=list)
    calculated_fields: List[Dict] = field(default_factory=list)
    views: List[Dict] = field(default_factory=list)

    def __post_init__(self):
        self._generate_credit_risk_metadata()

    def _generate_credit_risk_metadata(self):
        """Generate Credit Risk specific Tableau metadata."""
        # Workbooks
        self.workbooks = [
            {
                "id": "wb_credit_exposure_001",
                "name": "Credit Exposure Dashboard",
                "project_name": "Credit Risk Analytics",
                "owner_name": "risk.analyst@company.com",
                "created_at": "2024-06-15T10:00:00Z",
                "updated_at": "2025-01-20T14:30:00Z",
                "size": 15728640,  # 15MB
                "view_count": 1250
            },
            {
                "id": "wb_counterparty_risk_002",
                "name": "Counterparty Risk Monitor",
                "project_name": "Credit Risk Analytics",
                "owner_name": "credit.manager@company.com",
                "created_at": "2024-03-01T09:00:00Z",
                "updated_at": "2025-01-18T11:20:00Z",
                "size": 8388608,
                "view_count": 890
            },
            {
                "id": "wb_sp_global_exposure_003",
                "name": "S&P Global Market Intelligence",
                "project_name": "External Data",
                "owner_name": "data.analyst@company.com",
                "created_at": "2024-09-01T08:00:00Z",
                "updated_at": "2025-01-19T16:45:00Z",
                "size": 25165824,  # 24MB - large
                "view_count": 2100
            }
        ]

        # Datasources with S&P Global feed simulation
        self.datasources = [
            {
                "id": "ds_internal_exposure_001",
                "name": "Internal Credit Exposure",
                "workbook_id": "wb_credit_exposure_001",
                "connection_type": "postgres",
                "server": "credit-db.internal.company.com",
                "database": "credit_risk",
                "schema": "exposure",
                "is_certified": True,
                "table_count": 12,
                "column_count": 156
            },
            {
                "id": "ds_sp_xpressfeed_002",
                "name": "S&P Global Xpressfeed",
                "workbook_id": "wb_sp_global_exposure_003",
                "connection_type": "sqlserver",
                "server": "spglobal-feed.company.com",
                "database": "sp_market_intelligence",
                "schema": "xpressfeed",
                "is_certified": True,
                "table_count": 45,
                "column_count": 890  # High complexity
            },
            {
                "id": "ds_legacy_sql_003",
                "name": "Legacy Trade System",
                "workbook_id": "wb_counterparty_risk_002",
                "connection_type": "sqlserver",
                "server": "legacy-trades.internal.company.com",
                "database": "trade_capture",
                "schema": "dbo",
                "is_certified": False,  # Not certified - risk flag
                "table_count": 28,
                "column_count": 312
            }
        ]

        # Complex calculated fields with LOD expressions
        self.calculated_fields = [
            {
                "id": "cf_total_exposure_001",
                "datasource_id": "ds_internal_exposure_001",
                "name": "Total Counterparty Exposure",
                "caption": "Total Exposure ($M)",
                "formula": "{FIXED [Counterparty ID] : SUM([Gross Exposure]) - SUM([Collateral Value])}",
                "calculation_type": "LOD_FIXED",
                "data_type": "REAL",
                "referenced_fields": ["Counterparty ID", "Gross Exposure", "Collateral Value"]
            },
            {
                "id": "cf_exposure_at_default_002",
                "datasource_id": "ds_internal_exposure_001",
                "name": "Exposure at Default (EAD)",
                "caption": "EAD",
                "formula": """{FIXED [Counterparty ID], [Product Type] :
                    SUM([Current Exposure]) +
                    ([Credit Conversion Factor] * ([Commitment] - [Drawn Amount]))
                }""",
                "calculation_type": "LOD_FIXED",
                "data_type": "REAL",
                "referenced_fields": ["Counterparty ID", "Product Type", "Current Exposure",
                                     "Credit Conversion Factor", "Commitment", "Drawn Amount"]
            },
            {
                "id": "cf_sp_credit_score_003",
                "datasource_id": "ds_sp_xpressfeed_002",
                "name": "S&P Credit Score Weighted",
                "caption": "Weighted Credit Score",
                "formula": """{INCLUDE [Sector], [Region] :
                    SUMPRODUCT([Exposure], [SP_Credit_Score]) / SUM([Exposure])
                }""",
                "calculation_type": "LOD_INCLUDE",
                "data_type": "REAL",
                "referenced_fields": ["Sector", "Region", "Exposure", "SP_Credit_Score"]
            },
            {
                "id": "cf_expected_loss_004",
                "datasource_id": "ds_internal_exposure_001",
                "name": "Expected Loss",
                "caption": "Expected Loss ($)",
                "formula": "[Exposure at Default] * [Probability of Default] * [Loss Given Default]",
                "calculation_type": "SIMPLE",
                "data_type": "REAL",
                "referenced_fields": ["Exposure at Default", "Probability of Default", "Loss Given Default"]
            },
            {
                "id": "cf_var_95_005",
                "datasource_id": "ds_internal_exposure_001",
                "name": "Value at Risk 95%",
                "caption": "VaR (95%)",
                "formula": "PERCENTILE([Daily PnL], 0.05) * -1 * SQRT(10)",  # 10-day VaR
                "calculation_type": "TABLE_CALC",
                "data_type": "REAL",
                "referenced_fields": ["Daily PnL"]
            },
            # Problematic calculated field - references deleted field
            {
                "id": "cf_legacy_metric_006",
                "datasource_id": "ds_legacy_sql_003",
                "name": "Legacy Risk Metric",
                "caption": "Legacy Metric",
                "formula": "[DELETED_FIELD_2023] + [Current Exposure]",  # References deleted field
                "calculation_type": "SIMPLE",
                "data_type": "REAL",
                "referenced_fields": ["DELETED_FIELD_2023", "Current Exposure"]
            }
        ]


@dataclass
class MockSQLServerInstance:
    """Mock SQL Server instance with complex joins."""

    instance_name: str
    tables: Dict[str, List[Dict]] = field(default_factory=dict)
    views: Dict[str, str] = field(default_factory=dict)

    def generate_xpressfeed_schema(self):
        """Generate S&P Global Xpressfeed-like schema."""
        # Core entity tables
        self.tables["gvkey_entity"] = self._generate_entities(5000)
        self.tables["security_master"] = self._generate_securities(15000)
        self.tables["credit_ratings"] = self._generate_ratings(20000)
        self.tables["financial_data"] = self._generate_financials(50000)

        # Complex join views
        self.views["v_credit_exposure_summary"] = """
        SELECT
            e.gvkey,
            e.company_name,
            e.country_code,
            s.security_id,
            s.security_type,
            cr.rating_agency,
            cr.credit_rating,
            cr.rating_date,
            fd.total_debt,
            fd.total_assets,
            fd.revenue,
            -- Calculated fields with business logic
            CASE
                WHEN fd.total_assets > 0 THEN fd.total_debt / fd.total_assets
                ELSE NULL
            END AS debt_to_assets,
            CASE
                WHEN cr.credit_rating IN ('AAA', 'AA+', 'AA', 'AA-') THEN 'Investment Grade'
                WHEN cr.credit_rating IN ('A+', 'A', 'A-', 'BBB+', 'BBB', 'BBB-') THEN 'Investment Grade'
                ELSE 'High Yield'
            END AS rating_category
        FROM gvkey_entity e
        LEFT JOIN security_master s ON e.gvkey = s.gvkey
        LEFT JOIN credit_ratings cr ON e.gvkey = cr.gvkey
        LEFT JOIN financial_data fd ON e.gvkey = fd.gvkey
        WHERE e.is_active = 1
        """

    def _generate_entities(self, count: int) -> List[Dict]:
        """Generate mock company entities."""
        countries = ['US', 'GB', 'DE', 'JP', 'FR', 'CN', 'CA', 'AU']
        sectors = ['Financial', 'Technology', 'Healthcare', 'Energy', 'Consumer', 'Industrial']

        entities = []
        for i in range(count):
            # Introduce data quality issues
            gvkey = None if i % 500 == 0 else f"GV{i:06d}"  # NULL every 500th record

            entities.append({
                "gvkey": gvkey,
                "company_name": f"Company_{i}" if i % 100 != 0 else f"Company_{i}  ",  # Trailing spaces
                "country_code": random.choice(countries),
                "sector": random.choice(sectors),
                "is_active": 1 if i % 50 != 0 else 0,
                "created_date": (datetime.now() - timedelta(days=random.randint(1, 3650))).isoformat()
            })
        return entities

    def _generate_securities(self, count: int) -> List[Dict]:
        """Generate mock securities."""
        security_types = ['EQUITY', 'BOND', 'PREFERRED', 'CONVERTIBLE', 'CDS']

        securities = []
        for i in range(count):
            securities.append({
                "security_id": f"SEC{i:08d}",
                "gvkey": f"GV{random.randint(0, 4999):06d}" if i % 200 != 0 else "GV_ORPHAN",  # Orphan FK
                "security_type": random.choice(security_types),
                "isin": f"US{random.randint(100000000, 999999999):09d}" if i % 10 != 0 else None,
                "cusip": f"{random.randint(100000000, 999999999)}" if i % 15 != 0 else "",
                "issue_date": (datetime.now() - timedelta(days=random.randint(1, 7300))).strftime(
                    "%Y-%m-%d" if i % 3 != 0 else "%m/%d/%Y"  # Mixed date formats
                )
            })
        return securities

    def _generate_ratings(self, count: int) -> List[Dict]:
        """Generate mock credit ratings."""
        agencies = ['S&P', 'Moodys', 'Fitch']
        ratings = ['AAA', 'AA+', 'AA', 'AA-', 'A+', 'A', 'A-',
                  'BBB+', 'BBB', 'BBB-', 'BB+', 'BB', 'BB-',
                  'B+', 'B', 'B-', 'CCC+', 'CCC', 'CCC-', 'D']

        rating_records = []
        for i in range(count):
            rating_records.append({
                "rating_id": f"RT{i:08d}",
                "gvkey": f"GV{random.randint(0, 4999):06d}",
                "rating_agency": random.choice(agencies),
                "credit_rating": random.choice(ratings),
                "rating_date": (datetime.now() - timedelta(days=random.randint(1, 365))).isoformat(),
                "outlook": random.choice(['Stable', 'Positive', 'Negative', 'Watch', None])
            })
        return rating_records

    def _generate_financials(self, count: int) -> List[Dict]:
        """Generate mock financial data with calculation mismatches."""
        financials = []
        for i in range(count):
            total_assets = random.uniform(100000, 10000000000)
            total_debt = random.uniform(0, total_assets * 0.8)
            revenue = random.uniform(10000, total_assets * 0.5)

            financials.append({
                "financial_id": f"FIN{i:08d}",
                "gvkey": f"GV{random.randint(0, 4999):06d}",
                "fiscal_year": random.randint(2020, 2025),
                "fiscal_quarter": random.randint(1, 4) if i % 10 != 0 else None,  # NULL quarters
                "total_assets": total_assets,
                "total_debt": total_debt,
                "revenue": revenue,
                "net_income": random.uniform(-revenue * 0.2, revenue * 0.3),
                "data_source": random.choice(['ANNUAL', 'QUARTERLY', 'ESTIMATED']),
                # Intentionally inconsistent: sometimes stored as string
                "reporting_currency": 'USD' if i % 5 != 0 else random.choice(['EUR', 'GBP', 'JPY'])
            })
        return financials


@dataclass
class MockPowerBIMetadata:
    """Mock Power BI metadata for legacy reporting."""

    datasets: List[Dict] = field(default_factory=list)
    measures: List[Dict] = field(default_factory=list)
    tables: List[Dict] = field(default_factory=list)
    relationships: List[Dict] = field(default_factory=list)

    def __post_init__(self):
        self._generate_legacy_credit_reporting()

    def _generate_legacy_credit_reporting(self):
        """Generate legacy credit reporting Power BI metadata."""
        self.datasets = [
            {
                "id": "pbi_legacy_credit_001",
                "name": "Legacy Credit Dashboard",
                "workspace": "Credit Risk Legacy",
                "created_date": "2022-03-15T10:00:00Z",
                "modified_date": "2024-12-01T09:30:00Z",  # Old, not recently updated
                "is_refreshable": False,  # Static dataset - risk flag
                "configured_by": "former.employee@company.com"  # Former employee
            },
            {
                "id": "pbi_excel_import_002",
                "name": "Excel Exposure Upload",
                "workspace": "Credit Risk Legacy",
                "created_date": "2023-06-01T08:00:00Z",
                "modified_date": "2025-01-15T14:00:00Z",
                "is_refreshable": True,
                "configured_by": "analyst@company.com"
            }
        ]

        # DAX measures with calculation differences
        self.measures = [
            {
                "id": "dax_total_exposure_001",
                "dataset_id": "pbi_legacy_credit_001",
                "name": "Total Exposure",
                "table_name": "Exposures",
                "expression": "SUM(Exposures[Amount]) * 1.05",  # 5% buffer - DIFFERENT from SQL
                "format_string": "$#,##0.00",
                "description": "Total exposure with 5% management buffer"
            },
            {
                "id": "dax_net_exposure_002",
                "dataset_id": "pbi_legacy_credit_001",
                "name": "Net Exposure",
                "table_name": "Exposures",
                "expression": """
                CALCULATE(
                    SUM(Exposures[Amount]),
                    FILTER(
                        Exposures,
                        Exposures[Status] <> "Closed"
                    )
                ) - SUM(Collateral[Value])
                """,
                "format_string": "$#,##0.00",
                "description": "Net exposure after collateral"
            },
            {
                "id": "dax_pd_weighted_003",
                "dataset_id": "pbi_legacy_credit_001",
                "name": "Weighted PD",
                "table_name": "Counterparties",
                "expression": """
                SUMX(
                    Counterparties,
                    Counterparties[Exposure] * Counterparties[PD]
                ) / SUM(Counterparties[Exposure])
                """,
                "format_string": "0.00%",
                "description": "Exposure-weighted probability of default"
            },
            # Measure referencing deleted table
            {
                "id": "dax_legacy_metric_004",
                "dataset_id": "pbi_legacy_credit_001",
                "name": "Legacy Limit Utilization",
                "table_name": "LegacyLimits",  # Table may be deleted
                "expression": "SUM(LegacyLimits[Used]) / SUM(LegacyLimits[Approved])",
                "format_string": "0.0%",
                "description": "Legacy limit utilization - MAY BE BROKEN"
            }
        ]

        # Tables with relationship issues
        self.tables = [
            {"id": "tbl_exposures", "name": "Exposures", "row_count": 125000},
            {"id": "tbl_counterparties", "name": "Counterparties", "row_count": 8500},
            {"id": "tbl_collateral", "name": "Collateral", "row_count": 45000},
            {"id": "tbl_legacy_limits", "name": "LegacyLimits", "row_count": 0},  # Empty table
        ]

        self.relationships = [
            {
                "from_table": "Exposures",
                "from_column": "CounterpartyID",
                "to_table": "Counterparties",
                "to_column": "ID",
                "is_active": True,
                "cross_filter_direction": "Both"
            },
            {
                "from_table": "Collateral",
                "from_column": "ExposureID",
                "to_table": "Exposures",
                "to_column": "ID",
                "is_active": True,
                "cross_filter_direction": "Single"
            },
            # Broken relationship
            {
                "from_table": "LegacyLimits",
                "from_column": "EntityCode",
                "to_table": "Counterparties",
                "to_column": "LegacyCode",  # Column may not exist
                "is_active": False,  # Inactive due to issues
                "cross_filter_direction": "Single"
            }
        ]


# =============================================================================
# PYTEST FIXTURES
# =============================================================================

@pytest.fixture
def data_quality_issues():
    """Fixture providing data quality issue generators."""
    return DataQualityIssues()


@pytest.fixture
def mock_tableau_repository():
    """Fixture providing mocked Tableau PostgreSQL repository."""
    return MockTableauRepository()


@pytest.fixture
def mock_sqlserver_spglobal():
    """Fixture providing mocked S&P Global SQL Server."""
    instance = MockSQLServerInstance(instance_name="spglobal-feed")
    instance.generate_xpressfeed_schema()
    return instance


@pytest.fixture
def mock_sqlserver_legacy():
    """Fixture providing mocked legacy SQL Server."""
    instance = MockSQLServerInstance(instance_name="legacy-trades")
    # Add legacy-specific data with more quality issues
    instance.tables["trade_history"] = [
        {
            "trade_id": f"T{i:06d}" if i % 100 != 0 else None,  # More NULL PKs
            "counterparty": f"CP{random.randint(1, 1000):04d}",
            "gvkey": f"GV{random.randint(0, 4999):06d}" if i % 50 != 0 else None,  # S&P Global join key
            "amount": random.uniform(10000, 50000000),
            "trade_date": (datetime.now() - timedelta(days=random.randint(1, 3650))).strftime(
                random.choice(["%Y-%m-%d", "%m/%d/%Y", "%d-%m-%Y", "%Y%m%d"])  # Mixed formats
            ),
            "status": random.choice(['ACTIVE', 'CLOSED', 'PENDING', None, ''])  # NULL and empty statuses
        }
        for i in range(25000)
    ]
    return instance


@pytest.fixture
def mock_powerbi_metadata():
    """Fixture providing mocked Power BI metadata."""
    return MockPowerBIMetadata()


@pytest.fixture
def credit_risk_test_scenario(
    mock_tableau_repository,
    mock_sqlserver_spglobal,
    mock_sqlserver_legacy,
    mock_powerbi_metadata,
    data_quality_issues
):
    """
    Complete Credit Risk Analyst test scenario fixture.

    Combines all mock data sources with intentional data quality issues.
    """
    return {
        "persona": "Credit Risk Analyst",
        "use_case": "Cross-Source Exposure Calculation",
        "sources": {
            "source_a": {
                "type": "postgres",
                "description": "Tableau Report Metadata + S&P Global Exposure",
                "data": mock_tableau_repository
            },
            "source_b_1": {
                "type": "sqlserver",
                "description": "S&P Global Xpressfeed",
                "data": mock_sqlserver_spglobal
            },
            "source_b_2": {
                "type": "sqlserver",
                "description": "Legacy Trade System",
                "data": mock_sqlserver_legacy
            },
            "source_c": {
                "type": "powerbi",
                "description": "Legacy Reporting",
                "data": mock_powerbi_metadata
            }
        },
        "data_quality_issues": {
            "null_pks": data_quality_issues.null_primary_key(),
            "date_mismatches": data_quality_issues.date_format_mismatch(),
            "metric_mismatches": data_quality_issues.metric_calculation_mismatch(),
            "orphan_fks": data_quality_issues.orphan_foreign_keys(),
            "duplicates": data_quality_issues.duplicate_records()
        },
        "complexity_factors": {
            "total_tables": 85,
            "total_columns": 1358,
            "total_calculated_fields": 45,
            "cross_source_joins": 12,
            "circular_dependencies": 2,
            "deleted_references": 3
        }
    }


@pytest.fixture
def mock_db_connections():
    """Fixture providing mocked database connections."""

    class MockCursor:
        def __init__(self, data: List[Dict]):
            self._data = data
            self._index = 0

        def execute(self, query: str, params=None):
            pass

        def fetchall(self):
            return self._data

        def fetchone(self):
            if self._index < len(self._data):
                result = self._data[self._index]
                self._index += 1
                return result
            return None

        def close(self):
            pass

    class MockConnection:
        def __init__(self, data: Dict[str, List[Dict]]):
            self._data = data

        def cursor(self):
            return MockCursor(list(self._data.values())[0] if self._data else [])

        def close(self):
            pass

    return {
        "postgres": MockConnection,
        "sqlserver": MockConnection
    }
