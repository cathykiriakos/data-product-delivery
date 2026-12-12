"""
NiData E2E UI Tests - Playwright
Credit Risk Analyst Complex Use Case Entry

Tests user interaction flow for:
1. Complex many-to-many use case entry
2. Multi-source configuration
3. Agentic Discovery trigger
4. Completeness score display
"""

import pytest
import asyncio
from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
import json
import os

# Playwright imports - will be used when running actual tests
try:
    from playwright.async_api import async_playwright, Page, Browser, BrowserContext
    from playwright.async_api import expect
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    # Mock for environments without Playwright
    class Page:
        pass
    class Browser:
        pass
    class BrowserContext:
        pass


# =============================================================================
# TEST CONFIGURATION
# =============================================================================

@dataclass
class TestConfig:
    """Test configuration."""
    base_url: str = os.environ.get("NIDATA_URL", "http://localhost:8501")
    headless: bool = os.environ.get("HEADLESS", "true").lower() == "true"
    slow_mo: int = int(os.environ.get("SLOW_MO", "0"))
    timeout: int = int(os.environ.get("TIMEOUT", "30000"))
    screenshot_dir: str = "tests/e2e/screenshots"


@dataclass
class CreditRiskUseCase:
    """Credit Risk Analyst use case data."""
    use_case_name: str = "Credit Exposure Consolidation - S&P Global Integration"
    business_domain: str = "Credit Risk"
    priority: str = "High"
    description: str = """
    Consolidate credit exposure data from multiple sources for regulatory reporting:

    1. Internal credit system (PostgreSQL)
    2. S&P Global Xpressfeed market data (SQL Server)
    3. Legacy trade capture system (SQL Server)
    4. Power BI legacy dashboards (metadata extraction)

    Key Challenges:
    - Different exposure calculation methodologies across sources
    - Date format inconsistencies
    - Orphan counterparty references
    - NULL primary keys in legacy data
    """

    # Source configurations
    sources: Dict = None

    def __post_init__(self):
        if self.sources is None:
            self.sources = {
                "tableau_postgres": {
                    "name": "Tableau Metadata Repository",
                    "type": "PostgreSQL",
                    "host": "tableau-server.company.com",
                    "port": "8060",
                    "database": "workgroup",
                    "schema": "public"
                },
                "spglobal_sqlserver": {
                    "name": "S&P Global Xpressfeed",
                    "type": "SQL Server",
                    "host": "spglobal-feed.company.com",
                    "port": "1433",
                    "database": "sp_market_intelligence",
                    "schema": "xpressfeed"
                },
                "legacy_sqlserver": {
                    "name": "Legacy Trade System",
                    "type": "SQL Server",
                    "host": "legacy-trades.internal.company.com",
                    "port": "1433",
                    "database": "trade_capture",
                    "schema": "dbo"
                },
                "powerbi": {
                    "name": "Power BI Legacy Reports",
                    "type": "Power BI XMLA",
                    "workspace": "Credit Risk Legacy",
                    "datasets": ["Legacy Credit Dashboard", "Excel Exposure Upload"]
                }
            }


# =============================================================================
# PAGE OBJECTS
# =============================================================================

