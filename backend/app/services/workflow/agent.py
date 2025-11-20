"""
LangChain v1 chat agent with tools for conversational invoice management.
Migrated to use create_agent() - the standard way in LangChain 1.0.
"""
from typing import Dict, Any
from datetime import datetime
import uuid

# ✅ WORKAROUND: Use LangGraph's create_react_agent instead of broken langchain.agents
from langgraph.prebuilt import create_react_agent
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

from app.db.base import SessionLocal
from app.db.models import Invoice, InvoiceDocument, InvoiceReview, InvoiceStatusLog
from app.services.workflow.graph import get_workflow
from app.core.logging import get_logger

logger = get_logger(__name__)


# ===== TOOL DEFINITIONS (using @tool decorator) =====

@tool
def get_invoice_info(invoice_id: str) -> str:
    """Get detailed information about a specific invoice by ID."""
    try:
        db = SessionLocal()
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            return f"Invoice {invoice_id} not found."
        
        # Get document info
        document = db.query(InvoiceDocument).filter(
            InvoiceDocument.id == invoice.document_id
        ).first()
        
        info = f"""Invoice Information:
ID: {invoice.id}
Vendor: {invoice.vendor_name}
Invoice Number: {invoice.invoice_number}
Date: {invoice.invoice_date}
Total: {invoice.currency} {invoice.total}
Status: {invoice.status}
Line Items: {len(invoice.line_items)} items
"""
        
        if document and document.extracted_json:
            discrepancies = document.extracted_json.get("contract_match", {}).get("discrepancies", [])
            if discrepancies:
                info += f"\nContract Discrepancies: {len(discrepancies)} found"
                for disc in discrepancies[:3]:
                    info += f"\n  - {disc.get('field')}: {disc.get('message')}"
        
        db.close()
        return info
        
    except Exception as e:
        logger.error("get_invoice_info_failed", error=str(e))
        return f"Error retrieving invoice: {str(e)}"


@tool
def approve_invoice(input_str: str) -> str:
    """Approve an invoice. Input format: 'invoice_id|comment' or just 'invoice_id'"""
    try:
        parts = input_str.split("|")
        invoice_id = parts[0].strip()
        comment = parts[1].strip() if len(parts) > 1 else "Approved via chat"
        
        db = SessionLocal()
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            db.close()
            return f"Invoice {invoice_id} not found."
        
        current_status = invoice.status
        document_id = str(invoice.document_id)
        
        # Get document
        document = db.query(InvoiceDocument).filter(
            InvoiceDocument.id == invoice.document_id
        ).first()
        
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
        
        # Reconstruct workflow state
        extracted_data = document.extracted_json.get("extraction", {}) if document and document.extracted_json else {}
        
        from app.services.workflow.states import InvoiceState
        
        workflow_state: InvoiceState = {
            "document_id": document_id,
            "invoice_id": str(invoice.id),
            "raw_text": document.extracted_json.get("raw_text") if document and document.extracted_json else None,
            "ocr_confidence": document.ocr_confidence if document else None,
            "ocr_method": "text_extraction",
            "extracted": extracted_data,
            "extraction_confidence": document.extracted_json.get("extraction_confidence") if document and document.extracted_json else None,
            "validation_errors": [],
            "contract_id": None,
            "discrepancies": [],
            "match_score": 1.0,
            "status": current_status,
            "error": None,
            "accuracy_approved": None,
            "compliance_approved": None,
            "reviewer_comments": comment,
            "corrections": None,
            "created_at": invoice.created_at.isoformat(),
            "updated_at": invoice.updated_at.isoformat(),
            "next_action": None
        }
        
        # Add approval decision
        if current_status == "PENDING_ACCURACY":
            workflow_state["accuracy_approved"] = True
            workflow = get_workflow()
            workflow.resume_workflow(document_id, workflow_state)
            return f"✅ Invoice {invoice_id} approved at accuracy stage. Status changed to PENDING_COMPLIANCE."
        
        elif current_status == "PENDING_COMPLIANCE":
            workflow_state["compliance_approved"] = True
            db2 = SessionLocal()
            try:
                invoice = db2.query(Invoice).filter(Invoice.id == invoice_id).first()
                if invoice:
                    invoice.status = "APPROVED"
                    invoice.updated_at = datetime.utcnow()
                    
                    status_log = InvoiceStatusLog(
                        id=uuid.uuid4(),
                        invoice_id=invoice.id,
                        old_status="PENDING_COMPLIANCE",
                        new_status="APPROVED",
                        actor="chat:compliance_approval",
                        created_at=datetime.utcnow()
                    )
                    db2.add(status_log)
                    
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
                        sent_at=None,
                        created_at=datetime.utcnow()
                    )
                    db2.add(export)
                    db2.commit()
                
                return f"✅ Invoice {invoice_id} fully approved! Status: APPROVED, Export created."
            finally:
                db2.close()
        
        else:
            return f"Invoice {invoice_id} is in {current_status} status and cannot be approved."
        
    except Exception as e:
        logger.error("approve_invoice_failed", error=str(e))
        return f"Error approving invoice: {str(e)}"


