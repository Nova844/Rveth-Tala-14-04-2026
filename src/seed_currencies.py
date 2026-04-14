"""
Safe Currency Seeder
Upserts all African currencies into the database without deleting existing data.
"""
import os
import sys
from sqlalchemy.orm import Session
from sqlalchemy import text

# Add layers/common/python to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'layers', 'common', 'python'))

from rvlib.database import get_db_engine
from rvlib.models import SupportedCurrency

def seed_currencies():
    engine = get_db_engine()
    print("Starting currency seed...")
    
    with Session(engine) as session:
        currencies = [
            # Base
            {'code': 'NGN', 'name': 'Nigerian Naira', 'symbol': '₦'},
            {'code': 'USD', 'name': 'US Dollar', 'symbol': '$'},
            {'code': 'GBP', 'name': 'British Pound', 'symbol': '£'},
            {'code': 'EUR', 'name': 'Euro', 'symbol': '€'},
            {'code': 'KES', 'name': 'Kenyan Shilling', 'symbol': 'KSh'},
            # North Africa
            {'code': 'DZD', 'name': 'Algerian Dinar', 'symbol': 'DA'},
            {'code': 'EGP', 'name': 'Egyptian Pound', 'symbol': 'E£'},
            {'code': 'LYD', 'name': 'Libyan Dinar', 'symbol': 'LD'},
            {'code': 'MAD', 'name': 'Moroccan Dirham', 'symbol': 'MAD'},
            {'code': 'SDG', 'name': 'Sudanese Pound', 'symbol': 'SDG'},
            {'code': 'TND', 'name': 'Tunisian Dinar', 'symbol': 'DT'},
            # West Africa
            {'code': 'XOF', 'name': 'West African CFA Franc', 'symbol': 'CFA'},
            {'code': 'GHS', 'name': 'Ghanaian Cedi', 'symbol': '₵'},
            {'code': 'GMD', 'name': 'Gambian Dalasi', 'symbol': 'D'},
            {'code': 'GNF', 'name': 'Guinean Franc', 'symbol': 'FG'},
            {'code': 'CVE', 'name': 'Cape Verdean Escudo', 'symbol': 'Esc'},
            {'code': 'LRD', 'name': 'Liberian Dollar', 'symbol': 'L$'},
            {'code': 'MRU', 'name': 'Mauritanian Ouguiya', 'symbol': 'UM'},
            {'code': 'SLL', 'name': 'Sierra Leonean Leone', 'symbol': 'Le'},
            # Central Africa
            {'code': 'XAF', 'name': 'Central African CFA Franc', 'symbol': 'FCFA'},
            {'code': 'CDF', 'name': 'Congolese Franc', 'symbol': 'FC'},
            {'code': 'STN', 'name': 'São Tomé and Príncipe Dobra', 'symbol': 'Db'},
            {'code': 'AOA', 'name': 'Angolan Kwanza', 'symbol': 'Kz'},
            # East Africa
            {'code': 'BIF', 'name': 'Burundian Franc', 'symbol': 'FBu'},
            {'code': 'DJF', 'name': 'Djiboutian Franc', 'symbol': 'Fdj'},
            {'code': 'ERN', 'name': 'Eritrean Nakfa', 'symbol': 'Nfk'},
            {'code': 'ETB', 'name': 'Ethiopian Birr', 'symbol': 'Br'},
            {'code': 'RWF', 'name': 'Rwandan Franc', 'symbol': 'FRw'},
            {'code': 'SOS', 'name': 'Somali Shilling', 'symbol': 'Sh'},
            {'code': 'SSP', 'name': 'South Sudanese Pound', 'symbol': 'SSP'},
            {'code': 'TZS', 'name': 'Tanzanian Shilling', 'symbol': 'TSh'},
            {'code': 'UGX', 'name': 'Ugandan Shilling', 'symbol': 'USh'},
            # Southern Africa
            {'code': 'BWP', 'name': 'Botswana Pula', 'symbol': 'P'},
            {'code': 'LSL', 'name': 'Lesotho Loti', 'symbol': 'L'},
            {'code': 'MWK', 'name': 'Malawian Kwacha', 'symbol': 'MK'},
            {'code': 'MZN', 'name': 'Mozambican Metical', 'symbol': 'MT'},
            {'code': 'NAD', 'name': 'Namibian Dollar', 'symbol': 'N$'},
            {'code': 'ZAR', 'name': 'South African Rand', 'symbol': 'R'},
            {'code': 'SZL', 'name': 'Swazi Lilangeni', 'symbol': 'E'},
            {'code': 'ZMW', 'name': 'Zambian Kwacha', 'symbol': 'ZK'},
            {'code': 'ZWL', 'name': 'Zimbabwean Dollar', 'symbol': 'Z$'},
            # Indian Ocean
            {'code': 'KMF', 'name': 'Comorian Franc', 'symbol': 'CF'},
            {'code': 'MGA', 'name': 'Malagasy Ariary', 'symbol': 'Ar'},
            {'code': 'MUR', 'name': 'Mauritian Rupee', 'symbol': '₨'},
            {'code': 'SCR', 'name': 'Seychellois Rupee', 'symbol': 'SR'},
        ]

        count = 0
        for curr in currencies:
            # Check if exists
            exists = session.query(SupportedCurrency).filter_by(currency_code=curr['code']).first()
            if not exists:
                new_currency = SupportedCurrency(
                    currency_code=curr['code'],
                    currency_name=curr['name'],
                    symbol=curr['symbol']
                )
                session.add(new_currency)
                count += 1
                print(f"Adding {curr['code']}...")
        
        session.commit()
        print(f"✅ Finished! Added {count} new currencies.")

if __name__ == "__main__":
    seed_currencies()
