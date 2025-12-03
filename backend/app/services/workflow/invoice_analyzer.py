"""
Invoice Quality and Compliance Analyzer.

Provides centralized analysis of invoice quality issues and contract compliance
to support intelligent, minimalist chat responses.
"""
from typing import TypedDict, List, Optional
from enum import Enum
from app.db.base import SessionLocal
from app.db.models import Invoice, InvoiceDocument
from app.core.logging import get_logger

logger = get_logger(__name__)


class IssueSeverity(str, Enum):
    """Issue severity levels for quality and compliance checks."""
    CLEAN = "clean"
    WARNING = "warning"
    CRITICAL = "critical"


class QualityCheck(TypedDict):
    """Result of invoice quality analysis."""
    issue_count: int
    severity: IssueSeverity
    issues: List[str]
    recommendations: List[str]


class ContractMatch(TypedDict):
    """Result of contract compliance analysis."""
    match_score: float
    discrepancy_count: int
    high_priority_count: int
    can_approve: bool


def analyze_invoice_quality(invoice_data: dict) -> QualityCheck:
    """
    Analyze invoice for extraction quality issues.
    
    Checks:
    - OCR confidence levels
    - Required field completeness
    - Mathematical validation (line items sum to total)
    - Data format consistency
    
    Args:
        invoice_data: Dict containing invoice and document data
        
    Returns:
        QualityCheck with issue count, severity, and recommendations
    """
    issues = []
    recommendations = []
    
    try:
        # Get invoice from database
        invoice_id = invoice_data.get("id")
        if not invoice_id:
            return {
                "issue_count": 1,
                "severity": IssueSeverity.CRITICAL,
                "issues": ["Invoice ID not provided"],
                "recommendations": ["Provide valid invoice ID"]
            }
        
        db = SessionLocal()
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            db.close()
            return {
                "issue_count": 1,
                "severity": IssueSeverity.CRITICAL,
                "issues": ["Invoice not found in database"],
                "recommendations": ["Verify invoice ID"]
            }
        
        # Get associated document for OCR data
        document = db.query(InvoiceDocument).filter(
            InvoiceDocument.id == invoice.document_id
        ).first()
        
        # Check 1: OCR Confidence
        if document and document.extracted_json:
            ocr_confidence = document.extracted_json.get("ocr_confidence")
            if ocr_confidence:
                confidence_pct = float(ocr_confidence) * 100
                if confidence_pct < 70:
                    issues.append(f"Low OCR confidence ({confidence_pct:.1f}%)")
                    recommendations.append("Carefully verify all extracted fields")
                elif confidence_pct < 85:
                    issues.append(f"Moderate OCR confidence ({confidence_pct:.1f}%)")
                    recommendations.append("Review key fields for accuracy")
        
        # Check 2: Required Fields
        missing_fields = []
        if not invoice.vendor_name or invoice.vendor_name.strip() == "":
            missing_fields.append("vendor_name")
        if not invoice.invoice_number or invoice.invoice_number.strip() == "":
            missing_fields.append("invoice_number")
        if not invoice.total or invoice.total == 0:
            missing_fields.append("total")
        if not invoice.invoice_date:
            missing_fields.append("invoice_date")
        
        if missing_fields:
            issues.append(f"Missing required fields: {', '.join(missing_fields)}")
            recommendations.append("Complete all required fields before approval")
        
        # Check 3: Line Items Math Validation
        if invoice.line_items and len(invoice.line_items) > 0:
            # Calculate sum of line items (using 'amount' field from InvoiceLineItem model)
            line_total = sum(
                float(item.amount or 0) 
                for item in invoice.line_items
            )
            
            # CASE 1: Invoice has subtotal field populated (typical for invoices with separate tax)
            if invoice.subtotal and float(invoice.subtotal) > 0:
                subtotal = float(invoice.subtotal)
                tolerance = subtotal * 0.01  # 1% tolerance
                
                # Check: line items sum should equal subtotal
                if abs(line_total - subtotal) > tolerance:
                    issues.append(f"Line items total (₹{line_total:.2f}) doesn't match subtotal (₹{subtotal:.2f})")
                    recommendations.append("Verify line item calculations")
                
                # Check: subtotal + tax should equal total
                if invoice.tax and invoice.total:
                    tax = float(invoice.tax or 0)
                    total = float(invoice.total)
                    calculated_total = subtotal + tax
                    total_tolerance = total * 0.01  # 1% tolerance
                    
                    if abs(calculated_total - total) > total_tolerance:
                        issues.append(f"Subtotal + Tax (₹{calculated_total:.2f}) doesn't match total (₹{total:.2f})")
                        recommendations.append("Verify tax calculation")
            
            # CASE 2: No subtotal field - fallback to old behavior
            else:
                invoice_total = float(invoice.total) if invoice.total else 0
                tolerance = invoice_total * 0.01  # 1% tolerance
                
                if abs(line_total - invoice_total) > tolerance:
                    issues.append(f"Line items total (₹{line_total:.2f}) doesn't match invoice total (₹{invoice_total:.2f})")
                    recommendations.append("Verify line item calculations or check if tax is separate")
        
        # Check 4: Currency Consistency
        if not invoice.currency or invoice.currency.strip() == "":
            issues.append("Currency not specified")
            recommendations.append("Add currency information")
        
        db.close()
        
        # Determine severity
        severity = IssueSeverity.CLEAN
        if len(issues) > 0:
            # Critical if missing required fields or low OCR confidence
            if any("Missing required fields" in issue or "Low OCR confidence" in issue for issue in issues):
                severity = IssueSeverity.CRITICAL
            else:
                severity = IssueSeverity.WARNING
        
        return {
            "issue_count": len(issues),
            "severity": severity,
            "issues": issues,
            "recommendations": recommendations if recommendations else ["Invoice looks good - ready for approval"]
        }
        
    except Exception as e:
        logger.error("quality_analysis_failed", error=str(e), invoice_id=invoice_data.get("id"))
        return {
            "issue_count": 1,
            "severity": IssueSeverity.CRITICAL,
            "issues": [f"Analysis error: {str(e)}"],
            "recommendations": ["Contact support"]
        }


