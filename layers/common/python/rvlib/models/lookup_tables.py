"""
Data models for simple lookup tables.
"""
import uuid
from sqlalchemy import (
    Column, String, UUID, TIMESTAMP, func, Boolean, DECIMAL
)
from .base import Base

class SubscriptionTier(Base):
    """Represents a subscription plan."""
    __tablename__ = 'subscription_tiers'

    tier_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tier_name = Column(String(50), unique=True, nullable=False)
    tier_code = Column(String(20), unique=True, nullable=False)
    monthly_price = Column(DECIMAL(10, 2))
    is_active = Column(Boolean, default=True)
    created_at = Column(TIMESTAMP, server_default=func.now())

    def __repr__(self):
        return f"<SubscriptionTier(tier_code='{self.tier_code}', name='{self.tier_name}')>"

class SupportedCurrency(Base):
    """Represents a supported currency."""
    __tablename__ = 'supported_currencies'

    currency_code = Column(String(3), primary_key=True)
    currency_name = Column(String(100), nullable=False)
    symbol = Column(String(10))

    def __repr__(self):
        return f"<SupportedCurrency(code='{self.currency_code}', name='{self.currency_name}')>"

