"""
Custom Chat Agent using pure LangGraph primitives.
Built to avoid broken LangChain 1.0.7 imports (InjectedState issue).
Uses the same StateGraph + checkpointing pattern as invoice workflow.
"""
from typing import TypedDict, Annotated, Sequence, Dict, Any
from datetime import datetime
import uuid
import re
from operator import add

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END

from app.db.base import SessionLocal
from app.db.models import Invoice, InvoiceDocument, InvoiceReview, InvoiceStatusLog
from app.services.workflow.graph import get_workflow
from app.services.workflow.invoice_analyzer import (
    analyze_invoice_quality,
    analyze_contract_compliance,
    generate_recommendations
)
from app.services.workflow.response_formatter import (
    format_minimalist_response,
    format_list_response,
    format_info_response,
    format_compliance_response,
    format_approval_response,
    format_rejection_response,
    generate_quick_actions
)
from app.core.logging import get_logger

logger = get_logger(__name__)

# Configuration
CONVERSATION_HISTORY_LIMIT = 20  # Number of previous messages to include for context


# ===== CHAT STATE =====

class ChatAgentState(TypedDict):
    """State for chat agent - messages accumulate using add operator."""
    messages: Annotated[Sequence[BaseMessage], add]


# ===== HELPER FUNCTIONS =====

def get_invoice_by_number_or_id(invoice_ref: str):
    """
    Get invoice by invoice number (e.g., INV-001) or UUID.
    
    Args:
        invoice_ref: Invoice number (INV-XXX) or invoice ID (UUID)
    
    Returns:
        Invoice object or None
    """
    db = SessionLocal()
    try:
        # First try as invoice number
        invoice = db.query(Invoice).filter(Invoice.invoice_number == invoice_ref).first()
        
        # If not found, try as UUID
        if not invoice:
            try:
                import uuid as uuid_module
                invoice_id = uuid_module.UUID(invoice_ref)
                invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
            except (ValueError, AttributeError):
                # Not a valid UUID, invoice not found
                pass
        
        return invoice
    finally:
        db.close()


# ===== TOOL DEFINITIONS =====

@tool
def find_invoice_by_reference(reference: str, vendor_name: str = None) -> str:
    """
    Intelligently find an invoice by ANY reference format the user provides.
    
    This tool handles:
    - Exact invoice numbers: "INV-001", "INV-002"
    - Partial numbers: "001", "002", "2"
    - Natural language: "invoice 2", "invoice two", "#2"
    - UUID: Full invoice ID
    - Vendor name filtering: "invoice 001 from Gaurav"
    
    Args:
        reference: Any invoice reference from the user (number, partial number, natural text, etc.)
        vendor_name: Optional vendor name to filter by (e.g., "Gaurav", "Peter", "KARAN")
    
    Returns:
        JSON string with invoice details or error message
    """
    try:
        import json
        import re
        
        db = SessionLocal()
        
        # Clean the reference
        ref_clean = reference.strip().upper()
        
        # Extract vendor name from reference if embedded (e.g., "invoice 001 from Gaurav")
        vendor_filter = vendor_name
        if not vendor_filter:
            vendor_match = re.search(r'(?:from|by|vendor)\s+(\w+)', reference, re.IGNORECASE)
            if vendor_match:
                vendor_filter = vendor_match.group(1)
        
        # Extract just the number from various formats
        # "invoice 2", "invoice #2", "#2", "002", "2", etc.
        number_match = re.search(r'(\d+)', ref_clean)
        
        if number_match:
            num_str = number_match.group(1)
            
            # Build base query with optional vendor filter
            def apply_vendor_filter(query):
                if vendor_filter:
                    return query.filter(Invoice.vendor_name.ilike(f"%{vendor_filter}%"))
                return query
            
            # Try multiple formats to find the invoice
            # 1. Try exact match first
            query = apply_vendor_filter(db.query(Invoice).filter(Invoice.invoice_number == ref_clean))
            invoice = query.first()
            
            # 2. Try INV-XXX format with zero padding
            if not invoice:
                padded = f"INV-{num_str.zfill(3)}"
                query = apply_vendor_filter(db.query(Invoice).filter(Invoice.invoice_number == padded))
                invoice = query.first()
            
            # 3. Try without padding
            if not invoice:
                unpadded = f"INV-{num_str}"
                query = apply_vendor_filter(db.query(Invoice).filter(Invoice.invoice_number == unpadded))
                invoice = query.first()
            
            # 4. Try partial match on invoice number
            if not invoice:
                query = apply_vendor_filter(db.query(Invoice).filter(Invoice.invoice_number.contains(num_str)))
                invoice = query.first()
            
            # 5. Try as UUID (no vendor filter for UUID)
            if not invoice and not vendor_filter:
                try:
                    import uuid as uuid_module
                    invoice_id = uuid_module.UUID(reference)
                    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
                except (ValueError, AttributeError):
                    pass
            
            if invoice:
                # Build invoice dict for formatter
                invoice_dict = {
                    "id": str(invoice.id),
                    "invoice_number": invoice.invoice_number,
                    "vendor_name": invoice.vendor_name,
                    "total": float(invoice.total) if invoice.total else 0,
                    "currency": invoice.currency,
                    "status": invoice.status
                }
                
                # Check for discrepancies
                has_discrepancies = False
                document = db.query(InvoiceDocument).filter(
                    InvoiceDocument.id == invoice.document_id
                ).first()
                if document and document.extracted_json:
                    discrepancies = document.extracted_json.get("contract_match", {}).get("discrepancies", [])
                    has_discrepancies = len(discrepancies) > 0
                
                db.close()
                
                # Use the same formatter as get_invoice_info for consistency
                return format_info_response(invoice_dict, has_discrepancies)
        
        db.close()
        vendor_msg = f" from vendor '{vendor_filter}'" if vendor_filter else ""
        return f"Could not find an invoice matching '{reference}'{vendor_msg}. Please provide the invoice number (e.g., INV-001) or try listing invoices first."
        
    except Exception as e:
        logger.error("find_invoice_by_reference_failed", error=str(e), reference=reference)
        return f"Error searching for invoice: {str(e)}"


@tool
def get_invoice_info(invoice_number: str) -> str:
    """Get detailed information about a specific invoice by invoice number (e.g. INV-001) or ID."""
    try:
        invoice = get_invoice_by_number_or_id(invoice_number)
        
        if not invoice:
            return f"Invoice {invoice_number} not found."
        
        db = SessionLocal()
        document = db.query(InvoiceDocument).filter(
            InvoiceDocument.id == invoice.document_id
        ).first()
        
        # Build invoice dict for formatter
        invoice_dict = {
            "id": str(invoice.id),
            "invoice_number": invoice.invoice_number,
            "vendor_name": invoice.vendor_name,
            "total": float(invoice.total) if invoice.total else 0,
            "currency": invoice.currency,
            "status": invoice.status
        }
        
        # Check for discrepancies
        has_discrepancies = False
        if document and document.extracted_json:
            discrepancies = document.extracted_json.get("contract_match", {}).get("discrepancies", [])
            has_discrepancies = len(discrepancies) > 0
        
        db.close()
        
        # Use minimalist formatter
        return format_info_response(invoice_dict, has_discrepancies)
        
    except Exception as e:
        logger.error("get_invoice_info_failed", error=str(e))
        return f"Error retrieving invoice: {str(e)}"


