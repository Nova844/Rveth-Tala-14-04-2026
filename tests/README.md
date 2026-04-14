# Testing Guide

Comprehensive test suite for RVETH Financial Assistant.

## Quick Start

```bash
# Run all unit tests (fast, no dependencies)
./run_tests.sh

# Run pre-deployment tests (recommended before deploying)
./run_tests.sh pre-deploy

# Run specific test suites
./run_tests.sh models      # Test database models
./run_tests.sh services    # Test service layer
./run_tests.sh integration # Test with database
./run_tests.sh e2e         # End-to-end tests

# Get help
./run_tests.sh help
```

## Test Organization

```
tests/
├── conftest.py                    # Shared fixtures and configuration
├── unit/                          # Unit tests (fast, isolated)
│   ├── test_models.py            # ✅ Model + currency relationship tests
│   ├── test_services.py          # ✅ Service layer tests
│   ├── test_invoice_proxy_lambda.py
│   └── test_invoice_service.py
├── integration/                   # Integration tests (may need database)
│   ├── test_invoice_flow_db.py   # Database integration test
│   └── test_main.py
└── e2e/                           # End-to-end tests (full stack)
    ├── test_invoice_service_e2e.py
    └── test_invoice_proxy_direct.py
```

## Test Types

### Unit Tests (`tests/unit/`)

**Fast, isolated tests with no external dependencies.**

- ✅ Run in-memory SQLite database
- ✅ Mock all AWS services
- ✅ No network calls
- ✅ Safe to run anytime

**What's Tested:**
- Database models and relationships
- Service layer business logic
- Currency relationship access patterns
- Input validation
- Error handling

**Run:**
```bash
./run_tests.sh unit
# or
pytest tests/unit/ -v
```

### Integration Tests (`tests/integration/`)

**Tests that verify components work together.**

- May require database connection
- Tests actual database operations
- Tests Lambda function integration

**Prerequisites:**
- For database tests: Active SSM tunnel (see docs/DATABASE_DEV_GUIDE.md)
- Set DATABASE_URL environment variable

**Run:**
```bash
# Start SSM tunnel first (in separate terminal)
# See docs/DATABASE_DEV_GUIDE.md for instructions

./run_tests.sh integration
```

### End-to-End Tests (`tests/e2e/`)

**Full stack tests simulating real user workflows.**

- Test complete request flows
- May require invoice service running
- Tests business context enrichment
- Validates PDF generation

**Prerequisites:**
- Invoice service running: `cd src/invoice_service && uvicorn app:app`
- (Optional) Database connection for full flow

**Run:**
```bash
# Start invoice service first
cd src/invoice_service
uvicorn app:app --reload

# In another terminal
./run_tests.sh e2e
```

## Critical Tests

### Currency Relationship Tests (test_models.py)

**These tests verify the bug fix for the AttributeError we encountered:**

```python
# The production error was:
# AttributeError: 'Business' object has no attribute 'currency'

# Tests verify:
test_business_currency_relationship()
test_invoice_currency_relationship()
test_receipt_currency_relationship()
test_transaction_currency_relationship()

# And the exact access patterns used in production:
test_business_currency_symbol_access()
test_invoice_via_business_currency_access()
test_receipt_via_business_currency_access()
```

**Run these tests before deployment:**
```bash
./run_tests.sh models
```

## Pre-Deployment Testing

**Before deploying to AWS, always run:**

```bash
./run_tests.sh pre-deploy
```

This runs all tests that don't require external services:
- ✅ All model tests (including currency relationships)
- ✅ All service tests
- ✅ Lambda function unit tests
- ✅ Invoice service unit tests

**Typical workflow:**
1. Make code changes
2. Run `./run_tests.sh models` to verify models
3. Run `./run_tests.sh pre-deploy` before committing
4. (Optional) Run integration tests with database
5. Deploy to AWS

## Writing New Tests

### 1. Unit Test Example

```python
import pytest
from rvlib.models import Business

@pytest.mark.unit
def test_my_feature(db_session, test_business):
    # Use fixtures from conftest.py
    assert test_business.business_name == 'Test Business Ltd'

    # Test your feature
    result = my_function(test_business)

    assert result is not None
```

### 2. Integration Test Example

```python
import pytest

@pytest.mark.integration
@pytest.mark.database
def test_database_operation(db_session):
    # This test requires a real database
    # Mark it appropriately
    pass
```

### 3. Using Fixtures

**Available fixtures (see conftest.py):**
- `db_session` - Clean database session
- `test_user` - Pre-created test user
- `test_business` - Pre-created test business
- `test_classification` - Pre-created classification
- `mock_bedrock_event` - Mock Bedrock event creator
- `mock_aws_services` - Mocked AWS services

## Test Markers

Tests are marked for easy filtering:

```python
@pytest.mark.unit          # Unit test
@pytest.mark.integration   # Integration test
@pytest.mark.e2e           # End-to-end test
@pytest.mark.database      # Requires database
@pytest.mark.aws           # Requires AWS services
@pytest.mark.slow          # Takes a long time
```

**Run specific markers:**
```bash
pytest -m unit             # Only unit tests
pytest -m "not slow"       # Skip slow tests
pytest -m "unit and not database"  # Unit tests without DB
```

## Continuous Integration

**Recommended CI pipeline:**

```yaml
# .github/workflows/test.yml
- name: Run Unit Tests
  run: ./run_tests.sh unit

- name: Run Pre-Deployment Tests
  run: ./run_tests.sh pre-deploy

# Only run integration tests if database is available
- name: Run Integration Tests
  if: env.DATABASE_URL != ''
  run: ./run_tests.sh integration
```

## Coverage Reports

**Generate coverage report:**
```bash
./run_tests.sh coverage
```

Opens `htmlcov/index.html` in your browser to see coverage details.

## Troubleshooting

### Tests Failing After Model Changes?

1. Check if you added/removed fields
2. Update fixtures in `conftest.py`
3. Update tests that reference those fields

### Database Connection Errors?

```bash
# For integration tests, ensure SSM tunnel is running
# See docs/DATABASE_DEV_GUIDE.md

# Check if tunnel is active
lsof -i :5433

# Restart tunnel if needed
```

### Import Errors?

```bash
# Ensure you're in the project root
cd /path/to/rveth_fin_dev

# Run pytest from root
pytest tests/unit/

# Check Python path includes layers
echo $PYTHONPATH
```

## Test Data

**Test database is seeded with:**
- Subscription tiers (FREE)
- Currencies (NGN, USD, EUR, GBP)
- Business categories (retail, services, food, tech)

**Each test gets a fresh database with:**
- Clean tables
- Seeded lookup data
- Automatic rollback after test

## Best Practices

1. ✅ **Keep unit tests fast** - Use mocks, in-memory DB
2. ✅ **Test one thing per test** - Clear, focused assertions
3. ✅ **Use descriptive test names** - `test_invoice_currency_relationship_works`
4. ✅ **Run tests before committing** - `./run_tests.sh pre-deploy`
5. ✅ **Test error cases** - Not just happy paths
6. ✅ **Use fixtures** - Don't repeat setup code
7. ✅ **Mark tests appropriately** - `@pytest.mark.unit`, etc.

## Need Help?

- Check `conftest.py` for available fixtures
- Look at existing tests for examples
- Run `pytest --collect-only` to see all tests
- Run `pytest -k test_name` to run specific test
