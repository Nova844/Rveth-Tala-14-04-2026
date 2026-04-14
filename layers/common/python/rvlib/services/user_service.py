"""
Service layer for user and business-related logic.
"""
from sqlalchemy.orm import Session
from uuid import UUID
from ..models import User, Business, SubscriptionTier, BusinessMember

class UserService:
    """Handles CRUD operations for Users and Businesses."""
    
    def __init__(self, session: Session):
        self.session = session

    def _normalize_phone_for_storage(self, phone_number: str) -> str:
        """
        Ensures the phone number is in the canonical format for DB storage.
        Standardizes on 'whatsapp:' prefix with NO plus sign.
        Example: '+234...' -> 'whatsapp:234...'
                 '234...' -> 'whatsapp:234...'
        """
        if not phone_number:
            return phone_number

        # Handle existing prefix
        number_part = phone_number
        if phone_number.startswith('whatsapp:'):
            number_part = phone_number.split(':', 1)[1]

        # Strip leading +
        number_part = number_part.lstrip('+')

        return number_part

    def get_user_by_phone(self, phone_number: str) -> User | None:
        """Retrieves a user by their WhatsApp phone number.
        Accepts both prefixed ('whatsapp:+...') and non-prefixed ('+...') numbers.
        """
        canonical_phone = self._normalize_phone_for_storage(phone_number)
        return self.session.query(User).filter(User.whatsapp_phone_number == canonical_phone).first()

    def create_user(self, phone_number: str, tier_code: str = 'FREE') -> User:
        """Creates a new user with a phone number and assigns them to a subscription tier."""
        canonical_phone = self._normalize_phone_for_storage(phone_number)
        
        # Check if user already exists to prevent errors on unique constraint
        existing_user = self.get_user_by_phone(canonical_phone)
        if existing_user:
            return existing_user

        # Get the tier
        tier = self.session.query(SubscriptionTier).filter(
            SubscriptionTier.tier_code == tier_code
        ).first()
        
        new_user = User(
            whatsapp_phone_number=canonical_phone, # Use the canonical format
            tier_id=tier.tier_id if tier else None,
            status='pending_verification'
        )
        self.session.add(new_user)
        self.session.commit()
        self.session.refresh(new_user)
        return new_user

    def update_user_name(self, user_id: UUID, first_name: str, last_name: str = None) -> User:
        """Updates a user's first and last name and updates status to 'name_captured'."""
        user = self.session.query(User).filter(User.user_id == user_id).first()
        if not user:
            raise ValueError("User not found")
        
        user.first_name = first_name
        if last_name:
            user.last_name = last_name
        
        # Update status if name is captured
        if user.first_name and user.status == 'pending_verification':
            user.status = 'name_captured'
            
        self.session.commit()
        self.session.refresh(user)
        return user

    def get_user_businesses(self, user_id: UUID) -> list[Business]:
        """Retrieves all businesses a user belongs to (owned or member)."""
        return self.session.query(Business).join(BusinessMember).filter(
            BusinessMember.user_id == user_id
        ).all()

    def create_business(self, user_id: UUID, business_name: str, category: str = None, 
                       primary_currency: str = 'NGN', location: str = None, business_phone: str = None, business_email: str = None) -> Business:
        """Creates a new business for a user and updates user status to 'active'."""
        # Check if user exists
        user = self.session.query(User).filter(User.user_id == user_id).first()
        if not user:
            raise ValueError("Owner user not found")
            
        new_business = Business(
            owner_id=user_id,
            business_name=business_name,
            category=category,
            primary_currency=primary_currency,
            location=location,
            business_phone=business_phone,
            business_email=business_email
        )
        self.session.add(new_business)
        self.session.flush()  # Get business_id for the member entry
        
        # Create business member entry
        owner_member = BusinessMember(
            business_id=new_business.business_id,
            user_id=user_id,
            role='owner'
        )
        self.session.add(owner_member)
        
        # Update user status to active
        user.status = 'active'
        
        self.session.commit()
        self.session.refresh(new_business)
        return new_business
    
    def get_user_onboarding_stage(self, phone_number: str) -> dict:
        """
        Determines where the user is in the onboarding process.
        
        Returns:
            {
                "stage": "new_user" | "needs_name" | "needs_business" | "active",
                "user": User object or None,
                "businesses": List[Business] or []
            }
        """
        user = self.get_user_by_phone(phone_number)
        
        # Stage 1: Brand new user
        if not user:
            return {
                "stage": "new_user",
                "user": None,
                "businesses": []
            }
        
        # Stage 2: User exists but no name
        if not user.first_name:
            return {
                "stage": "needs_name",
                "user": user,
                "businesses": []
            }
        
        # Stage 3: User has name but no business
        businesses = self.get_user_businesses(user.user_id)
        if not businesses:
            return {
                "stage": "needs_business",
                "user": user,
                "businesses": []
            }
        
        # Stage 4: Fully onboarded
        return {
            "stage": "active",
            "user": user,
            "businesses": businesses
        }