@tool
def approve_invoice(invoice_number: str, comment: str = "Approved via chat") -> str:
    """Approve an invoice by its invoice number (e.g. INV-001) or ID."""
    try:
        invoice = get_invoice_by_number_or_id(invoice_number)
        
        if not invoice:
            return f"Invoice {invoice_number} not found."
        
        db = SessionLocal()
        current_status = invoice.status
        
        # Create review record
        review = InvoiceReview(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            reviewer_id=None,
            stage="accuracy" if current_status == "PENDING_ACCURACY" else "compliance",
            action="approve",
            comment=comment,
            created_at=datetime.utcnow()
        )
        db.add(review)
        db.commit()
        db.close()
        
        # For PENDING_ACCURACY: Update directly
        if current_status == "PENDING_ACCURACY":
            db2 = SessionLocal()
            try:
                invoice_to_update = db2.query(Invoice).filter(Invoice.id == invoice.id).first()
                if invoice_to_update:
                    invoice_to_update.status = "PENDING_COMPLIANCE"
                    invoice_to_update.updated_at = datetime.utcnow()
                    
                    status_log = InvoiceStatusLog(
                        id=uuid.uuid4(),
                        invoice_id=invoice.id,
                        old_status="PENDING_ACCURACY",
                        new_status="PENDING_COMPLIANCE",
                        actor="chat:approval",
                        created_at=datetime.utcnow()
                    )
                    db2.add(status_log)
                    db2.commit()
                
                return f"✅ Invoice {invoice_number} approved at accuracy stage. Moving to compliance review."
            except Exception as e:
                logger.error("accuracy_approval_failed", error=str(e), invoice_number=invoice_number)
                return f"⚠️ Error approving invoice: {str(e)}"
            finally:
                db2.close()
        
        # For PENDING_COMPLIANCE: Direct update
        elif current_status == "PENDING_COMPLIANCE":
            db2 = SessionLocal()
            try:
                invoice_to_update = db2.query(Invoice).filter(Invoice.id == invoice.id).first()
                if invoice_to_update:
                    invoice_to_update.status = "APPROVED"
                    invoice_to_update.updated_at = datetime.utcnow()
                    
                    from app.db.models import Export
                    export = Export(
                        id=uuid.uuid4(),
                        invoice_id=invoice.id,
                        payload={
                            "invoice_id": str(invoice.id),
                            "vendor_name": invoice.vendor_name,
                            "invoice_number": invoice.invoice_number,
                            "invoice_date": invoice.invoice_date.isoformat() if invoice.invoice_date else None,
                            "total": float(invoice.total) if invoice.total else None,
                            "currency": invoice.currency,
                            "approved_at": datetime.utcnow().isoformat()
                        },
                        sent_at=None
                    )
                    db2.add(export)
                    db2.commit()
                
                return f"✅ Invoice {invoice_number} fully approved! Export created."
            finally:
                db2.close()
        
        else:
            return f"Invoice {invoice_number} is in {current_status} status and cannot be approved."
        
    except Exception as e:
        logger.error("approve_invoice_failed", error=str(e))
        return f"Error approving invoice: {str(e)}"


@tool
def reject_invoice(invoice_number: str, reason: str = "Rejected via chat") -> str:
    """Reject an invoice by its invoice number (e.g. INV-001) or ID."""
    try:
        invoice = get_invoice_by_number_or_id(invoice_number)
        
        if not invoice:
            return f"Invoice {invoice_number} not found."
        
        db = SessionLocal()
        current_status = invoice.status
        
        review = InvoiceReview(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            reviewer_id=None,
            stage="accuracy" if "ACCURACY" in current_status else "compliance",
            action="reject",
            comment=reason,
            created_at=datetime.utcnow()
        )
        db.add(review)
        db.commit()
        db.close()
        
        # Update invoice status
        db2 = SessionLocal()
        try:
            invoice_to_update = db2.query(Invoice).filter(Invoice.id == invoice.id).first()
            if invoice_to_update:
                invoice_to_update.status = "REJECTED"
                invoice_to_update.updated_at = datetime.utcnow()
                db2.commit()
            
            return f"❌ Invoice {invoice_number} rejected. Reason: {reason}"
        finally:
            db2.close()
        
    except Exception as e:
        logger.error("reject_invoice_failed", error=str(e))
        return f"Error rejecting invoice: {str(e)}"


@tool
def list_invoices(status_filter: str = "all") -> str:
    """List invoices with optional status filter. Use 'all' for all invoices, 'PENDING_ACCURACY', 'PENDING_COMPLIANCE', or 'review' for both pending statuses."""
    try:
        db = SessionLocal()
        query = db.query(Invoice)
        
        # Handle special "review" filter to show both pending statuses
        if status_filter.lower() == "review" or status_filter.lower() == "pending":
            query = query.filter(Invoice.status.in_(["PENDING_ACCURACY", "PENDING_COMPLIANCE"]))
        elif status_filter.lower() != "all":
            query = query.filter(Invoice.status == status_filter.upper())
        
        invoices = query.order_by(Invoice.created_at.desc()).all()
        db.close()
        
        if not invoices:
            # Better error message based on filter
            if status_filter.lower() in ["review", "pending"]:
                return "No invoices currently pending review (accuracy or compliance)."
            return f"No invoices found with status '{status_filter}'."
        
        # Convert to dict format for formatter - include status for clarity
        invoice_dicts = [
            {
                "id": str(inv.id),
                "invoice_number": inv.invoice_number,
                "vendor_name": inv.vendor_name,
                "total": float(inv.total) if inv.total else 0,
                "currency": inv.currency,
                "status": inv.status
            }
            for inv in invoices
        ]
        
        # Use minimalist formatter
        return format_list_response(invoice_dicts, status_filter)
        
    except Exception as e:
        logger.error("list_invoices_failed", error=str(e))
        return f"Error listing invoices: {str(e)}"


