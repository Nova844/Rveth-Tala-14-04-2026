"""Product model."""
import uuid
from sqlalchemy import (
    Column, String, UUID, TIMESTAMP, ForeignKey, Boolean,
    func, Integer, Text, Numeric, DECIMAL, JSON
)
from sqlalchemy.orm import relationship
from .base import Base

class Product(Base):
    """Product entity for inventory management."""
    __tablename__ = 'products'

    product_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    business_id = Column(UUID(as_uuid=True), ForeignKey('businesses.business_id', ondelete='CASCADE'), nullable=False)
    name = Column(String(255), nullable=False)
    product_code = Column(String(10), nullable=True) # Short 4-char code
    description = Column(Text)
    unit_price = Column(DECIMAL(15, 2), nullable=False)
    unit_cost = Column(DECIMAL(15, 2), nullable=True)  # Cost of goods sold (what you paid)
    stock = Column(Integer, default=0)
    category = Column(String(100), nullable=True)  # e.g., "Footwear", "Electronics"
    tags = Column(JSON, nullable=True)  # e.g., ["seasonal", "bestseller", "clearance"]
    low_stock_threshold = Column(Integer, default=3)  # Alert when stock falls below this
    is_active = Column(Boolean, default=True)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())

    # Relationships
    business = relationship("Business", back_populates="products")
    transactions = relationship("Transaction", back_populates="product")

    def __repr__(self):
        return f"<Product(product_id='{self.product_id}', name='{self.name}')>"
