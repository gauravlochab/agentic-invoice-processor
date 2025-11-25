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
from app.core.logging import get_logger

logger = get_logger(__name__)


# ===== CHAT STATE =====

class ChatAgentState(TypedDict):
    """State for chat agent - messages accumulate using add operator."""
    messages: Annotated[Sequence[BaseMessage], add]


# ===== TOOL DEFINITIONS =====

@tool
def get_invoice_info(invoice_id: str) -> str:
    """Get detailed information about a specific invoice by ID."""
    try:
        db = SessionLocal()
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            return f"Invoice {invoice_id} not found."
        
        document = db.query(InvoiceDocument).filter(
            InvoiceDocument.id == invoice.document_id
        ).first()
        
        # Concise summary format
        info = f"📄 **Invoice #{invoice.invoice_number}**\n\n"
        info += f"**Vendor:** {invoice.vendor_name}\n"
        info += f"**Amount:** {invoice.currency} {float(invoice.total):,.2f}\n"
        info += f"**Date:** {invoice.invoice_date}\n"
        info += f"**Status:** {invoice.status}\n"
        
        if invoice.line_items and len(invoice.line_items) > 0:
            info += f"**Line Items:** {len(invoice.line_items)}\n"
        
        if document and document.extracted_json:
            discrepancies = document.extracted_json.get("contract_match", {}).get("discrepancies", [])
            if discrepancies:
                info += f"\n⚠️ **{len(discrepancies)} Contract Discrepancy(ies)**:\n"
                for disc in discrepancies[:2]:
                    severity = disc.get('severity', 'MEDIUM')
                    info += f"  • [{severity}] {disc.get('message')}\n"
        
        info += f"\n**ID:** {invoice.id}"
        
        db.close()
        return info
        
    except Exception as e:
        logger.error("get_invoice_info_failed", error=str(e))
        return f"Error retrieving invoice: {str(e)}"


@tool
def approve_invoice(invoice_id: str, comment: str = "Approved via chat") -> str:
    """Approve an invoice at its current review stage."""
    try:
        db = SessionLocal()
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            db.close()
            return f"Invoice {invoice_id} not found."
        
        current_status = invoice.status
        document_id = str(invoice.document_id)
        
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
        
        # For PENDING_ACCURACY: Update directly (checkpointing disabled for now)
        if current_status == "PENDING_ACCURACY":
            db2 = SessionLocal()
            try:
                invoice = db2.query(Invoice).filter(Invoice.id == invoice_id).first()
                if invoice:
                    invoice.status = "PENDING_COMPLIANCE"
                    invoice.updated_at = datetime.utcnow()
                    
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
                
                return f"✅ Invoice {invoice_id} approved at accuracy stage. Moving to compliance review."
            except Exception as e:
                logger.error("accuracy_approval_failed", error=str(e), invoice_id=invoice_id)
                return f"⚠️ Error approving invoice: {str(e)}"
            finally:
                db2.close()
        
        # For PENDING_COMPLIANCE: Direct update
        elif current_status == "PENDING_COMPLIANCE":
            db2 = SessionLocal()
            try:
                invoice = db2.query(Invoice).filter(Invoice.id == invoice_id).first()
                if invoice:
                    invoice.status = "APPROVED"
                    invoice.updated_at = datetime.utcnow()
                    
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
                
                return f"✅ Invoice {invoice_id} fully approved! Export created."
            finally:
                db2.close()
        
        else:
            return f"Invoice {invoice_id} is in {current_status} status and cannot be approved."
        
    except Exception as e:
        logger.error("approve_invoice_failed", error=str(e))
        return f"Error approving invoice: {str(e)}"


@tool
def reject_invoice(invoice_id: str, reason: str = "Rejected via chat") -> str:
    """Reject an invoice with a reason."""
    try:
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
        
        # Update invoice status
        db2 = SessionLocal()
        try:
            invoice = db2.query(Invoice).filter(Invoice.id == invoice_id).first()
            if invoice:
                invoice.status = "REJECTED"
                invoice.updated_at = datetime.utcnow()
                db2.commit()
            
            return f"❌ Invoice {invoice_id} rejected. Reason: {reason}"
        finally:
            db2.close()
        
    except Exception as e:
        logger.error("reject_invoice_failed", error=str(e))
        return f"Error rejecting invoice: {str(e)}"