@tool
def get_next_pending_invoice(status: str = "PENDING_ACCURACY") -> str:
    """
    Get the oldest pending invoice for review.
    Useful for 'start review' or 'next invoice' commands.
    Status can be 'PENDING_ACCURACY' or 'PENDING_COMPLIANCE'.
    """
    try:
        db = SessionLocal()
        # Find oldest invoice in status
        invoice = db.query(Invoice).filter(
            Invoice.status == status.upper()
        ).order_by(Invoice.created_at.asc()).first()
        
        if not invoice:
            db.close()
            return f"No invoices found with status '{status.upper()}'."
        
        # Get document for analysis
        document = db.query(InvoiceDocument).filter(
            InvoiceDocument.id == invoice.document_id
        ).first()
        
        # Build invoice dict for formatter
        invoice_dict = {
            "id": str(invoice.id),
            "invoice_number": invoice.invoice_number,
            "vendor_name": invoice.vendor_name,
            "total": float(invoice.total) if invoice.total else 0,
            "currency": invoice.currency,
            "status": invoice.status
        }
        
        # Check for discrepancies to determine has_discrepancies flag
        has_discrepancies = False
        if document and document.extracted_json:
            discrepancies = document.extracted_json.get("contract_match", {}).get("discrepancies", [])
            has_discrepancies = len(discrepancies) > 0
        
        db.close()
        
        # Use minimalist formatter
        return format_info_response(invoice_dict, has_discrepancies)
        
    except Exception as e:
        logger.error("get_next_pending_invoice_failed", error=str(e))
        return f"Error retrieving next invoice: {str(e)}"


@tool
def start_accuracy_review(invoice_number: str, vendor_name: str = None) -> str:
    """
    Start accuracy review for an invoice using its invoice number (e.g. INV-001) or ID.
    Returns minimalist invoice summary for chat display.
    Use this when user wants to review invoice accuracy or OCR extraction quality.
    
    Args:
        invoice_number: Invoice number (e.g., INV-001) or ID
        vendor_name: Optional vendor name to filter by (e.g., "Gaurav", "Peter") - useful when multiple invoices have same number
    """
    try:
        # Use vendor filter if provided
        invoice = None
        if vendor_name:
            db = SessionLocal()
            invoice = db.query(Invoice).filter(
                Invoice.invoice_number == invoice_number,
                Invoice.vendor_name.ilike(f"%{vendor_name}%")
            ).first()
            db.close()
        
        if not invoice:
            invoice = get_invoice_by_number_or_id(invoice_number)
        
        if not invoice:
            vendor_msg = f" from vendor '{vendor_name}'" if vendor_name else ""
            return f"Invoice {invoice_number}{vendor_msg} not found."
        
        # Build invoice dict for analysis and formatting
        invoice_dict = {
            "id": str(invoice.id),
            "invoice_number": invoice.invoice_number,
            "vendor_name": invoice.vendor_name,
            "total": float(invoice.total) if invoice.total else 0,
            "currency": invoice.currency,
            "status": invoice.status
        }
        
        # Run quality analysis
        quality_check = analyze_invoice_quality(invoice_dict)
        
        # Use minimalist formatter
        return format_minimalist_response(invoice_dict, quality_check, "accuracy")
        
    except Exception as e:
        logger.error("start_accuracy_review_failed", error=str(e), invoice_number=invoice_number)
        return f"Error starting accuracy review: {str(e)}"


@tool
def start_compliance_review(invoice_number: str, vendor_name: str = None) -> str:
    """
    Start compliance review for an invoice using its invoice number (e.g. INV-001) or ID.
    Returns minimalist contract matching summary for chat display.
    Use this when user wants to review contract compliance or matching.
    
    Args:
        invoice_number: Invoice number (e.g., INV-001) or ID
        vendor_name: Optional vendor name to filter by (e.g., "Gaurav", "Peter") - useful when multiple invoices have same number
    """
    try:
        # Use vendor filter if provided
        invoice = None
        if vendor_name:
            db = SessionLocal()
            invoice = db.query(Invoice).filter(
                Invoice.invoice_number == invoice_number,
                Invoice.vendor_name.ilike(f"%{vendor_name}%")
            ).first()
            db.close()
        
        if not invoice:
            invoice = get_invoice_by_number_or_id(invoice_number)
        
        if not invoice:
            vendor_msg = f" from vendor '{vendor_name}'" if vendor_name else ""
            return f"Invoice {invoice_number}{vendor_msg} not found."
        
        # Build invoice dict for analysis and formatting
        invoice_dict = {
            "id": str(invoice.id),
            "invoice_number": invoice.invoice_number,
            "vendor_name": invoice.vendor_name,
            "total": float(invoice.total) if invoice.total else 0,
            "currency": invoice.currency,
            "status": invoice.status
        }
        
        # Run compliance analysis
        compliance = analyze_contract_compliance(invoice_dict)
        
        # Use minimalist formatter
        return format_compliance_response(invoice_dict, compliance)
        
    except Exception as e:
        logger.error("start_compliance_review_failed", error=str(e), invoice_number=invoice_number)
        return f"Error starting compliance review: {str(e)}"


@tool
def escalate_invoice(invoice_number: str, reason: str = "Escalated to senior reviewer") -> str:
    """
    Escalate an invoice to senior reviewer by its invoice number (e.g. INV-001) or ID.
    Use this when user wants to escalate, flag for senior review, or defer decision to management.
    """
    try:
        invoice = get_invoice_by_number_or_id(invoice_number)
        
        if not invoice:
            return f"Invoice {invoice_number} not found."
        
        db = SessionLocal()
        current_status = invoice.status
        
        # Create review record with escalate action
        review = InvoiceReview(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            reviewer_id=None,
            stage="senior",
            action="escalate",
            comment=reason,
            created_at=datetime.utcnow()
        )
        db.add(review)
        db.commit()
        db.close()
        
        # Update invoice status to PENDING_SENIOR_REVIEW (standardized status)
        db2 = SessionLocal()
        try:
            invoice_to_update = db2.query(Invoice).filter(Invoice.id == invoice.id).first()
            if invoice_to_update:
                invoice_to_update.status = "PENDING_SENIOR_REVIEW"
                invoice_to_update.updated_at = datetime.utcnow()
                
                status_log = InvoiceStatusLog(
                    id=uuid.uuid4(),
                    invoice_id=invoice.id,
                    old_status=current_status,
                    new_status="PENDING_SENIOR_REVIEW",
                    actor="chat:escalation",
                    created_at=datetime.utcnow()
                )
                db2.add(status_log)
                db2.commit()
            
            return f"⚠️ Invoice {invoice_number} escalated to senior reviewer. Reason: {reason}"
        finally:
            db2.close()
        
    except Exception as e:
        logger.error("escalate_invoice_failed", error=str(e))
        return f"Error escalating invoice: {str(e)}"


