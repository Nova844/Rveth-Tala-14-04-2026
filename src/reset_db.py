"""
Reset database using SQLAlchemy models.
WARNING: This will DELETE all data!
"""
import os
import sys
from sqlalchemy.orm import Session
from sqlalchemy import text

# Add layers/common/python to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'layers', 'common', 'python'))

from rvlib.database import get_db_engine
from rvlib.models import (
    Base, SubscriptionTier, SupportedCurrency
)

def reset_database():
    """Drop all tables and recreate them."""
    engine = get_db_engine()

    print("⚠️  WARNING: This will DELETE all data in the database!")
    response = input("Are you sure? Type 'yes' to continue: ")

    if response.lower() != 'yes':
        print("Aborted.")
        return

    print("Dropping all tables with CASCADE...")

    # Use raw SQL with CASCADE to handle foreign key dependencies
    with engine.connect() as conn:
        # Get all table names from information_schema for PostgreSQL
        result = conn.execute(text("""
            SELECT tablename
            FROM pg_tables
            WHERE schemaname = 'public'
        """))

        tables = [row[0] for row in result]

        if tables:
            print(f"  Found {len(tables)} tables to drop")
            # Drop all tables with CASCADE
            for table_name in tables:
                print(f"  Dropping table: {table_name}")
                conn.execute(text(f'DROP TABLE IF EXISTS "{table_name}" CASCADE'))

            conn.commit()
            print("✅ All tables dropped!")
        else:
            print("  No tables found to drop")
            conn.commit()
    
    print("Creating all tables...")
    Base.metadata.create_all(engine)
    
    print("✅ Database schema created!")
    
    # Seed initial data
    seed_initial_data(engine)

def seed_initial_data(engine):
    """Add initial data to the database."""
    with Session(engine) as session:
        try:
            # Add subscription tiers
            tiers = [
                SubscriptionTier(tier_name='Free', tier_code='FREE', monthly_price=0),
                SubscriptionTier(tier_name='Starter', tier_code='STARTER', monthly_price=5000),
                SubscriptionTier(tier_name='Business', tier_code='BUSINESS', monthly_price=15000),
            ]
            session.add_all(tiers)
            
            # Add currencies
            currencies = [
                SupportedCurrency(currency_code='NGN', currency_name='Nigerian Naira', symbol='₦'),
                SupportedCurrency(currency_code='USD', currency_name='US Dollar', symbol='$'),
                SupportedCurrency(currency_code='GBP', currency_name='British Pound', symbol='£'),
                SupportedCurrency(currency_code='EUR', currency_name='Euro', symbol='€'),
                SupportedCurrency(currency_code='KES', currency_name='Kenyan Shilling', symbol='KSh'),
                # North Africa
                SupportedCurrency(currency_code='DZD', currency_name='Algerian Dinar', symbol='DA'),
                SupportedCurrency(currency_code='EGP', currency_name='Egyptian Pound', symbol='E£'),
                SupportedCurrency(currency_code='LYD', currency_name='Libyan Dinar', symbol='LD'),
                SupportedCurrency(currency_code='MAD', currency_name='Moroccan Dirham', symbol='MAD'),
                SupportedCurrency(currency_code='SDG', currency_name='Sudanese Pound', symbol='SDG'),
                SupportedCurrency(currency_code='TND', currency_name='Tunisian Dinar', symbol='DT'),
                # West Africa
                SupportedCurrency(currency_code='XOF', currency_name='West African CFA Franc', symbol='CFA'),
                SupportedCurrency(currency_code='GHS', currency_name='Ghanaian Cedi', symbol='₵'),
                SupportedCurrency(currency_code='GMD', currency_name='Gambian Dalasi', symbol='D'),
                SupportedCurrency(currency_code='GNF', currency_name='Guinean Franc', symbol='FG'),
                SupportedCurrency(currency_code='CVE', currency_name='Cape Verdean Escudo', symbol='Esc'),
                SupportedCurrency(currency_code='LRD', currency_name='Liberian Dollar', symbol='L$'),
                SupportedCurrency(currency_code='MRU', currency_name='Mauritanian Ouguiya', symbol='UM'),
                SupportedCurrency(currency_code='SLL', currency_name='Sierra Leonean Leone', symbol='Le'),
                # Central Africa
                SupportedCurrency(currency_code='XAF', currency_name='Central African CFA Franc', symbol='FCFA'),
                SupportedCurrency(currency_code='CDF', currency_name='Congolese Franc', symbol='FC'),
                SupportedCurrency(currency_code='STN', currency_name='São Tomé and Príncipe Dobra', symbol='Db'),
                SupportedCurrency(currency_code='AOA', currency_name='Angolan Kwanza', symbol='Kz'),
                # East Africa
                SupportedCurrency(currency_code='BIF', currency_name='Burundian Franc', symbol='FBu'),
                SupportedCurrency(currency_code='DJF', currency_name='Djiboutian Franc', symbol='Fdj'),
                SupportedCurrency(currency_code='ERN', currency_name='Eritrean Nakfa', symbol='Nfk'),
                SupportedCurrency(currency_code='ETB', currency_name='Ethiopian Birr', symbol='Br'),
                SupportedCurrency(currency_code='RWF', currency_name='Rwandan Franc', symbol='FRw'),
                SupportedCurrency(currency_code='SOS', currency_name='Somali Shilling', symbol='Sh'),
                SupportedCurrency(currency_code='SSP', currency_name='South Sudanese Pound', symbol='SSP'),
                SupportedCurrency(currency_code='TZS', currency_name='Tanzanian Shilling', symbol='TSh'),
                SupportedCurrency(currency_code='UGX', currency_name='Ugandan Shilling', symbol='USh'),
                # Southern Africa
                SupportedCurrency(currency_code='BWP', currency_name='Botswana Pula', symbol='P'),
                SupportedCurrency(currency_code='LSL', currency_name='Lesotho Loti', symbol='L'),
                SupportedCurrency(currency_code='MWK', currency_name='Malawian Kwacha', symbol='MK'),
                SupportedCurrency(currency_code='MZN', currency_name='Mozambican Metical', symbol='MT'),
                SupportedCurrency(currency_code='NAD', currency_name='Namibian Dollar', symbol='N$'),
                SupportedCurrency(currency_code='ZAR', currency_name='South African Rand', symbol='R'),
                SupportedCurrency(currency_code='SZL', currency_name='Swazi Lilangeni', symbol='E'),
                SupportedCurrency(currency_code='ZMW', currency_name='Zambian Kwacha', symbol='ZK'),
                SupportedCurrency(currency_code='ZWL', currency_name='Zimbabwean Dollar', symbol='Z$'),
                # Indian Ocean
                SupportedCurrency(currency_code='KMF', currency_name='Comorian Franc', symbol='CF'),
                SupportedCurrency(currency_code='MGA', currency_name='Malagasy Ariary', symbol='Ar'),
                SupportedCurrency(currency_code='MUR', currency_name='Mauritian Rupee', symbol='₨'),
                SupportedCurrency(currency_code='SCR', currency_name='Seychellois Rupee', symbol='SR'),
            ]
            session.add_all(currencies)
            
            # Add business categories (matching agent instructions)
            # Add business categories (matching agent instructions)
            # Categories are now handled as simple strings, no need to seed table

            
            session.commit()
            print("✅ Initial data seeded successfully!")
            
        except Exception as e:
            session.rollback()
            print(f"Error seeding data: {e}")
            raise

if __name__ == "__main__":
    reset_database()