#!/bin/bash
# Run all NiData Docker tests

set -e

echo "========================================"
echo "NiData Docker - Test Suite"
echo "========================================"
echo ""

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Change to script directory
cd "$(dirname "$0")"

# Track results
TOTAL_TESTS=0
PASSED_TESTS=0
FAILED_TESTS=0

# Function to run a test
run_test() {
    local test_name="$1"
    local test_command="$2"

    echo ""
    echo "----------------------------------------"
    echo "Running: $test_name"
    echo "----------------------------------------"

    TOTAL_TESTS=$((TOTAL_TESTS + 1))

    if eval "$test_command"; then
        echo -e "${GREEN}✅ PASSED${NC}: $test_name"
        PASSED_TESTS=$((PASSED_TESTS + 1))
        return 0
    else
        echo -e "${RED}❌ FAILED${NC}: $test_name"
        FAILED_TESTS=$((FAILED_TESTS + 1))
        return 1
    fi
}

# Pre-flight checks
echo "Pre-flight checks..."
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}❌ Python 3 not found${NC}"
    exit 1
fi
echo -e "${GREEN}✅${NC} Python 3 found: $(python3 --version)"

# Check if we're in the correct directory
if [ ! -f "run_all_tests.sh" ]; then
    echo -e "${RED}❌ Not in tests directory${NC}"
    exit 1
fi
echo -e "${GREEN}✅${NC} In correct directory"

echo ""
echo "========================================"
echo "Starting Tests"
echo "========================================"

# Run tests
run_test "Docker Setup Tests" "python3 test_docker_setup.py"
run_test "Streamlit App Tests" "python3 test_streamlit_app.py"

# Also run the main repo tests
if [ -f "../../tests/test_config.py" ]; then
    run_test "Config Tests" "cd ../../tests && python3 test_config.py"
fi

if [ -f "../../tests/test_imports.py" ]; then
    run_test "Import Tests" "cd ../../tests && python3 test_imports.py"
fi

# Summary
echo ""
echo "========================================"
echo "Test Summary"
echo "========================================"
echo ""
echo "Total Tests:  $TOTAL_TESTS"
echo -e "${GREEN}Passed:       $PASSED_TESTS${NC}"

if [ $FAILED_TESTS -gt 0 ]; then
    echo -e "${RED}Failed:       $FAILED_TESTS${NC}"
else
    echo "Failed:       $FAILED_TESTS"
fi

echo ""

if [ $FAILED_TESTS -eq 0 ]; then
    echo -e "${GREEN}========================================${NC}"
    echo -e "${GREEN}All tests passed! ✅${NC}"
    echo -e "${GREEN}========================================${NC}"
    exit 0
else
    echo -e "${RED}========================================${NC}"
    echo -e "${RED}Some tests failed ❌${NC}"
    echo -e "${RED}========================================${NC}"
    exit 1
fi