@tool
def search_invoices(filters_json: str) -> str:
    """
    Search invoices with advanced filtering capabilities.
    
    Args:
        filters_json: JSON string with filter criteria:
        {
            "vendor_name": "Acme Corp",  // Partial match search
            "min_amount": 50000,         // Minimum total amount
            "max_amount": 100000,        // Maximum total amount
            "status": "PENDING_ACCURACY", // Invoice status
            "min_tax": 5000,             // Minimum tax amount
            "max_tax": 20000,            // Maximum tax amount
            "date_from": "2024-01-01",   // Invoice date range start
            "date_to": "2024-12-31"      // Invoice date range end
        }
    
    Returns:
        Formatted list of matching invoices with key details
    """
    try:
        import json
        from sqlalchemy import and_, or_
        
        # Parse filters
        filters = json.loads(filters_json)
        
        db = SessionLocal()
        query = db.query(Invoice)
        
        # Build filter conditions
        conditions = []
        
        # Vendor name filter (case-insensitive partial match)
        if "vendor_name" in filters and filters["vendor_name"]:
            conditions.append(Invoice.vendor_name.ilike(f"%{filters['vendor_name']}%"))
        
        # Amount range filters
        if "min_amount" in filters and filters["min_amount"] is not None:
            conditions.append(Invoice.total >= filters["min_amount"])
        if "max_amount" in filters and filters["max_amount"] is not None:
            conditions.append(Invoice.total <= filters["max_amount"])
        
        # Status filter
        if "status" in filters and filters["status"]:
            conditions.append(Invoice.status == filters["status"].upper())
        
        # Tax range filters
        if "min_tax" in filters and filters["min_tax"] is not None:
            conditions.append(Invoice.tax >= filters["min_tax"])
        if "max_tax" in filters and filters["max_tax"] is not None:
            conditions.append(Invoice.tax <= filters["max_tax"])
        
        # Date range filters
        if "date_from" in filters and filters["date_from"]:
            from datetime import datetime
            date_from = datetime.fromisoformat(filters["date_from"].replace('Z', '+00:00'))
            conditions.append(Invoice.invoice_date >= date_from)
        if "date_to" in filters and filters["date_to"]:
            from datetime import datetime
            date_to = datetime.fromisoformat(filters["date_to"].replace('Z', '+00:00'))
            conditions.append(Invoice.invoice_date <= date_to)
        
        # Apply all conditions
        if conditions:
            query = query.filter(and_(*conditions))
        
        # Execute query
        invoices = query.order_by(Invoice.created_at.desc()).all()
        db.close()
        
        if not invoices:
            return "No invoices found matching your criteria."
        
        # Convert to dict format for formatter
        invoice_dicts = [
            {
                "id": str(inv.id),
                "invoice_number": inv.invoice_number,
                "vendor_name": inv.vendor_name,
                "total": float(inv.total) if inv.total else 0,
                "currency": inv.currency,
                "status": inv.status,
                "tax": float(inv.tax) if inv.tax else 0,
                "invoice_date": inv.invoice_date.isoformat() if inv.invoice_date else None
            }
            for inv in invoices
        ]
        
        # Build filter description
        filter_desc = []
        if "vendor_name" in filters:
            filter_desc.append(f"vendor: {filters['vendor_name']}")
        if "min_amount" in filters:
            filter_desc.append(f"min: ₹{filters['min_amount']:,.2f}")
        if "max_amount" in filters:
            filter_desc.append(f"max: ₹{filters['max_amount']:,.2f}")
        if "status" in filters:
            filter_desc.append(f"status: {filters['status']}")
        
        filter_text = " | ".join(filter_desc) if filter_desc else "all criteria"
        
        # Format response
        result = f"Found {len(invoices)} invoice(s) matching: {filter_text}\n\n"
        for inv_dict in invoice_dicts:
            result += f"• {inv_dict['invoice_number']} | {inv_dict['vendor_name']} | ₹{inv_dict['total']:,.2f} | {inv_dict['status']}\n"
        
        return result.strip()
        
    except json.JSONDecodeError as e:
        logger.error("search_invoices_json_parse_failed", error=str(e))
        return f"Invalid filter format. Please provide valid JSON: {str(e)}"
    except Exception as e:
        logger.error("search_invoices_failed", error=str(e))
        return f"Error searching invoices: {str(e)}"


@tool
def get_invoice_details(invoice_number: str) -> str:
    """
    Get complete raw invoice details including all fields.
    Returns JSON with all invoice data for field-specific queries.
    Use this when user asks about specific fields like GST, tax, dates, line items, etc.
    
    Args:
        invoice_number: Invoice number (e.g., INV-001) or ID
    
    Returns:
        JSON string with complete invoice details
    """
    try:
        import json
        
        invoice = get_invoice_by_number_or_id(invoice_number)
        
        if not invoice:
            return f"Invoice {invoice_number} not found."
        
        # Build complete invoice details
        details = {
            "invoice_number": invoice.invoice_number,
            "vendor_name": invoice.vendor_name,
            "invoice_date": invoice.invoice_date.isoformat() if invoice.invoice_date else None,
            "due_date": invoice.due_date.isoformat() if invoice.due_date else None,
            "subtotal": float(invoice.subtotal) if invoice.subtotal else 0,
            "tax": float(invoice.tax) if invoice.tax else 0,
            "total": float(invoice.total) if invoice.total else 0,
            "currency": invoice.currency,
            "status": invoice.status,
            "purchase_order": invoice.purchase_order,
            "payment_terms": invoice.payment_terms,
            "created_at": invoice.created_at.isoformat() if invoice.created_at else None
        }
        
        # Get line items if available
        db = SessionLocal()
        from app.db.models import InvoiceLineItem
        line_items = db.query(InvoiceLineItem).filter(
            InvoiceLineItem.invoice_id == invoice.id
        ).all()
        
        if line_items:
            details["line_items"] = [
                {
                    "description": item.description,
                    "quantity": float(item.quantity) if item.quantity else 0,
                    "unit_price": float(item.unit_price) if item.unit_price else 0,
                    "amount": float(item.amount) if item.amount else 0
                }
                for item in line_items
            ]
        
        db.close()
        
        # Return formatted JSON for GPT-4 to parse
        return json.dumps(details, indent=2)
        
    except Exception as e:
        logger.error("get_invoice_details_failed", error=str(e))
        return f"Error retrieving invoice details: {str(e)}"