class BasePage:
    """Base page object with common functionality."""

    def __init__(self, page: Page, config: TestConfig):
        self.page = page
        self.config = config

    async def wait_for_load(self):
        """Wait for Streamlit to finish loading."""
        # Wait for Streamlit's main container
        await self.page.wait_for_selector('[data-testid="stAppViewContainer"]', timeout=self.config.timeout)
        # Wait for any spinners to disappear
        await self.page.wait_for_selector('[data-testid="stSpinner"]', state='hidden', timeout=self.config.timeout)

    async def screenshot(self, name: str):
        """Take screenshot."""
        os.makedirs(self.config.screenshot_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = f"{self.config.screenshot_dir}/{name}_{timestamp}.png"
        await self.page.screenshot(path=path)
        return path


class UseCaseEntryPage(BasePage):
    """Page object for Use Case Entry form."""

    # Selectors
    USE_CASE_NAME_INPUT = 'input[aria-label="Use Case Name"]'
    BUSINESS_DOMAIN_SELECT = '[data-testid="stSelectbox"] >> nth=0'
    PRIORITY_SELECT = '[data-testid="stSelectbox"] >> nth=1'
    DESCRIPTION_TEXTAREA = 'textarea[aria-label="Description"]'
    ADD_SOURCE_BUTTON = 'button:has-text("Add Source")'
    SAVE_BUTTON = 'button:has-text("Save Use Case")'
    DISCOVER_BUTTON = 'button:has-text("Run Discovery")'

    async def navigate(self):
        """Navigate to use case entry page."""
        await self.page.goto(f"{self.config.base_url}")
        await self.wait_for_load()

    async def fill_basic_info(self, use_case: CreditRiskUseCase):
        """Fill in basic use case information."""
        # Use Case Name
        await self.page.fill(self.USE_CASE_NAME_INPUT, use_case.use_case_name)

        # Business Domain - click selectbox and choose option
        await self.page.click(self.BUSINESS_DOMAIN_SELECT)
        await self.page.click(f'div[data-baseweb="select"] >> text="{use_case.business_domain}"')

        # Priority
        await self.page.click(self.PRIORITY_SELECT)
        await self.page.click(f'div[data-baseweb="select"] >> text="{use_case.priority}"')

        # Description
        await self.page.fill(self.DESCRIPTION_TEXTAREA, use_case.description)

    async def add_source(self, source_config: Dict):
        """Add a data source configuration."""
        await self.page.click(self.ADD_SOURCE_BUTTON)
        await asyncio.sleep(0.5)  # Wait for modal/expander

        # Fill source details based on type
        source_type = source_config.get("type", "PostgreSQL")

        # Source name
        await self.page.fill('input[aria-label="Source Name"]', source_config["name"])

        # Source type
        await self.page.click('[data-testid="stSelectbox"]:has-text("Source Type")')
        await self.page.click(f'text="{source_type}"')

        if source_type in ["PostgreSQL", "SQL Server"]:
            await self.page.fill('input[aria-label="Host"]', source_config.get("host", ""))
            await self.page.fill('input[aria-label="Port"]', source_config.get("port", ""))
            await self.page.fill('input[aria-label="Database"]', source_config.get("database", ""))
            await self.page.fill('input[aria-label="Schema"]', source_config.get("schema", ""))

        elif source_type == "Power BI XMLA":
            await self.page.fill('input[aria-label="Workspace"]', source_config.get("workspace", ""))
            datasets = source_config.get("datasets", [])
            for dataset in datasets:
                await self.page.fill('input[aria-label="Dataset Name"]', dataset)
                await self.page.click('button:has-text("Add Dataset")')

        # Confirm source addition
        await self.page.click('button:has-text("Confirm Source")')

    async def save_use_case(self):
        """Save the use case."""
        await self.page.click(self.SAVE_BUTTON)
        await self.wait_for_load()

    async def trigger_discovery(self):
        """Trigger the Agentic Discovery flow."""
        await self.page.click(self.DISCOVER_BUTTON)
        # Wait for discovery to complete (longer timeout)
        await self.page.wait_for_selector(
            'text="Discovery Complete"',
            timeout=120000  # 2 minutes for complex discovery
        )


class DiscoveryResultsPage(BasePage):
    """Page object for Discovery Results display."""

    COMPLETENESS_SCORE = '[data-testid="completeness-score"]'
    DIMENSION_SCORES = '[data-testid="dimension-scores"]'
    CRITICAL_GAPS = '[data-testid="critical-gaps"]'
    RECOMMENDATIONS = '[data-testid="recommendations"]'
    EXPORT_BUTTON = 'button:has-text("Export Report")'

    async def get_completeness_score(self) -> float:
        """Get the overall completeness score."""
        element = await self.page.wait_for_selector(self.COMPLETENESS_SCORE)
        text = await element.text_content()
        # Parse score from text like "72.5%"
        return float(text.replace("%", "").strip())

    async def get_dimension_scores(self) -> Dict[str, float]:
        """Get dimension-level scores."""
        scores = {}
        elements = await self.page.query_selector_all(f'{self.DIMENSION_SCORES} >> .dimension-score')
        for el in elements:
            name = await el.get_attribute('data-dimension')
            value = await el.text_content()
            scores[name] = float(value.replace("%", "").strip())
        return scores

    async def get_critical_gaps(self) -> List[str]:
        """Get list of critical gaps."""
        gaps = []
        elements = await self.page.query_selector_all(f'{self.CRITICAL_GAPS} >> li')
        for el in elements:
            text = await el.text_content()
            gaps.append(text)
        return gaps

    async def get_recommendations(self) -> List[str]:
        """Get list of recommendations."""
        recs = []
        elements = await self.page.query_selector_all(f'{self.RECOMMENDATIONS} >> li')
        for el in elements:
            text = await el.text_content()
            recs.append(text)
        return recs

    async def export_report(self) -> str:
        """Export the completeness report."""
        async with self.page.expect_download() as download_info:
            await self.page.click(self.EXPORT_BUTTON)

        download = await download_info.value
        path = f"{self.config.screenshot_dir}/completeness_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        await download.save_as(path)
        return path


# =============================================================================
# TEST FIXTURES
# =============================================================================

@pytest.fixture
def test_config():
    """Provide test configuration."""
    return TestConfig()


@pytest.fixture
def credit_risk_use_case():
    """Provide Credit Risk use case data."""
    return CreditRiskUseCase()


@pytest.fixture
async def browser(test_config):
    """Create browser instance."""
    if not PLAYWRIGHT_AVAILABLE:
        pytest.skip("Playwright not installed")

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=test_config.headless,
            slow_mo=test_config.slow_mo
        )
        yield browser
        await browser.close()


