"""
LangGraph workflow state definition.
Enhanced state for invoice processing with human-in-the-loop.
"""
from typing import TypedDict, Optional, List, Dict, Any
from datetime import datetime


class InvoiceState(TypedDict, total=False):
    """
    State for invoice processing workflow.
    Tracks the complete lifecycle from document upload to export.
    """
    # Document identification
    document_id: str
    invoice_id: Optional[str]
    
    # OCR phase
    raw_text: str
    ocr_confidence: float
    ocr_method: str
    
    # Extraction phase
    extracted: Dict[str, Any]
    extraction_confidence: float
    validation_errors: List[str]
    
    # Contract validation phase
    contract_id: Optional[str]
    discrepancies: List[Dict[str, Any]]
    match_score: float
    
    # Workflow control
    status: str  # EXTRACT|VALIDATE|PERSIST|ACCURACY_REVIEW|COMPLIANCE_REVIEW|APPROVED|REJECTED
    error: Optional[str]
    
    # Human review data
    accuracy_approved: Optional[bool]
    compliance_approved: Optional[bool]
    reviewer_comments: Optional[str]
    corrections: Optional[Dict[str, Any]]
    
    # Metadata
    created_at: str
    updated_at: str
    next_action: Optional[str]  # For resume commands