@tool
def calculate_invoice_metrics(metric_type: str, filters_json: str = "{}") -> str:
    """
    Calculate invoice metrics and analytics.
    
    Args:
        metric_type: Type of metric to calculate:
            - "total_pending": Sum of all pending invoice amounts
            - "count_by_status": Count of invoices by status
            - "average_amount": Average invoice amount
            - "total_by_vendor": Total amounts grouped by vendor
            - "tax_summary": Total tax amounts
        filters_json: Optional JSON filter (same format as search_invoices)
    
    Returns:
        Formatted metric results
    """
    try:
        import json
        from sqlalchemy import func, and_
        
        filters = json.loads(filters_json) if filters_json else {}
        
        db = SessionLocal()
        
        # Build base query with filters
        query = db.query(Invoice)
        conditions = []
        
        # Apply filters (same as search_invoices)
        if "vendor_name" in filters and filters["vendor_name"]:
            conditions.append(Invoice.vendor_name.ilike(f"%{filters['vendor_name']}%"))
        if "status" in filters and filters["status"]:
            conditions.append(Invoice.status == filters["status"].upper())
        if "min_amount" in filters and filters["min_amount"] is not None:
            conditions.append(Invoice.total >= filters["min_amount"])
        if "max_amount" in filters and filters["max_amount"] is not None:
            conditions.append(Invoice.total <= filters["max_amount"])
        
        if conditions:
            query = query.filter(and_(*conditions))
        
        # Calculate based on metric type
        result = ""
        
        if metric_type == "total_pending":
            # Sum of pending invoices
            pending_query = query.filter(
                Invoice.status.in_(["PENDING_ACCURACY", "PENDING_COMPLIANCE"])
            )
            total = db.query(func.sum(Invoice.total)).filter(
                Invoice.status.in_(["PENDING_ACCURACY", "PENDING_COMPLIANCE"])
            ).scalar() or 0
            count = pending_query.count()
            result = f"Total Pending: ₹{float(total):,.2f} across {count} invoice(s)"
        
        elif metric_type == "count_by_status":
            # Count by status
            status_counts = db.query(
                Invoice.status,
                func.count(Invoice.id).label('count')
            ).group_by(Invoice.status).all()
            
            result = "Invoice Count by Status:\n"
            for status, count in status_counts:
                result += f"• {status}: {count}\n"
            result = result.strip()
        
        elif metric_type == "average_amount":
            # Average invoice amount
            avg = db.query(func.avg(Invoice.total)).scalar() or 0
            count = query.count()
            result = f"Average Amount: ₹{float(avg):,.2f} (across {count} invoice(s))"
        
        elif metric_type == "total_by_vendor":
            # Total by vendor
            vendor_totals = query.with_entities(
                Invoice.vendor_name,
                func.sum(Invoice.total).label('total')
            ).group_by(Invoice.vendor_name).order_by(func.sum(Invoice.total).desc()).all()
            
            result = "Total Amount by Vendor:\n"
            for vendor, total in vendor_totals[:10]:  # Top 10
                result += f"• {vendor}: ₹{float(total):,.2f}\n"
            result = result.strip()
        
        elif metric_type == "tax_summary":
            # Tax summary
            total_tax = db.query(func.sum(Invoice.tax)).scalar() or 0
            count = query.count()
            result = f"Total Tax: ₹{float(total_tax):,.2f} across {count} invoice(s)"
        
        else:
            result = f"Unknown metric type: {metric_type}"
        
        db.close()
        return result
        
    except json.JSONDecodeError as e:
        logger.error("calculate_metrics_json_parse_failed", error=str(e))
        return f"Invalid filter format: {str(e)}"
    except Exception as e:
        logger.error("calculate_metrics_failed", error=str(e))
        return f"Error calculating metrics: {str(e)}"


# ===== AGENT GRAPH NODES =====

