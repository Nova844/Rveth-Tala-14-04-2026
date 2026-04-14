"""Subscription and tier models."""
import uuid
from sqlalchemy import (
    Column, String, UUID, TIMESTAMP, ForeignKey, 
    DECIMAL, Boolean, func
)
from sqlalchemy.orm import relationship
from .base import Base

class SubscriptionTier(Base):
    """Subscription tier definitions."""
    __tablename__ = 'subscription_tiers'
    
    tier_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tier_name = Column(String(50), unique=True, nullable=False)
    tier_code = Column(String(20), unique=True, nullable=False)
    monthly_price = Column(DECIMAL(10, 2))
    is_active = Column(Boolean, default=True)
    created_at = Column(TIMESTAMP, server_default=func.now())
    
    # Relationships
    users = relationship("User", back_populates="subscription_tier")
    payments = relationship("SubscriptionPayment", back_populates="tier")
    
    def __repr__(self):
        return f"<SubscriptionTier(tier_name='{self.tier_name}', tier_code='{self.tier_code}')>"


class SubscriptionPayment(Base):
    """Track subscription payments."""
    __tablename__ = 'subscription_payments'
    
    payment_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='RESTRICT'), nullable=False)
    tier_id = Column(UUID(as_uuid=True), ForeignKey('subscription_tiers.tier_id'), nullable=False)
    amount_paid = Column(DECIMAL(10, 2), nullable=False)
    currency_code = Column(String(3), default='NGN')
    payment_status = Column(String(20), nullable=False)  # 'succeeded', 'failed', 'pending'
    gateway_reference = Column(String(255), unique=True)
    paid_at = Column(TIMESTAMP, nullable=False)
    created_at = Column(TIMESTAMP, server_default=func.now())
    
    # Relationships
    user = relationship("User", back_populates="subscription_payments")
    tier = relationship("SubscriptionTier", back_populates="payments")
    
    def __repr__(self):
        return f"<SubscriptionPayment(payment_id='{self.payment_id}', status='{self.payment_status}')>"