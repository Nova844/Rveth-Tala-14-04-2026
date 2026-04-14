import sys
sys.path.insert(0, '/Users/mkaburu/Rvethllc/rveth_core/layers/common/python')

from rvlib.database import get_db_session
from rvlib.models.business import Business

# Get a database session
session = get_db_session()

try:
    # Query for the business by name
    business = session.query(Business).filter(
        Business.business_name.ilike('%CHAVICOK OIL AND GAS%')
    ).first()
    
    if business:
        print(f"Business Found:")
        print(f"  Business ID: {business.business_id}")
        print(f"  Business Name: {business.business_name}")
        print(f"  Business Code: {business.business_code}")
        print(f"  Business Phone: {business.business_phone}")
        print(f"  Business Email: {business.business_email}")
        print(f"  Owner ID: {business.owner_id}")
        print(f"  Currency: {business.primary_currency}")
        print(f"  Location: {business.location}")
    else:
        print("No business found with name matching 'CHAVICOK OIL AND GAS'")
        
        # Let's try a broader search
        print("\nSearching for businesses with 'CHAVICOK' in name...")
        businesses = session.query(Business).filter(
            Business.business_name.ilike('%CHAVICOK%')
        ).all()
        
        if businesses:
            for biz in businesses:
                print(f"\n  - {biz.business_name} (ID: {biz.business_id})")
        else:
            print("No businesses found with 'CHAVICOK' in name")
            
finally:
    session.close()