@tool
def list_invoices(status_filter: str = "all") -> str:
    """List invoices with optional status filter. Use 'all' for all invoices or status like 'PENDING_ACCURACY'."""
    try:
        db = SessionLocal()
        query = db.query(Invoice)
        
        if status_filter.lower() != "all":
            query = query.filter(Invoice.status == status_filter.upper())
        
        invoices = query.order_by(Invoice.created_at.desc()).all()
        db.close()
        
        if not invoices:
            return f"No invoices found with status '{status_filter}'."
        
        # Smart formatting based on count
        if len(invoices) <= 3:
            # Show brief details for 3 or fewer
            summary = f"Found {len(invoices)} invoice(s)"
            if status_filter.lower() != "all":
                summary += f" with status {status_filter.upper()}"
            summary += ":\n\n"
            
            for inv in invoices:
                summary += f"📄 {inv.vendor_name} - ₹{float(inv.total):,.2f}\n"
                summary += f"   Invoice #{inv.invoice_number} - {inv.status}\n"
                summary += f"   ID: {inv.id}\n\n"
            
            return summary
        else:
            # Show count and top 3 for many invoices
            total_amount = sum(float(inv.total) for inv in invoices if inv.total)
            summary = f"Found {len(invoices)} invoices"
            if status_filter.lower() != "all":
                summary += f" with status {status_filter.upper()}"
            summary += f"\nTotal Amount: ₹{total_amount:,.2f}\n\n"
            summary += "Top 3 by amount:\n"
            
            top_3 = sorted(invoices, key=lambda x: float(x.total) if x.total else 0, reverse=True)[:3]
            for inv in top_3:
                summary += f"• {inv.vendor_name} - ₹{float(inv.total):,.2f} - #{inv.invoice_number}\n"
            
            return summary
        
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
        
        # Get document for discrepancies
        document = db.query(InvoiceDocument).filter(
            InvoiceDocument.id == invoice.document_id
        ).first()
        
        # Formatted summary with action suggestion
        info = f"📋 **Next Invoice for Review**\n\n"
        info += f"**Invoice #:** {invoice.invoice_number}\n"
        info += f"**Vendor:** {invoice.vendor_name}\n"
        info += f"**Amount:** {invoice.currency} {float(invoice.total):,.2f}\n"
        info += f"**Date:** {invoice.invoice_date}\n"
        info += f"**Status:** {invoice.status}\n"
        
        if document and document.extracted_json:
            discrepancies = document.extracted_json.get("contract_match", {}).get("discrepancies", [])
            if discrepancies:
                high_priority = [d for d in discrepancies if d.get('severity') == 'HIGH']
                if high_priority:
                    info += f"\n🔴 **{len(high_priority)} High Priority Issue(s)**\n"
                else:
                    info += f"\n⚠️ **{len(discrepancies)} Discrepancy(ies) Found**\n"
        
        info += f"\n**ID:** {invoice.id}\n"
        info += f"\n💡 *You can approve this invoice or view more details.*"
        
        db.close()
        return info
        
    except Exception as e:
        logger.error("get_next_pending_invoice_failed", error=str(e))
        return f"Error retrieving next invoice: {str(e)}"


@tool
def start_accuracy_review(invoice_id: str) -> str:
    """
    Start accuracy review for a specific invoice.
    Returns simplified invoice summary with OCR confidence for chat display.
    Use this when user wants to review invoice accuracy or OCR extraction quality.
    """
    try:
        db = SessionLocal()
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            db.close()
            return f"Invoice {invoice_id} not found."
        
        # Get document for OCR confidence
        document = db.query(InvoiceDocument).filter(
            InvoiceDocument.id == invoice.document_id
        ).first()
        
        # Build simplified summary (NO line items for chat)
        info = f"🔍 **Accuracy Review: Invoice #{invoice.invoice_number}**\n\n"
        info += f"**Vendor:** {invoice.vendor_name}\n"
        info += f"**Amount:** {invoice.currency} {float(invoice.total):,.2f}\n"
        info += f"**Date:** {invoice.invoice_date}\n"
        info += f"**Status:** {invoice.status}\n"
        
        # Add OCR confidence if available
        if document and document.extracted_json:
            ocr_confidence = document.extracted_json.get("ocr_confidence")
            if ocr_confidence:
                confidence_pct = float(ocr_confidence) * 100
                info += f"**OCR Confidence:** {confidence_pct:.1f}%"
                
                if confidence_pct < 85:
                    info += " ⚠️ (Low confidence - review carefully)\n"
                else:
                    info += " ✓\n"
            
            # Show line items count
            line_items = invoice.line_items
            if line_items:
                info += f"**Line Items:** {len(line_items)} items\n"
        
        info += f"\n**Invoice ID:** {invoice.id}\n"
        info += f"\n💡 *Click 'Review Details' to see full extraction and make edits.*"
        
        db.close()
        return info
        
    except Exception as e:
        logger.error("start_accuracy_review_failed", error=str(e), invoice_id=invoice_id)
        return f"Error starting accuracy review: {str(e)}"


