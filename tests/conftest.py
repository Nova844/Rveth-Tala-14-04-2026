"""
Pytest configuration and shared fixtures for all tests.
"""
import os
import sys
import pytest
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import MagicMock
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

# Add project paths
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'layers', 'common', 'python'))
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'src'))

from rvlib.models import Base, User, Business, SupportedCurrency, BusinessCategory, Classification, Invoice, Receipt, Transaction
from rvlib.models.subscription import SubscriptionTier


@pytest.fixture(scope="session")
def test_database_engine():
    """
    Creates an in-memory SQLite database for testing.
    This is fast and doesn't require AWS connection.
    """
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    # Create all tables
    Base.metadata.create_all(engine)

    yield engine

    # Cleanup
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture(scope="function")
def db_session(test_database_engine):
    """
    Provides a clean database session for each test.
    Automatically rolls back after each test.
    """
    Session = sessionmaker(bind=test_database_engine)
    session = Session()

    # Seed minimal required data
    _seed_test_data(session)

    yield session

    session.rollback()
    session.close()


def _seed_test_data(session: Session):
    """Seeds the database with minimal required lookup data"""

    # Subscription Tier
    if not session.query(SubscriptionTier).filter_by(tier_code='FREE').first():
        tier = SubscriptionTier(
            tier_code='FREE',
            tier_name='Free Tier',
            monthly_price=Decimal('0.00'),
            is_active=True
        )
        session.add(tier)

    # Currencies
    currencies = [
        ('NGN', 'Nigerian Naira', '₦'),
        ('USD', 'US Dollar', '$'),
        ('EUR', 'Euro', '€'),
        ('GBP', 'British Pound', '£')
    ]

    for code, name, symbol in currencies:
        if not session.query(SupportedCurrency).filter_by(currency_code=code).first():
            currency = SupportedCurrency(
                currency_code=code,
                currency_name=name,
                symbol=symbol
            )
            session.add(currency)

    # Business Categories
    categories = [
        ('retail', 'Retail & E-commerce'),
        ('services', 'Professional Services'),
        ('food', 'Food & Beverage'),
        ('tech', 'Technology'),
    ]

    for code, name in categories:
        if not session.query(BusinessCategory).filter_by(category_code=code).first():
            category = BusinessCategory(
                category_code=code,
                category_name=name
            )
            session.add(category)

    session.commit()


@pytest.fixture
def test_user(db_session):
    """Creates a test user"""
    import uuid
    # Use unique email to avoid conflicts between tests
    unique_id = str(uuid.uuid4())[:8]
    user = User(
        whatsapp_phone_number=f'whatsapp:+23470{unique_id[:8]}',
        first_name='Test',
        last_name='User',
        email=f'test_{unique_id}@example.com',
        status='active'
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def test_business(db_session, test_user):
    """Creates a test business"""
    business = Business(
        owner_id=test_user.user_id,
        business_name='Test Business Ltd',
        business_code='TEST',
        category_code='retail',
        primary_currency='NGN',
        current_invoice_number=1,
        current_receipt_number=1,
        current_quote_number=1
    )
    db_session.add(business)
    db_session.commit()
    db_session.refresh(business)
    return business


@pytest.fixture
def test_classification(db_session, test_business):
    """Creates a test classification"""
    classification = Classification(
        business_id=test_business.business_id,
        name='Sales',
        type='Income',
        is_active=True
    )
    db_session.add(classification)
    db_session.commit()
    db_session.refresh(classification)
    return classification


@pytest.fixture
def mock_bedrock_event():
    """Creates a mock Bedrock Agent event structure"""
    def _create_event(api_path, http_method, parameters=None, request_body=None):
        event = {
            "apiPath": api_path,
            "httpMethod": http_method,
            "parameters": parameters or [],
            "actionGroup": "TestActionGroup",
            "messageVersion": "1.0"
        }

        if request_body:
            event["requestBody"] = {
                "content": {
                    "application/json": {
                        "properties": [
                            {
                                "name": key,
                                "value": value,
                                "type": "string" if isinstance(value, str) else "number" if isinstance(value, (int, float)) else "array"
                            }
                            for key, value in request_body.items()
                        ]
                    }
                }
            }

        return event

    return _create_event


@pytest.fixture
def mock_aws_services(monkeypatch):
    """Mocks AWS services (S3, Secrets Manager) for testing"""
    mock_s3_client = MagicMock()
    mock_s3_client.generate_presigned_url.return_value = "https://s3.amazonaws.com/test-bucket/test.pdf"
    mock_s3_client.put_object.return_value = {}

    mock_secrets_client = MagicMock()
    mock_secrets_client.get_secret_value.return_value = {
        'SecretString': '{"username": "test", "password": "test", "dbname": "test_db"}'
    }

    def mock_boto3_client(service_name, **kwargs):
        if service_name == 's3':
            return mock_s3_client
        elif service_name == 'secretsmanager':
            return mock_secrets_client
        return MagicMock()

    # Patch boto3.client
    import boto3
    monkeypatch.setattr(boto3, 'client', mock_boto3_client)

    return {
        's3': mock_s3_client,
        'secretsmanager': mock_secrets_client
    }
