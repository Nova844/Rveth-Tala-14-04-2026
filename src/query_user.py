import sys
import uuid
sys.path.insert(0, '/Users/mkaburu/Rvethllc/rveth_core/layers/common/python')

from rvlib.database import get_db_session
from rvlib.models.user import User

# Get a database session
session = get_db_session()

target_user_id = sys.argv[1] if len(sys.argv) > 1 else 'e7807451-5ef2-433d-8c9d-c1deb164e862'

try:
    print(f"Querying for User ID: {target_user_id}...")
    
    user = session.query(User).filter(
        User.user_id == target_user_id
    ).first()
    
    if user:
        print(f"\nUser Found:")
        print(f"  User ID: {user.user_id}")
        print(f"  Phone: {user.whatsapp_phone_number}")
        print(f"  First Name: {user.first_name}")
        print(f"  Last Name: {user.last_name}")
        print(f"  Email: {user.email}")
        print(f"  Status: {user.status}")
        print(f"  Created At: {user.created_at}")
        
        # Also print businesses owned by this user
        if user.businesses_owned:
            print(f"\n  Businesses Owned ({len(user.businesses_owned)}):")
            for biz in user.businesses_owned:
                print(f"    - {biz.business_name} (ID: {biz.business_id})")
        else:
             print(f"\n  Businesses Owned: None")

    else:
        print(f"No user found with ID: {target_user_id}")
            
finally:
    session.close()
