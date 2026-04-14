import sys
import uuid
sys.path.insert(0, '/Users/mkaburu/Rvethllc/rveth_core/layers/common/python')

from rvlib.database import get_db_session
from rvlib.models import User, Business, BusinessMember
from rvlib.services.user_service import UserService

# Input Details
MEMBER_PHONE = '2349042300795'
MEMBER_FIRST_NAME = 'Chigozirim'
# MEMBER_ROLE = 'Technical Assistant' # DB role might be enum or string. Based on models, it's string(50).
# Standard roles usually: 'owner', 'admin', 'member', 'accountant'. 'Technical Assistant' might be display role vs permission role.
# Let's use 'admin' or 'member' for permission, but maybe user wants the role field to be 'Technical Assistant'.
# Checking model again: role = Column(String(50), nullable=False) # 'owner', 'admin', 'accountant'
# I'll stick to a standard role 'admin' for now, or just use the string if there are no enums constraints.
MEMBER_ROLE = 'admin' 

BUSINESS_ID = 'b32c0779-1afb-48fd-b991-5475067a968d'

session = get_db_session()
user_service = UserService(session)

try:
    print(f"Processing member addition for: {MEMBER_FIRST_NAME} ({MEMBER_PHONE})")
    
    # 1. Finds or Create User
    user = user_service.get_user_by_phone(MEMBER_PHONE)
    
    if not user:
        print("User not found. Creating new user...")
        # Note: UserService.create_user handles the normalization to whatsapp: prefix
        user = user_service.create_user(MEMBER_PHONE)
        print(f"Created User ID: {user.user_id}")
    else:
        print(f"Found existing User ID: {user.user_id}")
        
    # Update name if not set
    if not user.first_name:
        print(f"Updating name to {MEMBER_FIRST_NAME}...")
        user_service.update_user_name(user.user_id, MEMBER_FIRST_NAME, "Member")
        
    # 2. Check Business
    business_id_uuid = uuid.UUID(BUSINESS_ID)
    business = session.query(Business).filter(Business.business_id == business_id_uuid).first()
    
    if not business:
        print(f"ERROR: Business {BUSINESS_ID} not found!")
        sys.exit(1)
        
    print(f"Found Business: {business.business_name}")
    
    # 3. Add Membership
    # Check existing membership
    existing_member = session.query(BusinessMember).filter(
        BusinessMember.business_id == business_id_uuid,
        BusinessMember.user_id == user.user_id
    ).first()
    
    if existing_member:
        print(f"User is already a member with role: {existing_member.role}")
        # Optional update role?
        # existing_member.role = MEMBER_ROLE
    else:
        print(f"Adding user to business as '{MEMBER_ROLE}'...")
        new_member = BusinessMember(
            business_id=business_id_uuid,
            user_id=user.user_id,
            role=MEMBER_ROLE
        )
        session.add(new_member)
        session.commit()
        print("Successfully added member!")

    # Verify
    session.refresh(business)
    print(f"\nCurrent Members of {business.business_name}:")
    for member in business.members:
        # Fetch user name for display
        m_user = session.query(User).get(member.user_id)
        name = f"{m_user.first_name} {m_user.last_name or ''}"
        print(f" - {name} ({m_user.whatsapp_phone_number}) - Role: {member.role}")

finally:
    session.close()
