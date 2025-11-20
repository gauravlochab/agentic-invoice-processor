"""
Custom Chat Agent using pure LangGraph primitives.
Built to avoid broken LangChain 1.0.7 imports (InjectedState issue).
Uses the same StateGraph + checkpointing pattern as invoice workflow.
"""
from typing import TypedDict, Annotated, Sequence, Dict, Any
from datetime import datetime
import uuid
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
        
        summary += f"\nShowing top {len(invoices)} results."
        
        return summary
        
    except Exception as e:
        logger.error("list_invoices_failed", error=str(e))
        return f"Error listing invoices: {str(e)}"


# ===== AGENT GRAPH NODES =====

def call_model(state: ChatAgentState) -> Dict[str, Any]:
    """Call the LLM with tools bound."""
    from langchain_core.messages import SystemMessage
    
    system_prompt = """You are a precise AI assistant for invoice processing. You help users:
- Query invoice information
- Approve or reject invoices
- List and filter invoices

CRITICAL RULES:
1. NEVER invent or fabricate invoice data. Only report EXACTLY what the tools return.
2. If a tool returns 1 invoice, say "1 invoice found", not "here are some invoices".
3. Do NOT add example invoices or hypothetical data.
4. Only use data from tool outputs - no hallucinations.
5. If unsure, ask the user to clarify.

Always confirm actions like approvals and rejections."""
    
    model = ChatOpenAI(model="gpt-4-turbo", temperature=0)
    
    # Bind tools to model
    tools = [get_invoice_info, approve_invoice, reject_invoice, list_invoices]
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
    
    # Build tools map
    tools_map = {
        "get_invoice_info": get_invoice_info,
        "approve_invoice": approve_invoice,
        "reject_invoice": reject_invoice,
        "list_invoices": list_invoices,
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
        
        logger.info("custom_chat_agent_initialized", tools_count=4)
    
    def chat(self, message: str, user_id: str, session_id: str, db: Any) -> Dict[str, Any]:
        """
        Process a chat message.
        
        Args:
            message: User message
            user_id: User ID
            session_id: Chat session ID  
            db: Database session (unused - here for compatibility)
            
        Returns:
            Dict with response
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


def get_chat_agent() -> CustomChatAgent:
    """Get or create the global chat agent instance."""
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = CustomChatAgent()
    return _agent_instance
