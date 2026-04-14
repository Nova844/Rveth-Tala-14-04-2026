"""Business model with complete relationships."""
import uuid
from sqlalchemy import (
    Column, String, UUID, TIMESTAMP, ForeignKey, 
    func, Integer, event, text, Text
)
from sqlalchemy.orm import relationship
from .base import Base
import random

class Business(Base):
    """Business entity."""
    __tablename__ = 'businesses'

    business_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False)
    business_name = Column(String(255), nullable=False)
    business_phone = Column(String(20), nullable=True)
    business_email = Column(String(255), nullable=True)
    business_code = Column(String(4), unique=True, nullable=False)
    category = Column(String(100), nullable=True)
    primary_currency = Column(String(3), ForeignKey('supported_currencies.currency_code'), default='NGN')
    current_invoice_number = Column(Integer, default=1)
    current_quote_number = Column(Integer, default=1)
    current_receipt_number = Column(Integer, default=1)
    location = Column(Text, nullable=True)
    logo_url = Column(Text, nullable=True)
    logo_s3_key = Column(String(1024), nullable=True)
    logo_uploaded_at = Column(TIMESTAMP, nullable=True)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    owner = relationship("User", back_populates="businesses_owned")
    currency = relationship("SupportedCurrency", foreign_keys=[primary_currency])
    members = relationship("BusinessMember", back_populates="business", cascade="all, delete-orphan")
    classifications = relationship("Classification", back_populates="business", cascade="all, delete-orphan")
    transactions = relationship("Transaction", back_populates="business", cascade="all, delete-orphan")
    invoices = relationship("Invoice", back_populates="business", cascade="all, delete-orphan")
    receipts = relationship("Receipt", back_populates="business", cascade="all, delete-orphan")
    quotes = relationship("Quote", back_populates="business", cascade="all, delete-orphan")
    products = relationship("Product", back_populates="business", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Business(business_id='{self.business_id}', name='{self.business_name}')>"


class BusinessMember(Base):
    """Business membership junction table."""
    __tablename__ = 'business_members'
    
    business_id = Column(UUID(as_uuid=True), ForeignKey('businesses.business_id', ondelete='CASCADE'), primary_key=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='CASCADE'), primary_key=True)
    role = Column(String(50), nullable=False)  # 'owner', 'admin', 'accountant'
    
    # Relationships
    business = relationship("Business", back_populates="members")
    user = relationship("User", back_populates="business_memberships")
    
    def __repr__(self):
        return f"<BusinessMember(business_id='{self.business_id}', user_id='{self.user_id}', role='{self.role}')>"


def generate_business_code():
    """Generate a unique 4-character business code."""
    return ''.join(random.choices('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789', k=4))


@event.listens_for(Business, 'before_insert')
def set_business_code(mapper, connection, target):
    """Auto-generate business code before insert if not set."""
    if target.business_code is None:
        # Keep generating until we find a unique one
        while True:
            code = generate_business_code()
            
            # Use the text() construct and bind parameters for safety
            query = text("SELECT 1 FROM businesses WHERE business_code = :code")
            result = connection.execute(query, {"code": code}).fetchone()
            
            # Check if the result is None (meaning no row was found)
            if result is None:
                target.business_code = code
                break