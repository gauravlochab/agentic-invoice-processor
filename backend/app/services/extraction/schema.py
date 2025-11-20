"""
Pydantic schema for invoice extraction.
TODO(ai): Implement InvoiceExtract schema as per playbook (Phase 3).
"""
from pydantic import BaseModel, Field
from typing import List, Optional
from decimal import Decimal
from datetime import date


class LineItem(BaseModel):
    """Line item schema for extracted invoices."""
    description: str
    quantity: Optional[Decimal] = None
    unit_price: Optional[Decimal] = None
    amount: Decimal
    tax_rate: Optional[Decimal] = None


class InvoiceExtract(BaseModel):
    """
    Schema for extracted invoice data.
    Matches JSON schema in Prompt A1 from playbook.
    """
    vendor_name: str
    vendor_address: Optional[str] = None
    invoice_number: str
    invoice_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")  # YYYY-MM-DD
    currency: str
    subtotal: Optional[Decimal] = None
    tax: Optional[Decimal] = None
    total: Decimal
    due_date: Optional[str] = None
    purchase_order: Optional[str] = None
    payment_terms: Optional[str] = None
    line_items: List[LineItem]
    notes: Optional[str] = None
    
    def validate_totals(self) -> List[str]:
        """
        Validate that line items sum matches total.
        Returns list of validation errors.
        """
        errors = []
        
        if not self.line_items:
            return errors
        
        # Calculate sum of line items
        line_items_sum = sum(item.amount for item in self.line_items)
        
        # Check if subtotal matches line items sum (with small tolerance for rounding)
        if self.subtotal is not None:
            diff = abs(float(self.subtotal) - float(line_items_sum))
            if diff > 0.02:  # 2 cent tolerance
                errors.append(
                    f"Subtotal mismatch: line items sum {line_items_sum} "
                    f"but subtotal is {self.subtotal}"
                )
        
        # Check if total = subtotal + tax (if both present)
        if self.subtotal is not None and self.tax is not None:
            expected_total = float(self.subtotal) + float(self.tax)
            diff = abs(float(self.total) - expected_total)
            if diff > 0.02:  # 2 cent tolerance
                errors.append(
                    f"Total mismatch: subtotal ({self.subtotal}) + tax ({self.tax}) "
                    f"= {expected_total} but total is {self.total}"
                )
        
        return errors
