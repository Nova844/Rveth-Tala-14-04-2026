"""
Service layer for business-related operations.
"""
from sqlalchemy.orm import Session
from uuid import UUID
from ..models import Business

class BusinessService:
    """Handles business operations including invoice numbering."""
    
    def __init__(self, session: Session):
        self.session = session
    
    def get_next_invoice_number(self, business_id: UUID) -> str:
        """
        Gets the next invoice number for a business and increments the counter.
        Format: INV-{business_code}-{padded_number}

        Uses database-level pessimistic locking to prevent race conditions
        when multiple concurrent requests try to get invoice numbers.

        Returns:
            str: The next invoice number (e.g., "INV-AB12-0042")
        """
        # Use FOR UPDATE lock to prevent concurrent access
        # This ensures only one transaction can read/modify the counter at a time
        business = self.session.query(Business).filter(
            Business.business_id == business_id
        ).with_for_update().first()

        if not business:
            raise ValueError("Business not found")

        # Get current number and increment
        current_num = business.current_invoice_number
        invoice_number = f"INV-{business.business_code}-{current_num:04d}"

        # Increment for next time
        business.current_invoice_number = current_num + 1
        self.session.commit()

        return invoice_number
    
    def reset_invoice_number(self, business_id: UUID, start_from: int = 1):
        """
        Resets the invoice counter for a business.
        Use this if user wants to start from a specific number.
        """
        business = self.session.query(Business).filter(
            Business.business_id == business_id
        ).first()
        
        if not business:
            raise ValueError("Business not found")
        
        business.current_invoice_number = start_from
        self.session.commit()
        
        return True
    
    def get_next_receipt_number(self, business_id: UUID) -> str:
        """
        Gets the next receipt number for a business and increments the counter.
        Format: RCP-{business_code}-{padded_number}

        Uses database-level pessimistic locking to prevent race conditions
        when multiple concurrent requests try to get receipt numbers.

        Returns:
            str: The next receipt number (e.g., "RCP-AB12-0042")
        """
        # Use FOR UPDATE lock to prevent concurrent access
        # This ensures only one transaction can read/modify the counter at a time
        business = self.session.query(Business).filter(
            Business.business_id == business_id
        ).with_for_update().first()

        if not business:
            raise ValueError("Business not found")

        # Get current number and increment
        current_num = business.current_receipt_number
        receipt_number = f"RCP-{business.business_code}-{current_num:04d}"

        # Increment for next time
        business.current_receipt_number = current_num + 1
        self.session.commit()

        return receipt_number