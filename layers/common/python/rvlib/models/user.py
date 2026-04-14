"""User model with complete relationships."""
import uuid
from sqlalchemy import (
    Column, String, UUID, TIMESTAMP, ForeignKey, func
)
from sqlalchemy.orm import relationship, Mapped
from .base import Base

class User(Base):
    """Application user."""
    __tablename__ = 'users'
    
    user_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    whatsapp_phone_number: Mapped[str] = Column(String(30), unique=True, nullable=False)
    first_name = Column(String(100))
    last_name = Column(String(100))
    email = Column(String(255), unique=True)
    tier_id = Column(UUID(as_uuid=True), ForeignKey('subscription_tiers.tier_id'))
    status = Column(String(20), default='pending_verification')
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    subscription_tier = relationship("SubscriptionTier", back_populates="users")
    businesses_owned = relationship("Business", back_populates="owner", cascade="all, delete-orphan")
    business_memberships = relationship("BusinessMember", back_populates="user", cascade="all, delete-orphan")
    subscription_payments = relationship("SubscriptionPayment", back_populates="user")
    
    @property
    def e164_phone_number(self) -> str:
        """
        Returns the phone number in E.164 format (e.g., '+234...'),
        stripping any prefixes.
        """
        if self.whatsapp_phone_number and self.whatsapp_phone_number.startswith('whatsapp:'):
            return self.whatsapp_phone_number.replace('whatsapp:', '', 1)
        return self.whatsapp_phone_number

    def __repr__(self):
        return f"<User(user_id='{self.user_id}', phone='{self.whatsapp_phone_number}')>"