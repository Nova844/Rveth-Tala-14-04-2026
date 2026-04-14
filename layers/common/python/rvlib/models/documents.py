"""Document models - invoices, receipts, and quotes."""
import uuid
from sqlalchemy import (
    Column, String, UUID, TIMESTAMP, ForeignKey, 
    func, DECIMAL, Date, Text, JSON
)
from sqlalchemy.orm import relationship
from .base import Base


class Invoice(Base):
    """Invoice documents."""
    __tablename__ = 'invoices'
    
    invoice_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    business_id = Column(
        UUID(as_uuid=True),
        ForeignKey('businesses.business_id', ondelete='CASCADE'),
        nullable=False
    )
    invoice_number = Column(String(50), unique=True, nullable=False)
    status = Column(String(20), nullable=False)  # 'draft', 'sent', 'paid', 'void'
    invoice_date = Column(Date, nullable=False)
    due_date = Column(Date, nullable=False)

    # Monetary fields
    subtotal_amount = Column(DECIMAL(15, 2), nullable=True)  # before tax/discount
    tax_rate = Column(DECIMAL(5, 4), nullable=True)          # e.g. 0.1600 for 16%
    tax_amount = Column(DECIMAL(15, 2), nullable=True)       
    discount_amount = Column(DECIMAL(15, 2), nullable=True)  
    total_amount = Column(DECIMAL(15, 2), nullable=False)    # final amount due

    currency_code = Column(
        String(3),
        ForeignKey('supported_currencies.currency_code'),
        nullable=False
    )

    # “Items” column – what was sold
    line_items = Column(
        JSON,
        nullable=True
    )
    # Expected shape (AI-friendly):
    # [
    #   {
    #     "sku": "SKU-123",          # optional
    #     "name": "Blue T-shirt",
    #     "description": "Blue tee, size M",
    #     "quantity": 2,
    #     "unit_price": 1200.00,
    #     "discount": 0.00,
    #     "tax_rate": 0.16,
    #     "amount": 2784.00          # quantity * unit_price +/- tax/discount
    #   },
    #   ...
    # ]

    # Customer context (great for AI)
    customer_name = Column(String(255), nullable=True)   
    customer_address = Column(Text, nullable=True)       
    customer_email = Column(String(255), nullable=True)  
    customer_phone = Column(String(50), nullable=True)   

    notes = Column(Text)

    # Generic enrichment / metadata bucket
    doc_metadata = Column(
        JSON,
        nullable=True
    )  # e.g. {"source": "whatsapp", "tags": ["subscription"], "ai_summary": "...", ...}

    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    business = relationship("Business", back_populates="invoices")
    currency = relationship("SupportedCurrency", foreign_keys=[currency_code])
    receipts = relationship("Receipt", back_populates="invoice")
    
    def __repr__(self):
        return (
            f"<Invoice(number='{self.invoice_number}', "
            f"amount={self.total_amount}, status='{self.status}')>"
        )


class Receipt(Base):
    """Receipt documents."""
    __tablename__ = 'receipts'

    receipt_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    business_id = Column(
        UUID(as_uuid=True),
        ForeignKey('businesses.business_id', ondelete='CASCADE'),
        nullable=False
    )
    receipt_number = Column(String(50), unique=True, nullable=False)  # e.g., "RCP-ABC1-0001"

    invoice_id = Column(
        UUID(as_uuid=True),
        ForeignKey('invoices.invoice_id', ondelete='SET NULL')
    )

    receipt_date = Column(Date, nullable=False)

    # This maps to `amount_paid` in the OpenAPI schema
    total_amount = Column(DECIMAL(15, 2), nullable=False)

    currency_code = Column(
        String(3),
        ForeignKey('supported_currencies.currency_code'),
        nullable=False
    )

    payment_method = Column(String(50))  # 'cash', 'bank_transfer', 'card', 'mpesa', etc.

    # “Items” column – what was paid for (same shape as Invoice.line_items)
    line_items = Column(
        JSON,
        nullable=True
    )  # allows itemised receipts, even if original request only had a description

    # Short human description (“what was paid for?”) – mirrors receipt_details.description
    description = Column(Text, nullable=True)  

    # Customer context
    customer_name = Column(String(255), nullable=True)   
    customer_address = Column(Text, nullable=True)       
    customer_email = Column(String(255), nullable=True)  
    customer_phone = Column(String(50), nullable=True)   

    # Generic enrichment / metadata
    doc_metadata = Column(JSON, nullable=True)  

    notes = Column(Text)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    business = relationship("Business", back_populates="receipts")
    currency = relationship("SupportedCurrency", foreign_keys=[currency_code])
    invoice = relationship("Invoice", back_populates="receipts")
    
    def __repr__(self):
        return (
            f"<Receipt(id='{self.receipt_id}', amount={self.total_amount}, "
            f"method='{self.payment_method}')>"
        )



class Quote(Base):
    """Quote documents."""
    __tablename__ = 'quotes'
    
    quote_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    business_id = Column(UUID(as_uuid=True), ForeignKey('businesses.business_id', ondelete='CASCADE'), nullable=False)
    quote_number = Column(String(50), unique=True, nullable=False)
    status = Column(String(20), nullable=False)  # 'draft', 'sent', 'accepted', 'declined'
    quote_date = Column(Date, nullable=False)
    expiry_date = Column(Date, nullable=False)
    total_amount = Column(DECIMAL(15, 2), nullable=False)
    currency_code = Column(String(3), ForeignKey('supported_currencies.currency_code'), nullable=False)
    line_items = Column(JSON)
    notes = Column(Text)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    business = relationship("Business", back_populates="quotes")
    currency = relationship("SupportedCurrency", foreign_keys=[currency_code])
    
    def __repr__(self):
        return f"<Quote(number='{self.quote_number}', amount={self.total_amount}, status='{self.status}')>"