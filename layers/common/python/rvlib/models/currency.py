"""Currency model."""
from sqlalchemy import Column, String
from .base import Base

class SupportedCurrency(Base):
    """Supported currencies for the application."""
    __tablename__ = 'supported_currencies'
    
    currency_code = Column(String(3), primary_key=True)
    currency_name = Column(String(100), nullable=False)
    symbol = Column(String(10))
    
    def __repr__(self):
        return f"<SupportedCurrency(code='{self.currency_code}', name='{self.currency_name}')>"