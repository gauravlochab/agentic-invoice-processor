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
    # Core metadata (extracted from contract - optional to handle partial extractions)
    vendor_name: Optional[str] = None
    start_date: Optional[str] = None  # YYYY-MM-DD format
    end_date: Optional[str] = None  # YYYY-MM-DD format
    currency: Optional[str] = None
    contract_number: Optional[str] = None
    contract_value: Optional[Decimal] = None
    
    # Financial terms
    service_rates: List[ServiceRate] = Field(default_factory=list)
    payment_terms: Optional[PaymentTerms] = None
    billing_frequency: Optional[str] = None  # "monthly", "quarterly", "annual", "as-needed"
    
    # Service coverage
    covered_services: List[str] = Field(default_factory=list)
    scope_of_work: Optional[str] = None
    deliverables: List[str] = Field(default_factory=list)
    
    # Volume & limits
    volume_discounts: List[VolumeDiscount] = Field(default_factory=list)
    max_monthly_amount: Optional[Decimal] = None
    max_annual_amount: Optional[Decimal] = None
    
    # Contract management
    auto_renewal: bool = False
    renewal_terms: Optional[str] = None
    notice_period_days: Optional[int] = None
    termination_clauses: Optional[str] = None
    penalties: Optional[str] = None
    sla_terms: Optional[str] = None
    special_terms: Optional[str] = None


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
