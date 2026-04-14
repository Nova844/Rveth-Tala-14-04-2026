"""Financial models - classifications and transactions."""
import uuid
from sqlalchemy import (
    Column, String, UUID, TIMESTAMP, ForeignKey, 
    func, DECIMAL, Date, Text, Boolean, UniqueConstraint, Index
)
from sqlalchemy.orm import relationship
from .base import Base

class Classification(Base):
    """Account classifications for double-entry bookkeeping."""
    __tablename__ = 'classifications'
    
    classification_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    business_id = Column(UUID(as_uuid=True), ForeignKey('businesses.business_id', ondelete='CASCADE'), nullable=False)
    parent_id = Column(UUID(as_uuid=True), ForeignKey('classifications.classification_id', ondelete='CASCADE'))
    name = Column(String(100), nullable=False)
    type = Column(String(50), nullable=False)  # 'Income', 'Expense', 'Asset', 'Liability', 'Equity'
    is_active = Column(Boolean, default=True)
    created_at = Column(TIMESTAMP, server_default=func.now())
    
    # Relationships
    business = relationship("Business", back_populates="classifications")
    parent = relationship("Classification", remote_side=[classification_id], backref="children")
    transactions = relationship("Transaction", back_populates="classification")
    
    # Constraints
    __table_args__ = (
        UniqueConstraint('business_id', 'name', 'parent_id', name='uq_classification_business_name_parent'),
    )
    
    def __repr__(self):
        return f"<Classification(name='{self.name}', type='{self.type}')>"


class Transaction(Base):
    """Financial transactions ledger."""
    __tablename__ = 'transactions'
    
    transaction_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    business_id = Column(UUID(as_uuid=True), ForeignKey('businesses.business_id', ondelete='CASCADE'), nullable=False)
    classification_id = Column(UUID(as_uuid=True), ForeignKey('classifications.classification_id', ondelete='RESTRICT'), nullable=False)
    transaction_date = Column(Date, nullable=False)
    description = Column(Text, nullable=False)
    amount = Column(DECIMAL(15, 2), nullable=False)  # Always positive
    currency_code = Column(String(3), ForeignKey('supported_currencies.currency_code'), nullable=False)
    type = Column(String(20), nullable=False)  # 'credit' or 'debit'
    source_document_type = Column(String(50))  # 'invoice', 'receipt', 'manual'
    source_document_id = Column(UUID(as_uuid=True))
    product_id = Column(UUID(as_uuid=True), ForeignKey('products.product_id', ondelete='SET NULL'), nullable=True)
    status = Column(String(20), default='cleared')  # 'cleared', 'pending', 'void'
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    business = relationship("Business", back_populates="transactions")
    classification = relationship("Classification", back_populates="transactions")
    currency = relationship("SupportedCurrency", foreign_keys=[currency_code])
    product = relationship("Product", back_populates="transactions")
    
    # Indexes
    __table_args__ = (
        Index('idx_transactions_business_date', 'business_id', 'transaction_date'),
    )
    
    def __repr__(self):
        return f"<Transaction(id='{self.transaction_id}', amount={self.amount}, type='{self.type}')>"