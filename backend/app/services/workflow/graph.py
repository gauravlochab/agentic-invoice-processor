"""
LangGraph state machine for invoice processing.
Implements: EXTRACT → VALIDATE → PERSIST → [INTERRUPT] → ACCURACY_REVIEW → [INTERRUPT] → COMPLIANCE_REVIEW → EXPORT
"""
from typing import Dict, Any
from datetime import datetime
import uuid
import os

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.postgres import PostgresSaver
from langchain_openai import ChatOpenAI

from app.services.workflow.states import InvoiceState
from app.services.ocr.ocr import ocr_service
from app.services.extraction.extractor import invoice_extractor
from app.services.contracts.match import contract_matcher
from app.services.storage import minio_client
from app.services.invoice_summarizer import generate_purpose_summary
from app.db.base import SessionLocal
from app.db.models import InvoiceDocument, Invoice, InvoiceLineItem, InvoiceStatusLog, Export
from app.core.logging import get_logger
from app.core.config import settings

logger = get_logger(__name__)


class InvoiceWorkflow:
    """
    LangGraph-based invoice processing workflow with human-in-the-loop pauses.
    """
    
    def __init__(self, checkpoint_conn_string: str = None):
        """
        Initialize workflow graph with PostgreSQL checkpointer.
        
        Args:
            checkpoint_conn_string: PostgreSQL connection string for state persistence
        """
        self.llm = ChatOpenAI(model="gpt-4-turbo", temperature=0)  # Using GPT-4-turbo for workflow orchestration
        
        # Build the state graph
        workflow = StateGraph(InvoiceState)
        
        # Add nodes (renamed to avoid conflicts with state attributes)
        workflow.add_node("extract_document", self.extract_document_node)
        workflow.add_node("validate_contract", self.validate_contract_node)
        workflow.add_node("persist_invoice", self.persist_invoice_node)
        workflow.add_node("process_accuracy_approval", self.accuracy_approved_node)
        workflow.add_node("process_compliance_approval", self.compliance_approved_node)
        workflow.add_node("create_export", self.create_export_node)
        workflow.add_node("handle_rejection", self.handle_rejection_node)
        
        # Add edges
        workflow.set_entry_point("extract_document")
        workflow.add_edge("extract_document", "validate_contract")
        workflow.add_edge("validate_contract", "persist_invoice")
        
        # After persist, pause for accuracy review (interrupt)
        workflow.add_conditional_edges(
            "persist_invoice",
            self.check_accuracy_decision,
            {
                "wait": END,  # Interrupt - wait for chat approval
                "approved": "process_accuracy_approval",
                "rejected": "handle_rejection"
            }
        )
        
        # After accuracy approval, pause for compliance review (interrupt)
        workflow.add_conditional_edges(
            "process_accuracy_approval",
            self.check_compliance_decision,
            {
                "wait": END,  # Interrupt - wait for chat approval
                "approved": "process_compliance_approval",
                "rejected": "handle_rejection"
            }
        )
        
        # After compliance approval, create export
        workflow.add_edge("process_compliance_approval", "create_export")
        workflow.add_edge("create_export", END)
        workflow.add_edge("handle_rejection", END)
        
        # Compile workflow (checkpointer disabled due to compatibility issues)
        self.graph = workflow.compile()
        logger.info("langgraph_1.0_workflow_initialized", 
                   checkpointer="None",
                   note="Running without checkpointing for now")
    
    # ===== NODE IMPLEMENTATIONS =====
    
    def extract_document_node(self, state: InvoiceState) -> InvoiceState:
        """
        Node: Extract text via OCR and structured data via LLM.
        """
        logger.info("extract_node_started", document_id=state["document_id"])
        
        db = SessionLocal()
        try:
            # Fetch document
            document = db.query(InvoiceDocument).filter(
                InvoiceDocument.id == state["document_id"]
            ).first()
            
            if not document:
                return {**state, "error": "Document not found", "status": "ERROR"}
            
            # Download file from MinIO
            file_data = minio_client.download_file(document.file_key)
            
            # Run OCR
            ocr_result = ocr_service.extract_text(file_data, document.content_type or "application/pdf")
            raw_text = ocr_result["raw_text"]
            
            # Run LLM extraction
            extract_result = invoice_extractor.extract(raw_text)
            extracted_data = extract_result["extracted"]
            
            # Update document in DB (convert Decimals to floats for JSON serialization)
            import json
            from decimal import Decimal
            
            def decimal_to_float(obj):
                """Convert Decimal objects to float for JSON serialization"""
                if isinstance(obj, dict):
                    return {k: decimal_to_float(v) for k, v in obj.items()}
                elif isinstance(obj, list):
                    return [decimal_to_float(item) for item in obj]
                elif isinstance(obj, Decimal):
                    return float(obj)
                return obj
            
            document.extracted_json = {
                "raw_text": raw_text,
                "extraction": decimal_to_float(extracted_data),
                "ocr_confidence": ocr_result["ocr_confidence"],
                "extraction_confidence": extract_result["confidence"]
            }
            document.ocr_confidence = ocr_result["ocr_confidence"]
            document.status = "EXTRACTED"
            document.updated_at = datetime.utcnow()
            db.commit()
            
            logger.info("extract_node_completed", 
                       document_id=state["document_id"],
                       ocr_confidence=ocr_result["ocr_confidence"])
            
            return {
                **state,
                "raw_text": raw_text,
                "ocr_confidence": ocr_result["ocr_confidence"],
                "ocr_method": ocr_result["method"],
                "extracted": extracted_data,
                "extraction_confidence": extract_result["confidence"],
                "validation_errors": extract_result["validation_errors"],
                "status": "EXTRACTED",
                "updated_at": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error("extract_node_failed", document_id=state["document_id"], error=str(e))
            return {**state, "error": str(e), "status": "EXTRACTION_FAILED"}
        finally:
            db.close()
    
    def validate_contract_node(self, state: InvoiceState) -> InvoiceState:
        """
        Node: Validate invoice against contract terms using enhanced matching.
        Performs comprehensive validation including line items, rates, coverage, and terms.
        """
        logger.info("validate_node_started", document_id=state["document_id"])
        
        # Check if extraction succeeded
        if state.get("status") == "EXTRACTION_FAILED" or "extracted" not in state:
            logger.warning("skipping_validation_due_to_extraction_failure", document_id=state["document_id"])
            return {
                **state,
                "contract_id": None,
                "discrepancies": [],
                "match_score": 0.0,
                "status": "VALIDATION_SKIPPED"
            }
        
        db = SessionLocal()
        try:
            from app.db.models import Contract, InvoiceDocument
            from app.services.contracts.store import contract_store
            
            # Find matching contract using enhanced fuzzy matching
            vendor_name = state["extracted"].get("vendor_name", "")
            currency = state["extracted"].get("currency")
            invoice_date_str = state["extracted"].get("invoice_date")
            invoice_date = datetime.strptime(invoice_date_str, "%Y-%m-%d").date() if invoice_date_str else None
            
            # Use contract store for better vendor matching
            contract = contract_store.get_contract_by_vendor(
                db=db,
                vendor_name=vendor_name,
                currency=currency,
                invoice_date=invoice_date
            )
            
            if not contract:
                logger.warning("no_contract_found", vendor=vendor_name)
                
                # Update document with "no contract" result
                document = db.query(InvoiceDocument).filter(
                    InvoiceDocument.id == state["document_id"]
                ).first()
                
                if document and document.extracted_json:
                    extracted_json = dict(document.extracted_json)
                    extracted_json["contract_match"] = {
                        "contract_id": None,
                        "match_score": 0.0,
                        "discrepancies": [],
                        "status": "NO_CONTRACT"
                    }
                    document.extracted_json = extracted_json
                    document.updated_at = datetime.utcnow()
                    db.commit()
                
                return {
                    **state,
                    "contract_id": None,
                    "discrepancies": [],
                    "match_score": 1.0,
                    "status": "VALIDATED"
                }
            
            # Get previous invoices for frequency validation
            previous_invoices = db.query(Invoice).filter(
                Invoice.vendor_name == vendor_name,
                Invoice.invoice_date < invoice_date if invoice_date else True,
                Invoice.status != "REJECTED"
            ).order_by(Invoice.invoice_date.desc()).limit(5).all()
            
            previous_dates = [
                inv.invoice_date.isoformat() 
                for inv in previous_invoices 
                if inv.invoice_date
            ]
            
            # Prepare comprehensive invoice data
            invoice_data = {
                "vendor_name": vendor_name,
                "currency": currency,
                "total": state["extracted"].get("total"),
                "invoice_date": invoice_date_str,
                "payment_terms": state["extracted"].get("payment_terms"),
                "line_items": state["extracted"].get("line_items", [])
            }
            
            contract_data = {
                "vendor_name": contract.vendor_name,
                "currency": contract.currency,
                "start_date": contract.start_date.isoformat() if contract.start_date else None,
                "end_date": contract.end_date.isoformat() if contract.end_date else None,
                "parsed_terms": contract.parsed_terms or {}
            }
            
            # Run enhanced matcher with all validators
            match_result = contract_matcher.match_invoice_to_contract(
                invoice_data=invoice_data,
                contract_data=contract_data,
                use_llm=True,  # Use GPT-4o for intelligent comprehensive matching
                previous_invoice_dates=previous_dates
            )
            
            # Persist match result to InvoiceDocument
            document = db.query(InvoiceDocument).filter(
                InvoiceDocument.id == state["document_id"]
            ).first()
            
            if document and document.extracted_json:
                extracted_json = dict(document.extracted_json)
                extracted_json["contract_match"] = {
                    "contract_id": str(contract.id),
                    "match_score": match_result["match_score"],
                    "discrepancies": match_result["discrepancies"],
                    "status": match_result["status"]
                }
                document.extracted_json = extracted_json
                document.updated_at = datetime.utcnow()
                db.commit()
            
            logger.info("validate_node_completed",
                       contract_id=str(contract.id),
                       match_score=match_result["match_score"],
                       discrepancies=len(match_result["discrepancies"]),
                       validation_status=match_result["status"])
            
            return {
                **state,
                "contract_id": str(contract.id),
                "discrepancies": match_result["discrepancies"],
                "match_score": match_result["match_score"],
                "status": "VALIDATED"
            }
            
        except Exception as e:
            logger.error("validate_node_failed", error=str(e))
            return {**state, "error": str(e), "status": "VALIDATION_FAILED"}
        finally:
            db.close()
    
    def persist_invoice_node(self, state: InvoiceState) -> InvoiceState:
        """
        Node: Persist invoice to database.
        Updates document status to prevent duplicate display in list views.
        """
        logger.info("persist_node_started", document_id=state["document_id"])
        
        # Check if extraction succeeded
        if state.get("status") in ["EXTRACTION_FAILED", "VALIDATION_SKIPPED", "VALIDATION_FAILED"] or "extracted" not in state:
            logger.warning("skipping_persist_due_to_upstream_failure", document_id=state["document_id"], status=state.get("status"))
            return {
                **state,
                "status": "PERSIST_SKIPPED"
            }
        
        db = SessionLocal()
        try:
            extracted = state["extracted"]
            
            # Helper function to parse Decimal strings (e.g., "Decimal('263760')" -> 263760)
            def parse_decimal_string(value):
                """Parse Decimal string representation to float"""
                if value is None:
                    return None
                if isinstance(value, (int, float)):
                    return float(value)
                if isinstance(value, str):
                    # Handle "Decimal('123.45')" format
                    if value.startswith("Decimal('") and value.endswith("')"):
                        return float(value[9:-2])  # Extract number from Decimal('...')
                    try:
                        return float(value)
                    except (ValueError, TypeError):
                        return None
                return float(value)
            
            # Check if invoice already exists (for workflow resume)
            existing_invoice = None
            if state.get("invoice_id"):
                existing_invoice = db.query(Invoice).filter(Invoice.id == state["invoice_id"]).first()
            
            if existing_invoice:
                # Update existing invoice (workflow resume case)
                logger.info("updating_existing_invoice", invoice_id=str(existing_invoice.id))
                invoice = existing_invoice
                invoice.updated_at = datetime.utcnow()
                db.commit()
                
                logger.info("persist_node_completed", invoice_id=str(invoice.id))
                
                return {
                    **state,
                    "invoice_id": str(invoice.id),
                    "status": invoice.status,  # Keep current status
                    "next_action": "accuracy_review" if invoice.status == "PENDING_ACCURACY" else "compliance_review"
                }
            
            # Generate AI-powered purpose summary from first line item
            purpose_summary = "General"  # Default fallback
            line_items_data = extracted.get("line_items", [])
            if line_items_data and len(line_items_data) > 0:
                first_description = line_items_data[0].get("description")
                if first_description:
                    try:
                        purpose_summary = generate_purpose_summary(first_description)
                        logger.info("ai_summary_generated", 
                                   purpose=first_description[:50], 
                                   summary=purpose_summary)
                    except Exception as e:
                        logger.error("ai_summary_generation_failed", error=str(e))
                        # Fallback: use first 3 words
                        words = first_description.split()
                        purpose_summary = ' '.join(words[:3]) if len(words) >= 3 else first_description
            
            # Create new Invoice record (initial workflow run)
            # Parse Decimal strings to proper numeric values
            invoice = Invoice(
                id=uuid.uuid4(),
                document_id=state["document_id"],
                vendor_name=extracted.get("vendor_name"),
                invoice_number=extracted.get("invoice_number"),
                invoice_date=datetime.strptime(extracted["invoice_date"], "%Y-%m-%d").date() if extracted.get("invoice_date") else None,
                currency=extracted.get("currency"),
                subtotal=parse_decimal_string(extracted.get("subtotal")),
                tax=parse_decimal_string(extracted.get("tax")),
                total=parse_decimal_string(extracted.get("total")),
                due_date=datetime.strptime(extracted["due_date"], "%Y-%m-%d").date() if extracted.get("due_date") else None,
                purchase_order=extracted.get("purchase_order"),
                payment_terms=extracted.get("payment_terms"),
                purpose_summary=purpose_summary,  # AI-generated summary
                # Contract matching fields from validation node
                contract_id=uuid.UUID(state["contract_id"]) if state.get("contract_id") else None,
                match_score=state.get("match_score"),
                discrepancies=state.get("discrepancies"),
                status="PENDING_ACCURACY",
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            db.add(invoice)
            db.flush()
            
            # Create line items
            for item_data in extracted.get("line_items", []):
                line_item = InvoiceLineItem(
                    id=uuid.uuid4(),
                    invoice_id=invoice.id,
                    description=item_data.get("description"),
                    quantity=item_data.get("quantity"),
                    unit_price=item_data.get("unit_price"),
                    amount=item_data.get("amount"),
                    tax_rate=item_data.get("tax_rate")
                )
                db.add(line_item)
            
            # Log status
            status_log = InvoiceStatusLog(
                id=uuid.uuid4(),
                invoice_id=invoice.id,
                old_status=None,
                new_status="PENDING_ACCURACY",
                actor="system:langgraph",
                created_at=datetime.utcnow()
            )
            db.add(status_log)
            
            # Update document status to PROCESSING_COMPLETE to prevent duplicate display
            # The invoice record is now the source of truth for status tracking
            document = db.query(InvoiceDocument).filter(
                InvoiceDocument.id == state["document_id"]
            ).first()
            
            if document:
                document.status = "PROCESSING_COMPLETE"
                document.updated_at = datetime.utcnow()
                logger.info("document_marked_complete", 
                           document_id=str(document.id),
                           invoice_id=str(invoice.id))
            
            db.commit()
            
            logger.info("persist_node_completed", invoice_id=str(invoice.id))
            
            return {
                **state,
                "invoice_id": str(invoice.id),
                "status": "PENDING_ACCURACY",
                "next_action": "accuracy_review"
            }
            
        except Exception as e:
            logger.error("persist_node_failed", error=str(e))
            db.rollback()
            return {**state, "error": str(e), "status": "PERSIST_FAILED"}
        finally:
            db.close()
    
    def accuracy_approved_node(self, state: InvoiceState) -> InvoiceState:
        """
        Node: Handle accuracy approval with corrections.
        """
        logger.info("accuracy_approved_node", invoice_id=state.get("invoice_id"))
        
        db = SessionLocal()
        try:
            invoice = db.query(Invoice).filter(Invoice.id == state["invoice_id"]).first()
            
            if invoice:
                # Apply corrections if provided
                if state.get("corrections"):
                    for field, value in state["corrections"].items():
                        if hasattr(invoice, field):
                            setattr(invoice, field, value)
                
                invoice.status = "PENDING_COMPLIANCE"
                invoice.updated_at = datetime.utcnow()
                
                # Log status change
                status_log = InvoiceStatusLog(
                    id=uuid.uuid4(),
                    invoice_id=invoice.id,
                    old_status="PENDING_ACCURACY",
                    new_status="PENDING_COMPLIANCE",
                    actor="system:langgraph",
                    created_at=datetime.utcnow()
                )
                db.add(status_log)
                db.commit()
            
            return {
                **state,
                "status": "PENDING_COMPLIANCE",
                "next_action": "compliance_review"
            }
        finally:
            db.close()
    
    def compliance_approved_node(self, state: InvoiceState) -> InvoiceState:
        """
        Node: Handle compliance approval.
        """
        logger.info("compliance_approved_node", invoice_id=state.get("invoice_id"))
        
        db = SessionLocal()
        try:
            invoice = db.query(Invoice).filter(Invoice.id == state["invoice_id"]).first()
            
            if invoice:
                invoice.status = "APPROVED"
                invoice.updated_at = datetime.utcnow()
                
                # Log status change
                status_log = InvoiceStatusLog(
                    id=uuid.uuid4(),
                    invoice_id=invoice.id,
                    old_status="PENDING_COMPLIANCE",
                    new_status="APPROVED",
                    actor="system:langgraph",
                    created_at=datetime.utcnow()
                )
                db.add(status_log)
                db.commit()
            
            return {
                **state,
                "status": "APPROVED",
                "next_action": "create_export"
            }
        finally:
            db.close()
    
    def create_export_node(self, state: InvoiceState) -> InvoiceState:
        """
        Node: Create export record for approved invoice.
        """
        logger.info("create_export_node", invoice_id=state.get("invoice_id"))
        
        db = SessionLocal()
        try:
            invoice = db.query(Invoice).filter(Invoice.id == state["invoice_id"]).first()
            
            if invoice:
                export_payload = {
                    "invoice_id": str(invoice.id),
                    "vendor_name": invoice.vendor_name,
                    "invoice_number": invoice.invoice_number,
                    "invoice_date": invoice.invoice_date.isoformat() if invoice.invoice_date else None,
                    "total": float(invoice.total) if invoice.total else None,
                    "currency": invoice.currency,
                    "approved_at": datetime.utcnow().isoformat()
                }
                
                export = Export(
                    id=uuid.uuid4(),
                    invoice_id=invoice.id,
                    payload=export_payload,
                    sent_at=None,
                    created_at=datetime.utcnow()
                )
                db.add(export)
                db.commit()
                
                logger.info("export_created", invoice_id=str(invoice.id), export_id=str(export.id))
            
            return {
                **state,
                "status": "EXPORTED"
            }
        finally:
            db.close()
    
    def handle_rejection_node(self, state: InvoiceState) -> InvoiceState:
        """
        Node: Handle invoice rejection.
        """
        logger.info("handle_rejection_node", invoice_id=state.get("invoice_id"))
        
        db = SessionLocal()
        try:
            invoice = db.query(Invoice).filter(Invoice.id == state["invoice_id"]).first()
            
            if invoice:
                invoice.status = "REJECTED"
                invoice.updated_at = datetime.utcnow()
                
                status_log = InvoiceStatusLog(
                    id=uuid.uuid4(),
                    invoice_id=invoice.id,
                    old_status=invoice.status,
                    new_status="REJECTED",
                    actor="system:langgraph",
                    created_at=datetime.utcnow()
                )
                db.add(status_log)
                db.commit()
            
            return {
                **state,
                "status": "REJECTED"
            }
        finally:
            db.close()
    
    # ===== CONDITIONAL EDGE FUNCTIONS =====
    
    def check_accuracy_decision(self, state: InvoiceState) -> str:
        """
        Conditional edge: Check if accuracy review decision is made.
        """
        if state.get("accuracy_approved") is True:
            return "approved"
        elif state.get("accuracy_approved") is False:
            return "rejected"
        else:
            return "wait"  # Interrupt for human review
    
    def check_compliance_decision(self, state: InvoiceState) -> str:
        """
        Conditional edge: Check if compliance review decision is made.
        """
        if state.get("compliance_approved") is True:
            return "approved"
        elif state.get("compliance_approved") is False:
            return "rejected"
        else:
            return "wait"  # Interrupt for human review
    
    # ===== PUBLIC API =====
    
    def start_workflow(self, document_id: str, thread_id: str = None) -> Dict[str, Any]:
        """
        Start workflow for a document.
        
        Args:
            document_id: UUID of the document to process
            thread_id: Optional thread ID for state persistence
            
        Returns:
            Final state after workflow execution
        """
        initial_state: InvoiceState = {
            "document_id": document_id,
            "status": "STARTED",
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat()
        }
        
        config = {"configurable": {"thread_id": thread_id or document_id}}
        
        # Stream updates (using older LangGraph API)
        final_state = None
        for update in self.graph.stream(initial_state, config):
            logger.info("workflow_update", update=update)
            final_state = update
        
        return final_state
    
    def resume_workflow(self, thread_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        """
        Resume workflow from interrupt with new data (e.g., approval decision).
        
        Args:
            thread_id: Thread ID to resume
            updates: State updates (e.g., {"accuracy_approved": True})
            
        Returns:
            Final state after resumption
        """
        config = {"configurable": {"thread_id": thread_id}}
        
        # Update state and continue (removed stream_mode for compatibility)
        final_state = None
        for update in self.graph.stream(updates, config):
            logger.info("workflow_resume_update", update=update)
            final_state = update
        
        return final_state


# Global workflow instance
_workflow_instance = None


def get_workflow() -> InvoiceWorkflow:
    """
    Get or create the global workflow instance.
    """
    global _workflow_instance
    if _workflow_instance is None:
        # Use DATABASE_URL from settings (already has full connection string)
        checkpoint_conn = settings.database_url if hasattr(settings, 'database_url') else None
        _workflow_instance = InvoiceWorkflow(checkpoint_conn_string=checkpoint_conn)
    return _workflow_instance