@tool
def reject_invoice(input_str: str) -> str:
    """Reject an invoice with a reason. Input format: 'invoice_id|reason'"""
    try:
        parts = input_str.split("|")
        invoice_id = parts[0].strip()
        reason = parts[1].strip() if len(parts) > 1 else "Rejected via chat"
        
        db = SessionLocal()
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            db.close()
            return f"Invoice {invoice_id} not found."
        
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
        
        workflow = get_workflow()
        
        if current_status == "PENDING_ACCURACY":
            updates = {"accuracy_approved": False, "reviewer_comments": reason}
        elif current_status == "PENDING_COMPLIANCE":
            updates = {"compliance_approved": False, "reviewer_comments": reason}
        else:
            return f"Invoice {invoice_id} is in {current_status} status and cannot be rejected."
        
        workflow.resume_workflow(str(invoice.document_id), updates)
        return f"❌ Invoice {invoice_id} rejected. Reason: {reason}"
        
    except Exception as e:
        logger.error("reject_invoice_failed", error=str(e))
        return f"Error rejecting invoice: {str(e)}"


@tool
def list_invoices(status_filter: str = "all") -> str:
    """List invoices with optional status filter. Input: status name like 'PENDING_ACCURACY' or 'all'"""
    try:
        db = SessionLocal()
        query = db.query(Invoice)
        
        if status_filter.lower() != "all":
            query = query.filter(Invoice.status == status_filter.upper())
        
        invoices = query.order_by(Invoice.created_at.desc()).limit(10).all()
        db.close()
        
        if not invoices:
            return f"No invoices found with status '{status_filter}'."
        
        summary = f"Found {len(invoices)} invoice(s)"
        if status_filter.lower() != "all":
            summary += f" with status {status_filter.upper()}"
        summary += ":\n\n"
        
        for inv in invoices:
            summary += f"• {inv.invoice_number or 'N/A'} - {inv.vendor_name} - {inv.currency} {inv.total} - Status: {inv.status}\n"
            summary += f"  ID: {inv.id}\n"
        
        summary += f"\nShowing top {len(invoices)} results. Use get_invoice_info to see details."
        
        return summary
        
    except Exception as e:
        logger.error("list_invoices_failed", error=str(e))
        return f"Error listing invoices: {str(e)}"


# ===== AGENT CLASS (using create_agent) =====

class InvoiceChatAgent:
    """
    Conversational agent using LangChain v1 create_agent() pattern.
    """
    
    def __init__(self):
        """Initialize chat agent with LangChain v1 create_agent()."""
        self.model = ChatOpenAI(model="gpt-4-turbo", temperature=0)
        
        # Define tools
        self.tools = [
            get_invoice_info,
            approve_invoice,
            reject_invoice,
            list_invoices,
        ]
        
        # System prompt
        self.system_prompt = """You are a precise AI assistant for invoice processing. You help users:
- Query invoice information
- Approve or reject invoices
- List and filter invoices

CRITICAL RULES:
1. NEVER invent or fabricate invoice data. Only report EXACTLY what the tools return.
2. If a tool returns 1 invoice, say "1 invoice found", not "here are some invoices".
3. Do NOT add example invoices or hypothetical data.
4. Only use data from tool outputs - no hallucinations.
5. If unsure, ask the user to clarify.

Always confirm actions like approvals and rejections.

Key invoice statuses:
- PENDING_ACCURACY: Awaiting accuracy review
- PENDING_COMPLIANCE: Awaiting compliance review  
- APPROVED: Fully approved and exported
- REJECTED: Rejected during review
"""
        
        # ✅ WORKAROUND: Use LangGraph's create_react_agent (avoids broken langchain.agents)
        self.agent = create_react_agent(
            self.model,
            self.tools,
            state_modifier=self.system_prompt
        )
        
        logger.info("invoice_chat_agent_initialized_v1", tools_count=len(self.tools))
    
    def chat(self, message: str, user_id: str, session_id: str, db: Any) -> Dict[str, Any]:
        """
        Process a chat message.
        
        Args:
            message: User message
            user_id: User ID
            session_id: Chat session ID
            db: Database session
            
        Returns:
            Dict with response
        """
        try:
            logger.info("chat_message_received", 
                       message=message, 
                       user_id=user_id,
                       session_id=session_id)
            
            # Invoke agent
            result = self.agent.invoke({
                "messages": [{"role": "user", "content": message}]
            })
            
            # Extract response
            response_text = result["messages"][-1].content if result.get("messages") else "I'm not sure how to help."
            
            logger.info("chat_response_generated", 
                       response_length=len(response_text),
                       session_id=session_id)
            
            return {
                "response": response_text,
                "timestamp": datetime.utcnow().isoformat(),
                "user_id": user_id,
                "session_id": session_id
            }
            
        except Exception as e:
            logger.error("chat_failed", error=str(e), session_id=session_id)
            return {
                "response": f"I encountered an error: {str(e)}. Please try again.",
                "timestamp": datetime.utcnow().isoformat(),
                "error": str(e)
            }


# Global agent instance
_agent_instance = None


def get_chat_agent() -> InvoiceChatAgent:
    """Get or create the global chat agent instance."""
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = InvoiceChatAgent()
    return _agent_instance
