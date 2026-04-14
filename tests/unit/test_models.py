"""
Unit tests for database models.
Tests all model relationships, especially the currency relationships we added.
"""
import pytest
from datetime import date, datetime
from decimal import Decimal
from sqlalchemy.exc import IntegrityError

from rvlib.models import (
    User, Business, SupportedCurrency, BusinessCategory,
    Classification, Transaction, Invoice, Receipt, Quote
)


@pytest.mark.unit
class TestUserModel:
    """Tests for the User model"""

    def test_create_user(self, db_session):
        """Test creating a basic user"""
        user = User(
            whatsapp_phone_number='whatsapp:+2347011111111',
            first_name='John',
            last_name='Doe',
            status='pending_verification'
        )
        db_session.add(user)
        db_session.commit()

        assert user.user_id is not None
        assert user.first_name == 'John'
        assert user.e164_phone_number == '+2347011111111'

    def test_user_phone_number_property(self, db_session):
        """Test the e164_phone_number property"""
        user = User(
            whatsapp_phone_number='whatsapp:+2347022222222',
            first_name='PhoneTest'
        )
        db_session.add(user)
        db_session.commit()

        assert user.e164_phone_number == '+2347022222222'
        assert user.whatsapp_phone_number == 'whatsapp:+2347022222222'


@pytest.mark.unit
class TestBusinessModel:
    """Tests for the Business model and currency relationship"""

    def test_create_business(self, db_session, test_user):
        """Test creating a business"""
        business = Business(
            owner_id=test_user.user_id,
            business_name='My Test Shop',
            business_code='SHOP',
            category_code='retail',
            primary_currency='NGN'
        )
        db_session.add(business)
        db_session.commit()

        assert business.business_id is not None
        assert business.business_name == 'My Test Shop'
        assert business.primary_currency == 'NGN'

    def test_business_currency_relationship(self, db_session, test_business):
        """
        CRITICAL: Test the currency relationship we just added.
        This was causing the AttributeError in production.
        """
        # The business should have a currency relationship
        assert test_business.currency is not None
        assert isinstance(test_business.currency, SupportedCurrency)
        assert test_business.currency.currency_code == 'NGN'
        assert test_business.currency.symbol == '₦'

    def test_business_owner_relationship(self, db_session, test_business, test_user):
        """Test business-user relationship"""
        assert test_business.owner is not None
        assert test_business.owner.user_id == test_user.user_id
        assert test_business.owner.first_name == 'Test'

    def test_business_category_relationship(self, db_session, test_business):
        """Test business-category relationship"""
        assert test_business.category is not None
        assert test_business.category.category_code == 'retail'


@pytest.mark.unit
class TestInvoiceModel:
    """Tests for the Invoice model and currency relationship"""

    def test_create_invoice(self, db_session, test_business):
        """Test creating an invoice"""
        invoice = Invoice(
            business_id=test_business.business_id,
            invoice_number='INV-TEST-001',
            status='draft',
            invoice_date=date.today(),
            due_date=date.today(),
            total_amount=Decimal('1000.00'),
            currency_code='NGN',
            line_items=[
                {"description": "Item 1", "quantity": 1, "unit_price": 1000.0, "amount": 1000.0}
            ]
        )
        db_session.add(invoice)
        db_session.commit()

        assert invoice.invoice_id is not None
        assert invoice.invoice_number == 'INV-TEST-001'
        assert invoice.total_amount == Decimal('1000.00')

    def test_invoice_currency_relationship(self, db_session, test_business):
        """
        CRITICAL: Test the invoice currency relationship.
        This was used in invoice_proxy and caused errors.
        """
        invoice = Invoice(
            business_id=test_business.business_id,
            invoice_number='INV-CURR-001',
            status='sent',
            invoice_date=date.today(),
            due_date=date.today(),
            total_amount=Decimal('2500.00'),
            currency_code='NGN'
        )
        db_session.add(invoice)
        db_session.commit()

        # Test the currency relationship
        assert invoice.currency is not None
        assert isinstance(invoice.currency, SupportedCurrency)
        assert invoice.currency.symbol == '₦'

    def test_invoice_business_relationship(self, db_session, test_business):
        """Test invoice-business relationship"""
        invoice = Invoice(
            business_id=test_business.business_id,
            invoice_number='INV-BIZ-001',
            status='draft',
            invoice_date=date.today(),
            due_date=date.today(),
            total_amount=Decimal('500.00'),
            currency_code='NGN'
        )
        db_session.add(invoice)
        db_session.commit()

        assert invoice.business is not None
        assert invoice.business.business_id == test_business.business_id
        assert invoice.business.business_name == 'Test Business Ltd'