@tool
def start_compliance_review(invoice_id: str) -> str:
    """
    Start compliance review for a specific invoice.
    Returns contract matching analysis with discrepancies summary.
    Use this when user wants to review contract compliance or matching.
    """
    try:
        db = SessionLocal()
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            db.close()
            return f"Invoice {invoice_id} not found."
        
        # Get document for contract match data
        document = db.query(InvoiceDocument).filter(
            InvoiceDocument.id == invoice.document_id
        ).first()
        
        # Build compliance summary
        info = f"📋 **Compliance Review: Invoice #{invoice.invoice_number}**\n\n"
        info += f"**Vendor:** {invoice.vendor_name}\n"
        info += f"**Amount:** {invoice.currency} {float(invoice.total):,.2f}\n"
        info += f"**Date:** {invoice.invoice_date}\n"
        info += f"**Status:** {invoice.status}\n"
        
        # Extract contract matching data
        if document and document.extracted_json:
            contract_match = document.extracted_json.get("contract_match", {})
            match_score = contract_match.get("match_score")
            discrepancies = contract_match.get("discrepancies", [])
            
            if match_score is not None:
                match_pct = float(match_score) * 100
                info += f"\n**Contract Match Score:** {match_pct:.1f}%"
                
                if match_pct < 80:
                    info += " ⚠️ (Low match)\n"
                else:
                    info += " ✓\n"
            
            if discrepancies:
                # Count by severity
                high = len([d for d in discrepancies if d.get('severity') == 'HIGH'])
                medium = len([d for d in discrepancies if d.get('severity') == 'MEDIUM'])
                low = len([d for d in discrepancies if d.get('severity') == 'LOW'])
                
                info += f"\n**Discrepancies Found:**\n"
                if high > 0:
                    info += f"  🔴 {high} High Priority\n"
                if medium > 0:
                    info += f"  🟡 {medium} Medium Priority\n"
                if low > 0:
                    info += f"  🟢 {low} Low Priority\n"
                
                # Show first 2 high priority discrepancies
                high_discs = [d for d in discrepancies if d.get('severity') == 'HIGH'][:2]
                if high_discs:
                    info += f"\n**Top Issues:**\n"
                    for disc in high_discs:
                        info += f"  • {disc.get('message', 'Unknown issue')}\n"
            else:
                info += f"\n✅ **No contract discrepancies found**\n"
        
        info += f"\n**Invoice ID:** {invoice.id}\n"
        info += f"\n💡 *Click 'Review Contract' to see detailed matching and contract terms.*"
        
        db.close()
        return info
        
    except Exception as e:
        logger.error("start_compliance_review_failed", error=str(e), invoice_id=invoice_id)
        return f"Error starting compliance review: {str(e)}"


# ===== AGENT GRAPH NODES =====

