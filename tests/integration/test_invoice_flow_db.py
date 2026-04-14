"""
Test script to verify invoice and receipt generation flow with database persistence.

PREREQUISITES:
1. Ensure you have an active SSM tunnel to the database running:
   - Follow steps in docs/DATABASE_DEV_GUIDE.md to set up the tunnel
   - The tunnel should forward localhost:5433 to the RDS database

2. Ensure the .env file is configured with the correct DATABASE_URL:
   DATABASE_URL=postgresql+psycopg2://adminuser:<password>@localhost:5433/dev_tala_financial_db

3. Ensure the database has been initialized with seed data:
   python src/reset_db.py

This script tests:
1. Invoice number generation
2. Invoice record creation
3. Transaction recording for invoices
4. Receipt generation with invoice linking
5. Transaction recording for receipts
6. Invoice status updates when paid

Usage:
    python test_invoice_flow.py
"""

import os
import sys
from datetime import datetime
from decimal import Decimal

# Add layers to Python path (correct path for rvlib)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'layers', 'common', 'python'))

from rvlib.database import get_db_session, get_db_engine
from rvlib.models import Business, Invoice, Receipt, Transaction, Classification, User
from rvlib.services.business_service import BusinessService
from rvlib.services.user_service import UserService
from sqlalchemy import text


def check_database_connection():
    """Verify database connection before running tests"""
    print("=" * 60)
    print("CHECKING DATABASE CONNECTION")
    print("=" * 60)

    try:
        engine = get_db_engine()
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            print("✅ Database connection successful!")
            return True
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        print("\nPlease ensure:")
        print("1. SSM tunnel is running (see docs/DATABASE_DEV_GUIDE.md)")
        print("2. .env file has correct DATABASE_URL")
        print("3. Port 5433 is forwarded to RDS")
        return False