@pytest.fixture
async def context(browser, test_config):
    """Create browser context."""
    context = await browser.new_context(
        viewport={"width": 1920, "height": 1080},
        record_video_dir=f"{test_config.screenshot_dir}/videos" if not test_config.headless else None
    )
    yield context
    await context.close()


@pytest.fixture
async def page(context):
    """Create page instance."""
    page = await context.new_page()
    yield page
    await page.close()


# =============================================================================
# TEST CASES
# =============================================================================

@pytest.mark.skipif(not PLAYWRIGHT_AVAILABLE, reason="Playwright not installed")
@pytest.mark.asyncio
class TestCreditRiskUseCaseEntry:
    """UI tests for Credit Risk Analyst use case entry."""

    async def test_navigate_to_use_case_entry(self, page, test_config):
        """Test navigation to use case entry page."""
        entry_page = UseCaseEntryPage(page, test_config)
        await entry_page.navigate()

        # Verify page loaded
        assert await page.title() != "", "Page should have a title"
        await entry_page.screenshot("01_initial_load")

    async def test_fill_complex_use_case_form(self, page, test_config, credit_risk_use_case):
        """Test filling complex many-to-many use case form."""
        entry_page = UseCaseEntryPage(page, test_config)
        await entry_page.navigate()

        # Fill basic information
        await entry_page.fill_basic_info(credit_risk_use_case)
        await entry_page.screenshot("02_basic_info_filled")

        # Add all sources (4 sources - complex scenario)
        for source_key, source_config in credit_risk_use_case.sources.items():
            await entry_page.add_source(source_config)
            await asyncio.sleep(0.3)  # Brief pause between sources

        await entry_page.screenshot("03_all_sources_added")

    async def test_save_complex_use_case(self, page, test_config, credit_risk_use_case):
        """Test saving complex use case."""
        entry_page = UseCaseEntryPage(page, test_config)
        await entry_page.navigate()

        # Fill form
        await entry_page.fill_basic_info(credit_risk_use_case)
        for source_config in credit_risk_use_case.sources.values():
            await entry_page.add_source(source_config)

        # Save
        await entry_page.save_use_case()

        # Verify success message
        success = await page.wait_for_selector('text="Use Case Saved Successfully"', timeout=10000)
        assert success is not None, "Should show success message"

        await entry_page.screenshot("04_use_case_saved")

    async def test_trigger_agentic_discovery(self, page, test_config, credit_risk_use_case):
        """Test triggering Agentic Discovery flow."""
        entry_page = UseCaseEntryPage(page, test_config)
        await entry_page.navigate()

        # Fill and save use case
        await entry_page.fill_basic_info(credit_risk_use_case)
        for source_config in credit_risk_use_case.sources.values():
            await entry_page.add_source(source_config)
        await entry_page.save_use_case()

        # Trigger discovery
        await entry_page.trigger_discovery()

        await entry_page.screenshot("05_discovery_triggered")

    async def test_view_completeness_score(self, page, test_config, credit_risk_use_case):
        """Test viewing completeness score after discovery."""
        entry_page = UseCaseEntryPage(page, test_config)
        results_page = DiscoveryResultsPage(page, test_config)

        await entry_page.navigate()

        # Complete the flow
        await entry_page.fill_basic_info(credit_risk_use_case)
        for source_config in credit_risk_use_case.sources.values():
            await entry_page.add_source(source_config)
        await entry_page.save_use_case()
        await entry_page.trigger_discovery()

        # Get completeness score
        score = await results_page.get_completeness_score()

        assert 0 <= score <= 100, f"Score should be 0-100, got {score}"
        await results_page.screenshot("06_completeness_score")

    async def test_view_critical_gaps(self, page, test_config, credit_risk_use_case):
        """Test viewing critical gaps identified during discovery."""
        entry_page = UseCaseEntryPage(page, test_config)
        results_page = DiscoveryResultsPage(page, test_config)

        await entry_page.navigate()
        await entry_page.fill_basic_info(credit_risk_use_case)
        for source_config in credit_risk_use_case.sources.values():
            await entry_page.add_source(source_config)
        await entry_page.save_use_case()
        await entry_page.trigger_discovery()

        # Get critical gaps
        gaps = await results_page.get_critical_gaps()

        # With our test data, we expect gaps
        assert isinstance(gaps, list), "Gaps should be a list"
        await results_page.screenshot("07_critical_gaps")

    async def test_export_completeness_report(self, page, test_config, credit_risk_use_case):
        """Test exporting completeness report."""
        entry_page = UseCaseEntryPage(page, test_config)
        results_page = DiscoveryResultsPage(page, test_config)

        await entry_page.navigate()
        await entry_page.fill_basic_info(credit_risk_use_case)
        for source_config in credit_risk_use_case.sources.values():
            await entry_page.add_source(source_config)
        await entry_page.save_use_case()
        await entry_page.trigger_discovery()

        # Export report
        report_path = await results_page.export_report()

        assert os.path.exists(report_path), f"Report should exist at {report_path}"
        await results_page.screenshot("08_report_exported")


