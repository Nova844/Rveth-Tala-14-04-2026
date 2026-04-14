#!/usr/bin/env bash
#
# Test Runner Script for RVETH Financial Assistant
# Runs different test suites based on arguments
#

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Print colored output
print_header() {
    echo -e "${BLUE}========================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}========================================${NC}"
}

print_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

# Default to unit tests
TEST_SUITE=${1:-unit}

print_header "RVETH Financial Assistant - Test Suite"

case "$TEST_SUITE" in
    "unit")
        print_header "Running Unit Tests (Fast, No Dependencies)"
        pytest tests/unit/ -v -m unit
        ;;

    "integration")
        print_header "Running Integration Tests (May Require Database)"
        print_warning "Ensure database is accessible (SSM tunnel running)"
        pytest tests/integration/ -v -m integration
        ;;

    "e2e")
        print_header "Running End-to-End Tests"
        print_warning "Ensure invoice service is running: cd src/invoice_service && uvicorn app:app"
        pytest tests/e2e/ -v -m e2e
        ;;

    "all")
        print_header "Running All Tests"
        pytest tests/ -v
        ;;

    "pre-deploy")
        print_header "Running Pre-Deployment Tests"
        echo "This suite runs all tests that don't require external services"
        pytest tests/unit/ tests/integration/test_invoice_proxy_lambda.py tests/integration/test_invoice_service.py -v
        ;;

    "models")
        print_header "Running Model Tests (Currency Relationships)"
        pytest tests/unit/test_models.py -v
        ;;

    "services")
        print_header "Running Service Tests"
        pytest tests/unit/test_services.py -v
        ;;

    "coverage")
        print_header "Running Tests with Coverage Report"
        pytest tests/unit/ --cov=src --cov=layers/common/python/rvlib --cov-report=term-missing --cov-report=html
        print_success "Coverage report generated in htmlcov/index.html"
        ;;

    "help")
        echo "Usage: ./run_tests.sh [TEST_SUITE]"
        echo ""
        echo "Available test suites:"
        echo "  unit         - Fast unit tests (no external dependencies) [DEFAULT]"
        echo "  integration  - Integration tests (may need database)"
        echo "  e2e          - End-to-end tests (need full stack)"
        echo "  all          - Run all tests"
        echo "  pre-deploy   - Run tests before deployment (recommended)"
        echo "  models       - Test database models only"
        echo "  services     - Test service layer only"
        echo "  coverage     - Run unit tests with coverage report"
        echo "  help         - Show this help message"
        echo ""
        echo "Examples:"
        echo "  ./run_tests.sh                  # Run unit tests"
        echo "  ./run_tests.sh pre-deploy       # Run pre-deployment tests"
        echo "  ./run_tests.sh models           # Test model relationships"
        ;;

    *)
        print_error "Unknown test suite: $TEST_SUITE"
        echo "Run './run_tests.sh help' for usage information"
        exit 1
        ;;
esac

if [ $? -eq 0 ]; then
    print_success "All tests passed!"
    exit 0
else
    print_error "Some tests failed!"
    exit 1
fi