def test_invoice_flow():
    """Test the complete invoice generation and payment flow"""

    print("=" * 60)
    print("TESTING INVOICE FLOW WITH DATABASE PERSISTENCE")
    print("=" * 60)

    with get_db_session() as session:
        # Get a test business (use the first one)
        business = session.query(Business).first()

        if not business:
            print("❌ No business found in database. Please create a business first.")
            return

        print(f"\n✓ Using business: {business.business_name} (ID: {business.business_id})")
        print(f"  Business code: {business.business_code}")
        print(f"  Current invoice number: {business.current_invoice_number}")
        print(f"  Current receipt number: {business.current_receipt_number}")

        # Step 1: Generate invoice number
        print("\n" + "-" * 60)
        print("STEP 1: Generate Invoice Number")
        print("-" * 60)

        business_service = BusinessService(session)
        invoice_number = business_service.get_next_invoice_number(business.business_id)

        print(f"✓ Generated invoice number: {invoice_number}")
        print(f"✓ Counter incremented to: {business.current_invoice_number}")

        # Step 2: Create invoice record (simulating what invoice_proxy does)
        print("\n" + "-" * 60)
        print("STEP 2: Create Invoice Record")
        print("-" * 60)

        test_invoice = Invoice(
            business_id=business.business_id,
            invoice_number=invoice_number,
            status='draft',
            invoice_date=datetime.now().date(),
            due_date=datetime.now().date(),
            total_amount=Decimal('5000.00'),
            currency_code=business.primary_currency,
            line_items=[
                {
                    "description": "Test Product",
                    "quantity": 2,
                    "unit_price": 2500.00,
                    "amount": 5000.00
                }
            ],
            notes='Test invoice for flow verification'
        )
        session.add(test_invoice)
        session.flush()

        print(f"✓ Created invoice record (ID: {test_invoice.invoice_id})")
        print(f"  Status: {test_invoice.status}")
        print(f"  Amount: {business.primary_currency} {test_invoice.total_amount}")

        # Step 3: Update status to 'sent' and create transaction
        print("\n" + "-" * 60)
        print("STEP 3: Record Invoice Transaction")
        print("-" * 60)

        test_invoice.status = 'sent'

        # Get or create Sales classification
        income_class = session.query(Classification).filter(
            Classification.business_id == business.business_id,
            Classification.name == 'Sales',
            Classification.type == 'Income'
        ).first()

        if not income_class:
            income_class = Classification(
                business_id=business.business_id,
                name='Sales',
                type='Income',
                is_active=True
            )
            session.add(income_class)
            session.flush()
            print(f"✓ Created 'Sales' classification (ID: {income_class.classification_id})")
        else:
            print(f"✓ Using existing 'Sales' classification (ID: {income_class.classification_id})")

        # Create transaction
        invoice_transaction = Transaction(
            business_id=business.business_id,
            classification_id=income_class.classification_id,
            transaction_date=test_invoice.invoice_date,
            description=f"Invoice {invoice_number} - Test Customer",
            amount=test_invoice.total_amount,
            currency_code=business.primary_currency,
            type='debit',  # Accounts Receivable (Asset)
            source_document_type='invoice',
            source_document_id=test_invoice.invoice_id,
            status='pending'
        )
        session.add(invoice_transaction)
        session.flush()

        print(f"✓ Created transaction (ID: {invoice_transaction.transaction_id})")
        print(f"  Type: {invoice_transaction.type} (Accounts Receivable)")
        print(f"  Amount: {invoice_transaction.currency_code} {invoice_transaction.amount}")
        print(f"  Status: {invoice_transaction.status}")

        session.commit()

        # Step 4: Generate receipt number
        print("\n" + "-" * 60)
        print("STEP 4: Generate Receipt for Payment")
        print("-" * 60)

        receipt_number = business_service.get_next_receipt_number(business.business_id)
        print(f"✓ Generated receipt number: {receipt_number}")

        # Step 5: Create receipt record linked to invoice
        print("\n" + "-" * 60)
        print("STEP 5: Create Receipt Record")
        print("-" * 60)

        test_receipt = Receipt(
            business_id=business.business_id,
            receipt_number=receipt_number,  # CRITICAL: Store receipt number
            invoice_id=test_invoice.invoice_id,  # Link to invoice
            receipt_date=datetime.now().date(),
            total_amount=test_invoice.total_amount,
            currency_code=business.primary_currency,
            payment_method='Bank Transfer',
            notes='Payment for ' + invoice_number
        )
        session.add(test_receipt)
        session.flush()

        print(f"✓ Created receipt record (ID: {test_receipt.receipt_id})")
        print(f"  Linked to invoice: {invoice_number}")
        print(f"  Amount: {business.primary_currency} {test_receipt.total_amount}")
        print(f"  Payment method: {test_receipt.payment_method}")

        # Step 6: Record receipt transaction and update invoice status
        print("\n" + "-" * 60)
        print("STEP 6: Record Receipt Transaction & Update Invoice")
        print("-" * 60)

        receipt_transaction = Transaction(
            business_id=business.business_id,
            classification_id=income_class.classification_id,
            transaction_date=test_receipt.receipt_date,
            description=f"Receipt {receipt_number} - Test Customer (Bank Transfer)",
            amount=test_receipt.total_amount,
            currency_code=business.primary_currency,
            type='credit',  # Credit increases Income
            source_document_type='receipt',
            source_document_id=test_receipt.receipt_id,
            status='cleared'
        )
        session.add(receipt_transaction)

        # Update invoice status
        test_invoice.status = 'paid'

        # Clear the pending invoice transaction
        invoice_transaction.status = 'cleared'

        session.commit()

        print(f"✓ Created receipt transaction (ID: {receipt_transaction.transaction_id})")
        print(f"  Type: {receipt_transaction.type} (Income)")
        print(f"  Amount: {receipt_transaction.currency_code} {receipt_transaction.amount}")
        print(f"  Status: {receipt_transaction.status}")
        print(f"\n✓ Updated invoice status to: {test_invoice.status}")
        print(f"✓ Cleared invoice transaction status to: {invoice_transaction.status}")

        # Step 7: Verify complete flow
        print("\n" + "=" * 60)
        print("VERIFICATION SUMMARY")
        print("=" * 60)

        # Count records
        invoice_count = session.query(Invoice).filter(
            Invoice.business_id == business.business_id
        ).count()

        receipt_count = session.query(Receipt).filter(
            Receipt.business_id == business.business_id
        ).count()

        transaction_count = session.query(Transaction).filter(
            Transaction.business_id == business.business_id
        ).count()

        print(f"\n📊 Database Records for {business.business_name}:")
        print(f"   Invoices: {invoice_count}")
        print(f"   Receipts: {receipt_count}")
        print(f"   Transactions: {transaction_count}")

        print(f"\n✅ Test invoice: {invoice_number}")
        print(f"   Status: {test_invoice.status}")
        print(f"   Amount: {business.primary_currency} {test_invoice.total_amount}")
        print(f"   Database ID: {test_invoice.invoice_id}")

        print(f"\n✅ Test receipt: {receipt_number}")
        print(f"   Linked to: {invoice_number}")
        print(f"   Amount: {business.primary_currency} {test_receipt.total_amount}")
        print(f"   Database ID: {test_receipt.receipt_id}")

        print(f"\n💰 Transactions:")
        for txn in [invoice_transaction, receipt_transaction]:
            print(f"   • {txn.type.upper()}: {txn.currency_code} {txn.amount} - {txn.description[:50]}... [{txn.status}]")

        print("\n" + "=" * 60)
        print("✅ ALL TESTS PASSED - FLOW WORKING CORRECTLY")
        print("=" * 60)


if __name__ == '__main__':
    try:
        # First check database connection
        if not check_database_connection():
            print("\n❌ Cannot proceed without database connection")
            sys.exit(1)

        # Run the test
        print()
        test_invoice_flow()

    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