@pytest.mark.unit
class TestReceiptModel:
    """Tests for the Receipt model and currency relationship"""

    def test_create_receipt(self, db_session, test_business):
        """Test creating a receipt"""
        receipt = Receipt(
            business_id=test_business.business_id,
            receipt_number='RCP-TEST-001',
            receipt_date=date.today(),
            total_amount=Decimal('1500.00'),
            currency_code='NGN',
            payment_method='Cash'
        )
        db_session.add(receipt)
        db_session.commit()

        assert receipt.receipt_id is not None
        assert receipt.receipt_number == 'RCP-TEST-001'
        assert receipt.payment_method == 'Cash'

    def test_receipt_currency_relationship(self, db_session, test_business):
        """
        CRITICAL: Test the receipt currency relationship.
        This was used in invoice_proxy get_documents endpoint.
        """
        receipt = Receipt(
            business_id=test_business.business_id,
            receipt_number='RCP-CURR-001',
            receipt_date=date.today(),
            total_amount=Decimal('3000.00'),
            currency_code='USD'
        )
        db_session.add(receipt)
        db_session.commit()

        # Test the currency relationship
        assert receipt.currency is not None
        assert isinstance(receipt.currency, SupportedCurrency)
        assert receipt.currency.symbol == '$'

    def test_receipt_invoice_linking(self, db_session, test_business):
        """Test linking a receipt to an invoice"""
        # Create invoice
        invoice = Invoice(
            business_id=test_business.business_id,
            invoice_number='INV-LINK-001',
            status='sent',
            invoice_date=date.today(),
            due_date=date.today(),
            total_amount=Decimal('5000.00'),
            currency_code='NGN'
        )
        db_session.add(invoice)
        db_session.flush()

        # Create linked receipt
        receipt = Receipt(
            business_id=test_business.business_id,
            receipt_number='RCP-LINK-001',
            invoice_id=invoice.invoice_id,
            receipt_date=date.today(),
            total_amount=Decimal('5000.00'),
            currency_code='NGN',
            payment_method='Bank Transfer'
        )
        db_session.add(receipt)
        db_session.commit()

        # Test relationships
        assert receipt.invoice is not None
        assert receipt.invoice.invoice_number == 'INV-LINK-001'
        assert invoice.receipts[0].receipt_number == 'RCP-LINK-001'


@pytest.mark.unit
class TestTransactionModel:
    """Tests for the Transaction model and currency relationship"""

    def test_create_transaction(self, db_session, test_business, test_classification):
        """Test creating a transaction"""
        transaction = Transaction(
            business_id=test_business.business_id,
            classification_id=test_classification.classification_id,
            transaction_date=date.today(),
            description='Test transaction',
            amount=Decimal('1000.00'),
            currency_code='NGN',
            type='credit',
            source_document_type='manual',
            status='cleared'
        )
        db_session.add(transaction)
        db_session.commit()

        assert transaction.transaction_id is not None
        assert transaction.amount == Decimal('1000.00')
        assert transaction.type == 'credit'

    def test_transaction_currency_relationship(self, db_session, test_business, test_classification):
        """
        CRITICAL: Test the transaction currency relationship.
        """
        transaction = Transaction(
            business_id=test_business.business_id,
            classification_id=test_classification.classification_id,
            transaction_date=date.today(),
            description='Currency test transaction',
            amount=Decimal('2500.00'),
            currency_code='EUR',
            type='debit',
            source_document_type='manual',
            status='cleared'
        )
        db_session.add(transaction)
        db_session.commit()

        # Test the currency relationship
        assert transaction.currency is not None
        assert isinstance(transaction.currency, SupportedCurrency)
        assert transaction.currency.symbol == '€'

    def test_transaction_relationships(self, db_session, test_business, test_classification):
        """Test transaction relationships to business and classification"""
        transaction = Transaction(
            business_id=test_business.business_id,
            classification_id=test_classification.classification_id,
            transaction_date=date.today(),
            description='Relationship test',
            amount=Decimal('500.00'),
            currency_code='NGN',
            type='credit',
            source_document_type='manual',
            status='cleared'
        )
        db_session.add(transaction)
        db_session.commit()

        # Test relationships
        assert transaction.business is not None
        assert transaction.business.business_name == 'Test Business Ltd'
        assert transaction.classification is not None
        assert transaction.classification.name == 'Sales'


@pytest.mark.unit
class TestCurrencyAccessPatterns:
    """
    Tests that verify the exact access patterns used in production code.
    These are the patterns that were failing before we added the relationships.
    """

    def test_business_currency_symbol_access(self, db_session, test_business):
        """
        Test: doc.business.currency.symbol
        Used in: invoice_proxy/app.py:551, 592
        """
        # This is the exact pattern from invoice_proxy
        currency_symbol = test_business.currency.symbol if test_business and test_business.currency else '₦'

        assert currency_symbol == '₦'

    def test_invoice_via_business_currency_access(self, db_session, test_business):
        """
        Test accessing currency through invoice.business.currency
        """
        invoice = Invoice(
            business_id=test_business.business_id,
            invoice_number='INV-ACCESS-001',
            status='sent',
            invoice_date=date.today(),
            due_date=date.today(),
            total_amount=Decimal('1000.00'),
            currency_code='NGN'
        )
        db_session.add(invoice)
        db_session.commit()

        # Access pattern used in get_documents
        currency_symbol = invoice.business.currency.symbol if invoice.business and invoice.business.currency else '₦'

        assert currency_symbol == '₦'
        assert invoice.business.currency.currency_code == 'NGN'

    def test_receipt_via_business_currency_access(self, db_session, test_business):
        """
        Test accessing currency through receipt.business.currency
        """
        receipt = Receipt(
            business_id=test_business.business_id,
            receipt_number='RCP-ACCESS-001',
            receipt_date=date.today(),
            total_amount=Decimal('2000.00'),
            currency_code='USD',
            payment_method='Cash'
        )
        db_session.add(receipt)
        db_session.commit()

        # Access pattern used in get_documents
        currency_symbol = receipt.business.currency.symbol if receipt.business and receipt.business.currency else '₦'

        # Should use business currency (NGN), not receipt currency (USD)
        assert currency_symbol == '₦'
        assert receipt.business.currency.currency_code == 'NGN'