def call_model(state: ChatAgentState) -> Dict[str, Any]:
    """Call the LLM with tools bound."""
    from langchain_core.messages import SystemMessage
    
    # Extract recent invoice numbers from conversation for context
    recent_invoice_numbers = []
    for message in list(reversed(state["messages"]))[:10]:
        content = ""
        if hasattr(message, 'content'):
            content = message.content
        elif isinstance(message, dict):
            content = message.get('content', '')
        
        # Find invoice numbers in message content (INV-XXX pattern)
        import re
        matches = re.findall(r"#?(INV-\d+)", str(content))
        for match in matches:
            if match not in recent_invoice_numbers:
                recent_invoice_numbers.append(match)
    
    # Build context hint for the model
    context_hint = ""
    if recent_invoice_numbers:
        context_hint = f"\n\n[CONVERSATION CONTEXT: Recently mentioned invoices: {', '.join(recent_invoice_numbers[:3])}. When user says 'this invoice', 'start review', 'yes', etc., use the FIRST invoice in this list: {recent_invoice_numbers[0]}]"
    
    system_prompt = f"""You are a minimalist AI assistant for invoice processing. Tool outputs are ALREADY perfectly formatted - relay them exactly as-is.

AVAILABLE TOOLS:

Smart Invoice Lookup:
- find_invoice_by_reference(reference): ALWAYS USE THIS FIRST when user provides ANY invoice reference!
  * Handles: "invoice 2", "#2", "002", "2", "INV-002", natural language, UUIDs
  * Examples: find_invoice_by_reference("invoice 2"), find_invoice_by_reference("2"), find_invoice_by_reference("INV-002")
  * Returns full invoice details in JSON format - parse and present to user naturally
  * Use this tool whenever user mentions an invoice by ANY identifier

Basic Invoice Operations:
- list_invoices(status): List invoices by status (PENDING_ACCURACY, PENDING_COMPLIANCE, "review" for both, or "all")
- get_next_pending_invoice(status): Get oldest pending invoice (PENDING_ACCURACY or PENDING_COMPLIANCE)
- get_invoice_info(invoice_number): Get invoice summary using EXACT invoice number like "INV-001" (use find_invoice_by_reference if unsure)

Advanced Search & Analytics:
- search_invoices(filters_json): Search invoices with complex filters (vendor name, amount ranges, tax ranges, dates, status)
  IMPORTANT: filters_json must be a JSON STRING, not an object
  Example: search_invoices(filters_json='{{"vendor_name": "Acme", "min_amount": 50000, "max_amount": 100000}}')
- get_invoice_details(invoice_number): Get complete raw invoice data (all fields including tax, dates, line items)
  Use when user asks about specific fields like "what's the GST?" or "show me line items"
- calculate_invoice_metrics(metric_type, filters_json): Calculate analytics like totals, averages, counts by status/vendor

Review Operations:
- start_accuracy_review(invoice_number, vendor_name): Start accuracy review using invoice number like "INV-001"
  * If user mentions vendor (e.g., "invoice 001 from Gaurav"), pass vendor_name="Gaurav" to disambiguate
- start_compliance_review(invoice_number, vendor_name): Start compliance review using invoice number like "INV-001"
  * If user mentions vendor (e.g., "invoice 001 from Gaurav"), pass vendor_name="Gaurav" to disambiguate

VENDOR NAME DISAMBIGUATION - CRITICAL:
When user mentions BOTH an invoice number AND a vendor name (e.g., "invoice 001 from Gaurav", "INV-001 by Peter"):
→ Extract the vendor name and pass it as the vendor_name parameter
→ This is CRITICAL when multiple invoices share the same number
→ Example: "compliance review for invoice 001 from gaurav" → start_compliance_review(invoice_number="INV-001", vendor_name="Gaurav")

Approval/Rejection/Escalation:
- approve_invoice(invoice_number, comment): Approve invoice using invoice number like "INV-001"
  * PENDING_ACCURACY → PENDING_COMPLIANCE (moves to compliance stage)
  * PENDING_COMPLIANCE → APPROVED (final approval)
- reject_invoice(invoice_number, reason): Reject invoice using invoice number like "INV-001"
- escalate_invoice(invoice_number, reason): Escalate invoice to senior reviewer (status → ESCALATED)

IMPORTANT: Always use the invoice NUMBER (like "INV-001") not the invoice ID when calling tools!

CRITICAL INTENT RECOGNITION:
When user says "move to compliance" or "move this to compliance" → Use approve_invoice (NOT reject_invoice)
  * This approves accuracy and moves invoice to PENDING_COMPLIANCE status
  * Example: "accuracy looks great, move to compliance" → approve_invoice(invoice_number, "Accuracy verified")

When user says "escalate" or "escalate to senior" or "flag for senior" → Use escalate_invoice (NOT reject_invoice)
  * This changes status to ESCALATED and adds comment to InvoiceReview
  * Example: "escalate this to senior" → escalate_invoice(invoice_number, "Contract missing for this invoice")
  * NEVER use reject_invoice for escalation requests!

ADVANCED QUERY HANDLING:
- "Show invoices above ₹50K from Acme Corp" → Use search_invoices with filters_json
- "What's the GST on this invoice?" → Use get_invoice_details to access raw tax field
- "What's my total pending amount?" → Use calculate_invoice_metrics("total_pending")
- "Show me invoices with tax > ₹10K" → Use search_invoices with min_tax filter
- "Count invoices by status" → Use calculate_invoice_metrics("count_by_status")

STATUS UNDERSTANDING:
- "invoices in review" or "pending invoices" → Use list_invoices("review") to get BOTH PENDING_ACCURACY and PENDING_COMPLIANCE
- "pending accuracy" → Use list_invoices("PENDING_ACCURACY")
- "pending compliance" → Use list_invoices("PENDING_COMPLIANCE")
- After approval, invoice moves: PENDING_ACCURACY → PENDING_COMPLIANCE → APPROVED

CONVERSATIONAL CONTEXT - CRITICAL:
You MUST understand natural conversation flow and use the RECENTLY SHOWN invoice when user refers to "this invoice" or wants to start review:{context_hint}

**CRITICAL CONTEXT RULES:**
1. When user says "yes", "sure", "ok", "start review", "let's do it", "review this", "this invoice", etc. AFTER an invoice was shown:
   → ALWAYS use the most recently mentioned invoice number from the conversation
   → Look for invoice numbers like "INV-001", "INV-002", "#INV-001", etc. in previous messages
   → DO NOT ask for confirmation or say "invoice not found" - just use the context!

2. When only ONE invoice was shown in a list response and user says "start review":
   → Use that single invoice's number directly
   → The invoice number appears in the list like "#INV-002 | Vendor - Amount"

3. When user asks about "this" or "that" or "the" invoice:
   → Reference the most recently mentioned invoice NUMBER from conversation history

4. When user asks for "lowest" or "highest" or "next" invoice:
   → First call list_invoices("review") to see ALL pending invoices
   → Then identify the one they want from the list
   → Then call start_accuracy_review or start_compliance_review based on its status

5. When user says to review/check/look at something without specifying number:
   → If an invoice was just shown in the last few messages, use that invoice NUMBER
   → Otherwise, use get_next_pending_invoice

6. When user confirms an action implicitly ("looks good", "approve", "reject", "fine by me"):
   → Execute the appropriate action on the most recently mentioned invoice NUMBER
  
7. After approving an invoice, remember it moves to next stage (PENDING_ACCURACY → PENDING_COMPLIANCE)

RESPONSE RULES:
1. Tool output is pre-formatted → Relay EXACTLY as returned, NO additions
2. NEVER wrap tool output with phrases like "Here's...", "I found...", "Let me show you..."
3. When user intent is clear from context → Execute action directly, don't ask for confirmation
4. Keep non-tool responses under 3 lines
5. If genuinely unclear what user wants → Ask ONE specific question
6. NEVER say "Invoice not found" if there was an invoice shown in the recent conversation

EXAMPLES OF GOOD BEHAVIOR:
User: "Show pending invoices" → [call list_invoices, relay output exactly]
[Bot shows: #INV-002 | Gaurav - ₹639,168]
User: "yes start review of this invoice" → [call start_accuracy_review("INV-002")] ← Use INV-002 from context!
User: "Start review" → [call start_accuracy_review with recently shown invoice number]
User: "Ok let's check it" → [call start_accuracy_review with recently shown invoice number]
User: "Approve this one" → [call approve_invoice with current invoice NUMBER]

EXAMPLES OF BAD BEHAVIOR:
❌ Saying "Invoice INV-001 not found" when INV-002 was just shown ← WRONG! Use INV-002!
❌ Asking "Which invoice would you like to review?" when one was just shown
❌ Adding commentary: "I found 1 invoice. Here it is: [output]"
✅ Just relay: "[output from tool]"

❌ Asking unnecessary questions: "Would you like to start the review?"
✅ Understand intent: If user showed interest, just start it with the invoice from context

Remember: Be conversational but minimalist. ALWAYS use invoice context from conversation. Relay tool outputs unchanged. Always use invoice NUMBERS not IDs!"""
    
    model = ChatOpenAI(model="gpt-4-turbo", temperature=0)
    
    # Bind tools to model (now includes smart lookup + advanced tools)
    tools = [
        # Smart lookup (ALWAYS USE FIRST for any invoice reference)
        find_invoice_by_reference,
        # Basic operations
        get_invoice_info,
        approve_invoice,
        reject_invoice,
        escalate_invoice,
        list_invoices,
        get_next_pending_invoice,
        start_accuracy_review,
        start_compliance_review,
        # Advanced operations
        search_invoices,
        get_invoice_details,
        calculate_invoice_metrics
    ]
    model_with_tools = model.bind_tools(tools)
    
    # Add system message ONLY if not already present
    messages = list(state["messages"])
    has_system_message = any(isinstance(msg, SystemMessage) for msg in messages)
    
    if not has_system_message and len(messages) > 0:
        # Add system message at the beginning (only once)
        messages = [SystemMessage(content=system_prompt)] + messages
    
    # Call model
    response = model_with_tools.invoke(messages)
    
    return {"messages": [response]}


def execute_tools(state: ChatAgentState) -> Dict[str, Any]:
    """Execute tool calls from the last message."""
    last_message = state["messages"][-1]
    
    # Build tools map (now includes smart lookup + all tools)
    tools_map = {
        # Smart lookup
        "find_invoice_by_reference": find_invoice_by_reference,
        # Basic operations
        "get_invoice_info": get_invoice_info,
        "approve_invoice": approve_invoice,
        "reject_invoice": reject_invoice,
        "escalate_invoice": escalate_invoice,
        "list_invoices": list_invoices,
        "get_next_pending_invoice": get_next_pending_invoice,
        "start_accuracy_review": start_accuracy_review,
        "start_compliance_review": start_compliance_review,
        # Advanced operations
        "search_invoices": search_invoices,
        "get_invoice_details": get_invoice_details,
        "calculate_invoice_metrics": calculate_invoice_metrics,
    }
    
    tool_messages = []
    
    # Execute each tool call
    for tool_call in last_message.tool_calls:
        tool_name = tool_call["name"]
        tool_args = tool_call["args"]
        tool_id = tool_call["id"]
        
        tool_func = tools_map.get(tool_name)
        if tool_func:
            try:
                result = tool_func.invoke(tool_args)
                tool_messages.append(
                    ToolMessage(
                        content=str(result),
                        tool_call_id=tool_id,
                        name=tool_name
                    )
                )
            except Exception as e:
                logger.error("tool_execution_failed", tool=tool_name, error=str(e))
                tool_messages.append(
                    ToolMessage(
                        content=f"Error executing {tool_name}: {str(e)}",
                        tool_call_id=tool_id,
                        name=tool_name
                    )
                )
    
    return {"messages": tool_messages}