def call_model(state: ChatAgentState) -> Dict[str, Any]:
    """Call the LLM with tools bound."""
    from langchain_core.messages import SystemMessage
    
    system_prompt = """You are a precise AI assistant for invoice processing. You help users:
- Query invoice information
- Approve or reject invoices
- List and filter invoices
- Review invoices in queue ("start review", "next")
- Start accuracy reviews (use start_accuracy_review tool)
- Start compliance reviews (use start_compliance_review tool)

REVIEW WORKFLOW GUIDANCE:
- When user asks to "review" an invoice, use start_accuracy_review or start_compliance_review based on context
- For accuracy reviews: Focus on OCR extraction quality, field accuracy
- For compliance reviews: Focus on contract matching, discrepancies
- Always provide concise summaries in chat - full details are in the modal
- After presenting review summary, suggest user click "Review Details" button

CRITICAL RULES:
1. NEVER invent or fabricate invoice data. Only report EXACTLY what the tools return.
2. If a tool returns 1 invoice, say "1 invoice found", not "here are some invoices".
3. Do NOT add example invoices or hypothetical data.
4. Only use data from tool outputs - no hallucinations.
5. Keep responses concise - avoid showing full line items in chat.
6. If unsure, ask the user to clarify.

Always confirm actions like approvals and rejections."""
    
    model = ChatOpenAI(model="gpt-4-turbo", temperature=0)
    
    # Bind tools to model (including new review tools)
    tools = [
        get_invoice_info,
        approve_invoice,
        reject_invoice,
        list_invoices,
        get_next_pending_invoice,
        start_accuracy_review,
        start_compliance_review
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
    
    # Build tools map (including new review tools)
    tools_map = {
        "get_invoice_info": get_invoice_info,
        "approve_invoice": approve_invoice,
        "reject_invoice": reject_invoice,
        "list_invoices": list_invoices,
        "get_next_pending_invoice": get_next_pending_invoice,
        "start_accuracy_review": start_accuracy_review,
        "start_compliance_review": start_compliance_review,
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
        
        # Compile (no checkpointer here - will be added at invocation)
        self.graph = workflow.compile()
        
        logger.info("custom_chat_agent_initialized", tools_count=5)
    
    def _extract_metadata(self, messages: list[BaseMessage]) -> Dict[str, Any]:
        """
        Extract invoice references from tool call results to create smart action metadata.
        
        Args:
            messages: List of messages from the conversation
            
        Returns:
            Metadata dict with related_resource info if found
        """
        # Look for the most recent tool call (AIMessage with tool_calls)
        # to determine which review tool was called and extract invoice_id
        invoice_id = None
        review_stage = None
        tool_name = None
        
        # First, find the tool call (AIMessage)
        for message in reversed(messages):
            if hasattr(message, 'tool_calls') and message.tool_calls:
                tool_call = message.tool_calls[0]  # Get first tool call
                tool_name = tool_call.get("name", "")
                
                # Extract invoice_id from tool arguments (more reliable)
                tool_args = tool_call.get("args", {})
                invoice_id = tool_args.get("invoice_id")
                
                # Determine review stage from tool name
                if tool_name == "start_accuracy_review":
                    review_stage = "accuracy"
                elif tool_name == "start_compliance_review":
                    review_stage = "compliance"
                
                break
        
        # Then, find the corresponding tool result (ToolMessage) and parse invoice data
        has_warning = False
        invoice_data = None
        
        for message in reversed(messages):
            if isinstance(message, ToolMessage):
                content = message.content if hasattr(message, 'content') else str(message)
                
                # If we haven't found invoice_id yet, try regex as fallback
                if not invoice_id:
                    uuid_match = re.search(r"Invoice\s+([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", content, re.IGNORECASE)
                    if uuid_match:
                        invoice_id = uuid_match.group(1)
                
                # Parse invoice data from the response
                if invoice_id and (tool_name == "start_accuracy_review" or tool_name == "start_compliance_review"):
                    try:
                        # Extract invoice details from the tool response
                        db = SessionLocal()
                        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
                        if invoice:
                            invoice_data = {
                                "id": str(invoice.id),
                                "invoice_number": invoice.invoice_number,
                                "vendor_name": invoice.vendor_name,
                                "total": float(invoice.total) if invoice.total else 0,
                                "currency": invoice.currency,
                                "status": invoice.status
                            }
                        db.close()
                    except Exception as e:
                        logger.error("error_building_invoice_data", error=str(e))
                
                # Check for warnings in the response
                has_warning = "Contract Discrepancies" in content or "⚠️" in content or "High Priority" in content
                break
        
        # If we found review tool call, create enhanced metadata with invoice_data
        if invoice_id and review_stage and invoice_data:
            return {
                "related_resource": {
                    "type": "invoice",
                    "id": invoice_id,
                    "action": f"review_{review_stage}",
                    "has_warning": has_warning,
                    "invoice_data": invoice_data,
                    "review_data": {
                        "review_stage": review_stage
                    }
                }
            }
        # Otherwise, return basic metadata if we found an invoice_id
        elif invoice_id:
            return {
                "related_resource": {
                    "type": "invoice",
                    "id": invoice_id,
                    "action": "view",
                    "has_warning": has_warning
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
            
            # Invoke agent (no checkpointer for now - can add later)
            result = self.graph.invoke({
                "messages": [HumanMessage(content=message)]
            })
            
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