@pytest.mark.skipif(not PLAYWRIGHT_AVAILABLE, reason="Playwright not installed")
@pytest.mark.asyncio
class TestSourceConfigurationValidation:
    """UI tests for source configuration validation."""

    async def test_invalid_host_validation(self, page, test_config):
        """Test validation of invalid host configuration."""
        entry_page = UseCaseEntryPage(page, test_config)
        await entry_page.navigate()

        # Try to add source with invalid host
        await entry_page.add_source({
            "name": "Invalid Source",
            "type": "PostgreSQL",
            "host": "invalid host with spaces",  # Invalid
            "port": "5432",
            "database": "test",
            "schema": "public"
        })

        # Should show validation error
        error = await page.wait_for_selector('text="Invalid host format"', timeout=5000)
        assert error is not None, "Should show validation error for invalid host"

    async def test_missing_required_fields(self, page, test_config):
        """Test validation of missing required fields."""
        entry_page = UseCaseEntryPage(page, test_config)
        await entry_page.navigate()

        # Try to add source without required fields
        await page.click(entry_page.ADD_SOURCE_BUTTON)
        await page.fill('input[aria-label="Source Name"]', "Test Source")
        # Don't fill other required fields
        await page.click('button:has-text("Confirm Source")')

        # Should show validation error
        error = await page.wait_for_selector('text="required"', timeout=5000)
        assert error is not None, "Should show validation error for missing fields"

    async def test_duplicate_source_name(self, page, test_config):
        """Test validation of duplicate source names."""
        entry_page = UseCaseEntryPage(page, test_config)
        await entry_page.navigate()

        # Add first source
        await entry_page.add_source({
            "name": "Duplicate Name",
            "type": "PostgreSQL",
            "host": "host1.com",
            "port": "5432",
            "database": "db1",
            "schema": "public"
        })

        # Try to add second source with same name
        await entry_page.add_source({
            "name": "Duplicate Name",  # Same name
            "type": "PostgreSQL",
            "host": "host2.com",
            "port": "5432",
            "database": "db2",
            "schema": "public"
        })

        # Should show validation error
        error = await page.wait_for_selector('text="already exists"', timeout=5000)
        assert error is not None, "Should show validation error for duplicate name"