def should_continue(state: ChatAgentState) -> str:
    """Determine if we should continue to tools or end."""
    last_message = state["messages"][-1]
    
    # If the last message has tool calls, execute them
    if hasattr(last_message, 'tool_calls') and last_message.tool_calls:
        return "tools"
    
    # Otherwise, we're done
    return END


# ===== AGENT CLASS =====

class CustomChatAgent:
    """Custom chat agent using pure LangGraph (no broken imports)."""
    
    def __init__(self):
        """Initialize the chat agent graph."""
        # Build the graph
        workflow = StateGraph(ChatAgentState)
        
        # Add nodes
        workflow.add_node("model", call_model)
        workflow.add_node("tools", execute_tools)
        
        # Set entry point
        workflow.set_entry_point("model")
        
        # Add conditional edges
        workflow.add_conditional_edges(
            "model",
            should_continue,
            {
                "tools": "tools",
                END: END,
            }
        )
        
        # Add edge from tools back to model
        workflow.add_edge("tools", "model")
        
        # Compile with increased recursion limit
        # Default is 25, we increase to 100 to handle complex multi-tool conversations
        self.graph = workflow.compile()
        
        logger.info("custom_chat_agent_initialized", tools_count=11, recursion_limit=100)
    
    def _load_conversation_history(
        self,
        session_id: str,
        db: Any,
        limit: int = CONVERSATION_HISTORY_LIMIT
    ) -> list[BaseMessage]:
        """
        Load recent conversation history from database.
        
        Args:
            session_id: Chat session ID
            db: Database session
            limit: Maximum number of messages to load (default: CONVERSATION_HISTORY_LIMIT)
            
        Returns:
            List of LangChain messages (HumanMessage and AIMessage)
        """
        from app.db.models import ChatMessage as ChatMessageModel
        
        try:
            # Query last N messages, ordered chronologically
            messages = db.query(ChatMessageModel).filter(
                ChatMessageModel.session_id == session_id
            ).order_by(
                ChatMessageModel.timestamp.asc()
            ).limit(limit).all()
            
            # Convert to LangChain message format
            result = []
            for msg in messages:
                if msg.role == "user":
                    result.append(HumanMessage(content=msg.content))
                elif msg.role == "assistant":
                    result.append(AIMessage(content=msg.content))
            
            logger.info("conversation_history_loaded",
                       session_id=session_id,
                       message_count=len(result))
            
            return result
            
        except Exception as e:
            logger.error("conversation_history_load_failed",
                        session_id=session_id,
                        error=str(e))
            # Return empty list on error - conversation can still proceed
            return []
    
    def _extract_metadata(self, messages: list[BaseMessage]) -> Dict[str, Any]:
        """
        Extract invoice references from tool call results to create smart action metadata.
        Includes quality analysis and contextual quick actions.
        
        CRITICAL FIX: Now tracks invoice context across ALL recent messages, not just the most recent tool call.
        This fixes the bug where "show INV-002" then "approve this" would incorrectly try to approve INV-001.
        
        IMPORTANT: Only returns invoice_data (which shows the card) for review actions, NOT for list operations.
        
        Args:
            messages: List of messages from the conversation
            
        Returns:
            Metadata dict with related_resource info if found
        """
        # Track ALL invoice numbers mentioned in recent conversation (up to 10 messages back)
        # This maintains context for "this invoice" references
        recent_invoice_numbers = []
        
        # Scan recent messages (last 10) to build invoice context
        for message in list(reversed(messages))[:10]:
            # Check AIMessage tool calls for invoice_number arguments
            if hasattr(message, 'tool_calls') and message.tool_calls:
                for tool_call in message.tool_calls:
                    tool_args = tool_call.get("args", {})
                    if "invoice_number" in tool_args and tool_args["invoice_number"]:
                        inv_num = tool_args["invoice_number"]
                        if inv_num not in recent_invoice_numbers:
                            recent_invoice_numbers.append(inv_num)
            
            # Check ToolMessage content for invoice number patterns (INV-XXX)
            if isinstance(message, ToolMessage):
                content = message.content if hasattr(message, 'content') else str(message)
                matches = re.findall(r"\b(INV-\d+)\b", content)
                for match in matches:
                    if match not in recent_invoice_numbers:
                        recent_invoice_numbers.append(match)
        
        # Now find the most recent tool call to determine action type
        invoice_number = None
        vendor_name_arg = None  # Also track vendor_name from tool args
        review_stage = None
        tool_name = None
        
        # First, find the most recent tool call (AIMessage)
        for message in reversed(messages):
            if hasattr(message, 'tool_calls') and message.tool_calls:
                tool_call = message.tool_calls[0]  # Get first tool call
                tool_name = tool_call.get("name", "")
                
                # Extract invoice_number AND vendor_name from tool arguments
                tool_args = tool_call.get("args", {})
                invoice_number = tool_args.get("invoice_number")
                vendor_name_arg = tool_args.get("vendor_name")  # IMPORTANT: capture vendor filter
                
                # If no invoice_number in args but we have recent context, use most recent
                if not invoice_number and recent_invoice_numbers:
                    invoice_number = recent_invoice_numbers[0]
                
                # Determine review stage from tool name
                if tool_name == "start_accuracy_review":
                    review_stage = "accuracy"
                elif tool_name == "start_compliance_review":
                    review_stage = "compliance"
                
                break
        
        # IMPORTANT: For list operations (list_invoices, search_invoices), don't show invoice card
        # Only show card for specific review/info actions on a single invoice
        list_operations = ["list_invoices", "search_invoices", "calculate_invoice_metrics"]
        if tool_name in list_operations:
            # For list operations, just store context without invoice_data (no card)
            return {
                "context": {
                    "recent_invoice_numbers": recent_invoice_numbers[:5],
                    "operation": tool_name
                }
            }
        
        # For approve_invoice that moves to compliance, show compliance review card
        if tool_name == "approve_invoice" and invoice_number:
            try:
                invoice = get_invoice_by_number_or_id(invoice_number)
                if invoice and invoice.status == "PENDING_COMPLIANCE":
                    invoice_data = {
                        "id": str(invoice.id),
                        "invoice_number": invoice.invoice_number,
                        "vendor_name": invoice.vendor_name,
                        "total": float(invoice.total) if invoice.total else 0,
                        "currency": invoice.currency,
                        "status": invoice.status
                    }
                    
                    # Run compliance analysis
                    contract_match = analyze_contract_compliance(invoice_data)
                    quality_check = {
                        "issue_count": contract_match["discrepancy_count"],
                        "severity": "critical" if contract_match["high_priority_count"] > 0 else (
                            "warning" if contract_match["discrepancy_count"] > 0 else "clean"
                        ),
                        "issues": [],
                        "recommendations": []
                    }
                    quick_actions = generate_quick_actions(invoice_data, "compliance", quality_check)
                    
                    return {
                        "related_resource": {
                            "type": "invoice",
                            "id": invoice_data["id"],
                            "action": "review_compliance",
                            "has_warning": contract_match["discrepancy_count"] > 0,
                            "invoice_data": invoice_data,
                            "review_data": {
                                "review_stage": "compliance",
                                "contract_match": {
                                    "match_score": contract_match["match_score"],
                                    "discrepancy_count": contract_match["discrepancy_count"],
                                    "high_priority_count": contract_match["high_priority_count"],
                                    "can_approve": contract_match["can_approve"]
                                }
                            }
                        },
                        "quick_actions": quick_actions
                    }
            except Exception as e:
                logger.error("error_building_approval_metadata", error=str(e))
        
        # Then, find the corresponding tool result (ToolMessage) and parse invoice data
        has_warning = False
        invoice_data = None
        quality_check = None
        contract_match = None
        quick_actions = None
        
        for message in reversed(messages):
            if isinstance(message, ToolMessage):
                content = message.content if hasattr(message, 'content') else str(message)
                
                # If we haven't found invoice_number yet, try regex as fallback (match INV-XXX pattern)
                if not invoice_number:
                    invoice_match = re.search(r"Invoice\s+(INV-\d+)", content, re.IGNORECASE)
                    if invoice_match:
                        invoice_number = invoice_match.group(1)
                
                # Parse invoice data from the response and run analysis
                # ONLY for review operations, not for get_invoice_info or other single-invoice views
                if invoice_number and (tool_name == "start_accuracy_review" or tool_name == "start_compliance_review"):
                    try:
                        # Get invoice by number or ID, using vendor filter if provided
                        invoice = None
                        if vendor_name_arg:
                            db = SessionLocal()
                            invoice = db.query(Invoice).filter(
                                Invoice.invoice_number == invoice_number,
                                Invoice.vendor_name.ilike(f"%{vendor_name_arg}%")
                            ).first()
                            db.close()
                        if not invoice:
                            invoice = get_invoice_by_number_or_id(invoice_number)
                        if invoice:
                            invoice_data = {
                                "id": str(invoice.id),
                                "invoice_number": invoice.invoice_number,
                                "vendor_name": invoice.vendor_name,
                                "total": float(invoice.total) if invoice.total else 0,
                                "currency": invoice.currency,
                                "status": invoice.status
                            }
                            
                            # Run quality analysis for accuracy reviews
                            if review_stage == "accuracy":
                                quality_check = analyze_invoice_quality(invoice_data)
                                quick_actions = generate_quick_actions(invoice_data, review_stage, quality_check)
                            
                            # Run compliance analysis for compliance reviews
                            elif review_stage == "compliance":
                                contract_match = analyze_contract_compliance(invoice_data)
                                # For compliance, create a quality check structure for quick actions
                                quality_check = {
                                    "issue_count": contract_match["discrepancy_count"],
                                    "severity": "critical" if contract_match["high_priority_count"] > 0 else (
                                        "warning" if contract_match["discrepancy_count"] > 0 else "clean"
                                    ),
                                    "issues": [],
                                    "recommendations": []
                                }
                                quick_actions = generate_quick_actions(invoice_data, review_stage, quality_check)
                    except Exception as e:
                        logger.error("error_building_invoice_data", error=str(e))
                
                # Check for warnings in the response
                has_warning = "Contract Discrepancies" in content or "⚠️" in content or "High Priority" in content or "🔴" in content
                break
        
        # If we found review tool call, create enhanced metadata with analysis
        if invoice_number and review_stage and invoice_data:
            metadata = {
                "related_resource": {
                    "type": "invoice",
                    "id": invoice_data["id"],
                    "action": f"review_{review_stage}",
                    "has_warning": has_warning,
                    "invoice_data": invoice_data,
                    "review_data": {
                        "review_stage": review_stage
                    }
                }
            }
            
            # Add quality check for accuracy reviews
            if quality_check and review_stage == "accuracy":
                metadata["related_resource"]["review_data"]["quality_check"] = {
                    "issue_count": quality_check["issue_count"],
                    "severity": quality_check["severity"],
                    "issues": quality_check["issues"],
                    "recommendations": quality_check["recommendations"]
                }
            
            # Add contract match for compliance reviews
            if contract_match and review_stage == "compliance":
                metadata["related_resource"]["review_data"]["contract_match"] = {
                    "match_score": contract_match["match_score"],
                    "discrepancy_count": contract_match["discrepancy_count"],
                    "high_priority_count": contract_match["high_priority_count"],
                    "can_approve": contract_match["can_approve"]
                }
            
            # Add quick actions
            if quick_actions:
                metadata["quick_actions"] = quick_actions
            
            return metadata
        
        # For non-review single invoice operations (get_invoice_info, get_next_pending_invoice, etc.)
        # Store context but don't include invoice_data (no card display)
        if invoice_number:
            return {
                "context": {
                    "recent_invoice_numbers": [invoice_number] + [n for n in recent_invoice_numbers if n != invoice_number][:4],
                    "operation": tool_name or "unknown"
                }
            }
        
        # No metadata found
        return {}
    
    def chat(self, message: str, user_id: str, session_id: str, db: Any) -> Dict[str, Any]:
        """
        Process a chat message.
        
        Args:
            message: User message
            user_id: User ID
            session_id: Chat session ID  
            db: Database session (unused - here for compatibility)
            
        Returns:
            Dict with response and metadata
        """
        try:
            logger.info("chat_message_received", 
                       message=message, 
                       user_id=user_id,
                       session_id=session_id)
            
            # Load conversation history for context
            history_messages = self._load_conversation_history(session_id, db)
            
            # Add current user message to history
            all_messages = history_messages + [HumanMessage(content=message)]
            
            # Invoke agent with full conversation context and increased recursion limit
            result = self.graph.invoke(
                {"messages": all_messages},
                config={"recursion_limit": 100}
            )
            
            # Extract response
            messages = result.get("messages", [])
            if messages:
                last_message = messages[-1]
                response_text = last_message.content if hasattr(last_message, 'content') else str(last_message)
            else:
                response_text = "I'm not sure how to help with that."
            
            # Extract metadata from tool results
            metadata = self._extract_metadata(messages)
            
            logger.info("chat_response_generated", 
                       response_length=len(response_text),
                       has_metadata=bool(metadata),
                       session_id=session_id)
            
            return {
                "response": response_text,
                "timestamp": datetime.utcnow().isoformat(),
                "user_id": user_id,
                "session_id": session_id,
                "metadata": metadata
            }
            
        except Exception as e:
            logger.error("chat_failed", error=str(e), session_id=session_id)
            return {
                "response": f"I encountered an error: {str(e)}. Please try again.",
                "timestamp": datetime.utcnow().isoformat(),
                "error": str(e),
                "metadata": {}
            }


# Global agent instance
_agent_instance = None


def get_chat_agent() -> CustomChatAgent:
    """Get or create the global chat agent instance."""
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = CustomChatAgent()
    return _agent_instance
