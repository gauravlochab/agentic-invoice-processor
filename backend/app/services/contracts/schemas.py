"""
Contract term schemas for structured contract data extraction and validation.
"""
from pydantic import BaseModel, Field
from typing import List, Optional
from decimal import Decimal


class ServiceRate(BaseModel):
    """Contract service rate definition"""
    service_name: str
    rate: Decimal
    unit: str  # "hour", "unit", "project", etc.
    description: Optional[str] = None


class PaymentTerms(BaseModel):
    """Contract payment terms"""
    net_days: int  # Payment due in X days
    discount_percent: Optional[Decimal] = None
    discount_days: Optional[int] = None  # Early payment discount
    late_fee_percent: Optional[Decimal] = None


class VolumeDiscount(BaseModel):
    """Volume-based discount threshold"""
    threshold_amount: Decimal
    discount_percent: Decimal


class ContractTerms(BaseModel):
    """Structured contract terms extracted from PDF"""
    service_rates: List[ServiceRate] = Field(default_factory=list)
    payment_terms: PaymentTerms
    covered_services: List[str] = Field(default_factory=list)
    billing_frequency: str  # "monthly", "quarterly", "annual", "as-needed"
    volume_discounts: List[VolumeDiscount] = Field(default_factory=list)
    max_monthly_amount: Optional[Decimal] = None
    max_annual_amount: Optional[Decimal] = None
    special_terms: Optional[str] = None
    auto_renewal: bool = False
    notice_period_days: Optional[int] = None


class EnhancedDiscrepancy(BaseModel):
    """Enhanced discrepancy with categorization"""
    id: str
    category: str  # "rate", "service_coverage", "payment_terms", "quantity", "frequency", "date", "currency"
    field: str
    invoice_value: Optional[str] = None
    contract_value: Optional[str] = None
    severity: str  # "critical", "high", "medium", "low"
    details: str
    suggested_action: Optional[str] = None  # "accept", "override", "escalate"
    auto_resolvable: bool = False
