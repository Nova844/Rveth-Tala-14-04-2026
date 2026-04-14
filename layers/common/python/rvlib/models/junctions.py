"""
Data models for junction tables (many-to-many relationships).
"""
import uuid
from sqlalchemy import (
    Column, String, UUID, TIMESTAMP, ForeignKey, func, DECIMAL, PrimaryKeyConstraint
)
from .base import Base

class SubscriptionPayment(Base):
    """Represents a payment made by a user for a subscription."""
    __tablename__ = 'subscription_payments'

    payment_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='RESTRICT'), nullable=False)
    tier_id = Column(UUID(as_uuid=True), ForeignKey('subscription_tiers.tier_id'), nullable=False)
    amount_paid = Column(DECIMAL(10, 2), nullable=False)
    currency_code = Column(String(3), default='NGN')
    payment_status = Column(String(20), nullable=False)
    gateway_reference = Column(String(255), unique=True)
    paid_at = Column(TIMESTAMP, nullable=False)
    created_at = Column(TIMESTAMP, server_default=func.now())

    def __repr__(self):
        return f"<SubscriptionPayment(id='{self.payment_id}', status='{self.payment_status}')>"