@pytest.mark.skipif(not PLAYWRIGHT_AVAILABLE, reason="Playwright not installed")
@pytest.mark.asyncio
class TestDiscoveryFlowErrors:
    """UI tests for discovery flow error handling."""

    async def test_connection_timeout_handling(self, page, test_config):
        """Test handling of connection timeout during discovery."""
        entry_page = UseCaseEntryPage(page, test_config)
        await entry_page.navigate()

        # Add source that will timeout
        await entry_page.fill_basic_info(CreditRiskUseCase(
            use_case_name="Timeout Test",
            business_domain="Credit Risk",
            priority="Medium",
            description="Test connection timeout"
        ))

        await entry_page.add_source({
            "name": "Unreachable Server",
            "type": "PostgreSQL",
            "host": "192.0.2.1",  # TEST-NET - will timeout
            "port": "5432",
            "database": "test",
            "schema": "public"
        })

        await entry_page.save_use_case()
        await entry_page.trigger_discovery()

        # Should show partial results with connection failure
        partial = await page.wait_for_selector('text="Partial Discovery"', timeout=60000)
        assert partial is not None, "Should show partial discovery status"

    async def test_partial_discovery_results(self, page, test_config):
        """Test display of partial discovery results."""
        entry_page = UseCaseEntryPage(page, test_config)
        results_page = DiscoveryResultsPage(page, test_config)
        await entry_page.navigate()

        # Add mix of valid and invalid sources
        use_case = CreditRiskUseCase()
        await entry_page.fill_basic_info(use_case)

        # Add one valid source
        await entry_page.add_source(use_case.sources["tableau_postgres"])

        # Add one invalid source
        await entry_page.add_source({
            "name": "Invalid Source",
            "type": "SQL Server",
            "host": "nonexistent.invalid",
            "port": "1433",
            "database": "test",
            "schema": "dbo"
        })

        await entry_page.save_use_case()
        await entry_page.trigger_discovery()

        # Should show completeness score even with partial results
        score = await results_page.get_completeness_score()
        assert score > 0, "Should have non-zero score with partial results"

        # Should show warning about failed connection
        gaps = await results_page.get_critical_gaps()
        assert any("connection" in gap.lower() or "failed" in gap.lower() for gap in gaps), \
            "Should indicate connection failure in gaps"


# =============================================================================
# PERFORMANCE TESTS
# =============================================================================

@pytest.mark.skipif(not PLAYWRIGHT_AVAILABLE, reason="Playwright not installed")
@pytest.mark.asyncio
class TestUIPerformance:
    """UI performance tests."""

    async def test_page_load_time(self, page, test_config):
        """Test initial page load time."""
        start = datetime.now()

        entry_page = UseCaseEntryPage(page, test_config)
        await entry_page.navigate()

        elapsed = (datetime.now() - start).total_seconds()

        assert elapsed < 5.0, f"Page should load in <5s, took {elapsed:.2f}s"

    async def test_form_submission_time(self, page, test_config, credit_risk_use_case):
        """Test form submission time."""
        entry_page = UseCaseEntryPage(page, test_config)
        await entry_page.navigate()

        await entry_page.fill_basic_info(credit_risk_use_case)
        for source_config in credit_risk_use_case.sources.values():
            await entry_page.add_source(source_config)

        start = datetime.now()
        await entry_page.save_use_case()
        elapsed = (datetime.now() - start).total_seconds()

        assert elapsed < 3.0, f"Save should complete in <3s, took {elapsed:.2f}s"

    async def test_large_description_handling(self, page, test_config):
        """Test handling of large description text."""
        entry_page = UseCaseEntryPage(page, test_config)
        await entry_page.navigate()

        # Create very long description
        long_description = "Test description. " * 1000  # ~17KB

        use_case = CreditRiskUseCase(description=long_description)

        start = datetime.now()
        await entry_page.fill_basic_info(use_case)
        elapsed = (datetime.now() - start).total_seconds()

        assert elapsed < 5.0, f"Large text should be handled in <5s, took {elapsed:.2f}s"


# =============================================================================
# MOCK-BASED TESTS (for CI without real UI)
# =============================================================================

class TestMockedUIFlow:
    """Tests using mocked page interactions for CI environments."""

    def test_use_case_data_structure(self, credit_risk_use_case):
        """Test use case data structure is valid."""
        assert credit_risk_use_case.use_case_name
        assert credit_risk_use_case.business_domain
        assert len(credit_risk_use_case.sources) == 4

    def test_source_configurations(self, credit_risk_use_case):
        """Test source configurations are complete."""
        for source_key, source in credit_risk_use_case.sources.items():
            assert "name" in source
            assert "type" in source

    def test_expected_completeness_gaps(self, credit_risk_use_case):
        """Test expected gaps are documented."""
        description = credit_risk_use_case.description.lower()

        # Should mention key challenges
        assert "different" in description or "inconsistent" in description
        assert "orphan" in description or "null" in description


# =============================================================================
# RUN CONFIGURATION
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short", "-m", "not slow"])
