# """Test the SQLAlchemy models."""
# import sys
# import os
# from datetime import date

# sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../src')))

# from common.models import (
#     User, Business, BusinessCategory,
#     SubscriptionTier, Classification, Transaction,
#     Invoice
# )   
# from common.database import get_db_engine
# from sqlalchemy.orm import Session

# def test_models():
#     """Test creating records with the models."""
#     engine = get_db_engine()
    
#     with Session(engine) as session:
#         # Get a subscription tier
#         free_tier = session.query(SubscriptionTier).filter_by(tier_code='FREE').first()
        
#         # Create a user
#         user = User(
#             whatsapp_phone_number='+2347012345678',
#             first_name='John',
#             last_name='Doe',
#             email='john@example.com',
#             tier_id=free_tier.tier_id if free_tier else None
#         )
#         session.add(user)
#         session.flush()
        
#         # Create a business
#         fashion_category = session.query(BusinessCategory).filter_by(category_code='fashion').first()
#         business = Business(
#             owner_id=user.user_id,
#             business_name='John\'s Fashion Store',
#             business_code='JFS1',  # Will be auto-generated if not provided
#             category_code=fashion_category.category_code if fashion_category else None,
#             primary_currency='NGN'
#         )
#         session.add(business)
#         session.flush()
        
#         # Create a classification
#         income_class = Classification(
#             business_id=business.business_id,
#             name='Sales Revenue',
#             type='Income',
#             is_active=True
#         )
#         session.add(income_class)
#         session.flush()
        
#         # Create a transaction
#         transaction = Transaction(
#             business_id=business.business_id,
#             classification_id=income_class.classification_id,
#             transaction_date=date.today(),
#             description='Sale of T-shirt',
#             amount=5000.00,
#             currency_code='NGN',
#             type='credit',
#             source_document_type='manual'
#         )
#         session.add(transaction)
        
#         # Create an invoice
#         invoice = Invoice(
#             business_id=business.business_id,
#             invoice_number='INV-001',
#             status='draft',
#             invoice_date=date.today(),
#             due_date=date.today(),
#             total_amount=15000.00,
#             currency_code='NGN',
#             line_items=[
#                 {'item': 'T-shirt', 'quantity': 2, 'price': 5000},
#                 {'item': 'Jeans', 'quantity': 1, 'price': 5000}
#             ]
#         )
#         session.add(invoice)
        
#         session.commit()
#         print("✅ Test data created successfully!")
        
#         # Query and display
#         print(f"\n📊 Created user: {user}")
#         print(f"📊 Created business: {business}")
#         print(f"📊 Business owner: {business.owner.first_name} {business.owner.last_name}")
#         print(f"📊 Transaction count: {len(business.transactions)}")

# if __name__ == "__main__":
#     test_models()