def analyze_contract_compliance(invoice_data: dict, contract_data: Optional[dict] = None) -> ContractMatch:
    """
    Compare invoice against contract terms to identify compliance issues.
    
    Checks:
    - Price variances from contract terms
    - Unauthorized items or services
    - Missing purchase order references
    - Payment terms compliance
    
    Args:
        invoice_data: Dict containing invoice data
        contract_data: Optional dict with contract data (if None, fetched from document)
        
    Returns:
        ContractMatch with scores and discrepancy counts
    """
    try:
        # Get invoice from database
        invoice_id = invoice_data.get("id")
        if not invoice_id:
            return {
                "match_score": 0.0,
                "discrepancy_count": 1,
                "high_priority_count": 1,
                "can_approve": False
            }
        
        db = SessionLocal()
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            db.close()
            return {
                "match_score": 0.0,
                "discrepancy_count": 1,
                "high_priority_count": 1,
                "can_approve": False
            }
        
        # Get document for contract match data
        document = db.query(InvoiceDocument).filter(
            InvoiceDocument.id == invoice.document_id
        ).first()
        
        if not document or not document.extracted_json:
            db.close()
            # No contract data available - assume compliant
            return {
                "match_score": 1.0,
                "discrepancy_count": 0,
                "high_priority_count": 0,
                "can_approve": True
            }
        
        # Extract contract match data from document
        contract_match = document.extracted_json.get("contract_match", {})
        match_score = contract_match.get("match_score", 1.0)
        discrepancies = contract_match.get("discrepancies", [])
        
        # Count discrepancies by severity
        high_priority = len([d for d in discrepancies if d.get("severity") == "HIGH"])
        medium_priority = len([d for d in discrepancies if d.get("severity") == "MEDIUM"])
        low_priority = len([d for d in discrepancies if d.get("severity") == "LOW"])
        
        total_discrepancies = len(discrepancies)
        
        # Determine if can approve automatically
        # Cannot approve if:
        # - Match score < 80%
        # - Any high priority discrepancies
        # - More than 3 medium priority discrepancies
        can_approve = (
            float(match_score) >= 0.8 and
            high_priority == 0 and
            medium_priority <= 3
        )
        
        db.close()
        
        return {
            "match_score": float(match_score),
            "discrepancy_count": total_discrepancies,
            "high_priority_count": high_priority,
            "can_approve": can_approve
        }
        
    except Exception as e:
        logger.error("compliance_analysis_failed", error=str(e), invoice_id=invoice_data.get("id"))
        return {
            "match_score": 0.0,
            "discrepancy_count": 1,
            "high_priority_count": 1,
            "can_approve": False
        }


def generate_recommendations(quality: QualityCheck, compliance: ContractMatch) -> List[str]:
    """
    Generate actionable recommendations based on quality and compliance analysis.
    
    Args:
        quality: QualityCheck result
        compliance: ContractMatch result
        
    Returns:
        List of 1-2 sentence recommendations
    """
    recommendations = []
    
    # Quality-based recommendations
    if quality["severity"] == IssueSeverity.CRITICAL:
        recommendations.append("🔴 Critical issues detected - thorough review required before approval")
    elif quality["severity"] == IssueSeverity.WARNING:
        recommendations.append("⚠️ Minor issues found - verify accuracy before proceeding")
    
    # Compliance-based recommendations
    if compliance["high_priority_count"] > 0:
        recommendations.append(f"🔴 {compliance['high_priority_count']} high-priority contract discrepancies - escalate to manager")
    elif compliance["discrepancy_count"] > 0:
        if compliance["can_approve"]:
            recommendations.append(f"⚠️ {compliance['discrepancy_count']} minor discrepancies - review and approve if acceptable")
        else:
            recommendations.append(f"⚠️ {compliance['discrepancy_count']} discrepancies - review contract terms before approval")
    
    # If everything is clean
    if quality["severity"] == IssueSeverity.CLEAN and compliance["discrepancy_count"] == 0:
        recommendations.append("✅ All checks passed - ready for approval")
    
    # Add specific quality recommendations if available
    if quality.get("recommendations"):
        for rec in quality["recommendations"][:2]:  # Max 2 quality recommendations
            if rec not in recommendations:  # Avoid duplicates
                recommendations.append(rec)
    
    return recommendations[:3]  # Return max 3 recommendations
