"""
Invoice CRUD and review actions router.
"""
import hashlib
import uuid
from datetime import datetime, date
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, Query, status as http_status
from sqlalchemy.orm import Session
from typing import List, Optional

from app.api.deps import get_db, get_current_user
from app.db.models import InvoiceDocument, User
from app.db.schemas import UploadResponse, InvoiceDocumentOut
from app.services.storage import minio_client
from app.core.logging import get_logger
from app.services.workflow.graph import get_workflow

logger = get_logger(__name__)

router = APIRouter()


def compute_sha256(file_data: bytes) -> str:
    """Compute SHA256 hash of file data."""
    return hashlib.sha256(file_data).hexdigest()


@router.post("/upload", response_model=UploadResponse)
async def upload_invoice(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Upload invoice file (PDF/image).
    
    - Computes SHA256 for deduplication
    - Stores file in MinIO
    - Creates invoice_documents row with RECEIVED status
    - Enqueues OCR task
    """
    try:
        # Read file data
        file_data = await file.read()
        
        # Compute SHA256 for deduplication
        file_hash = compute_sha256(file_data)
        
        # Check if document already exists
        existing_doc = db.query(InvoiceDocument).filter(
            InvoiceDocument.sha256 == file_hash
        ).first()
        
        if existing_doc:
            logger.info(
                "duplicate_file_detected",
                document_id=str(existing_doc.id),
                sha256=file_hash
            )
            return UploadResponse(
                document_id=existing_doc.id,
                message="File already exists (duplicate)"
            )
        
        # Generate unique file key
        file_extension = file.filename.split('.')[-1] if '.' in file.filename else 'pdf'
        file_key = f"invoices/{uuid.uuid4()}.{file_extension}"
        
        # Upload to MinIO
        import io
        file_stream = io.BytesIO(file_data)
        minio_client.upload_file(
            file_stream,
            file_key,
            file.content_type or "application/pdf"
        )
        
        # Create invoice_documents row
        document = InvoiceDocument(
            id=uuid.uuid4(),
            source="upload",
            file_key=file_key,
            content_type=file.content_type,
            sha256=file_hash,
            status="RECEIVED",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        db.add(document)
        db.commit()
        db.refresh(document)
        
        logger.info(
            "invoice_uploaded",
            document_id=str(document.id),
            file_key=file_key,
            size=len(file_data)
        )
        
        # Start CrewAI Ingestion Crew (async processing)
        try:
            import threading
            from app.crew.crew import InvoiceIngestionCrew
            
            def run_crew(doc_id):
                try:
                    logger.info("crew_thread_starting", document_id=doc_id)
                    crew = InvoiceIngestionCrew(doc_id)
                    crew.kickoff()
                    logger.info("crew_thread_finished", document_id=doc_id)
                except Exception as e:
                    logger.error("crew_thread_failed", document_id=doc_id, error=str(e))
                    import traceback
                    traceback.print_exc()
                
            # Run crew in background thread
            threading.Thread(
                target=run_crew,
                args=(str(document.id),),
                daemon=True
            ).start()
            logger.info("crewai_ingestion_started", document_id=str(document.id))
        except Exception as e:
            logger.error("failed_to_start_crew", error=str(e), document_id=str(document.id))
        
        return UploadResponse(document_id=document.id)
        
    except Exception as e:
        logger.error("upload_failed", error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Upload failed: {str(e)}"
        )


@router.get("")
async def list_invoices(
    status: Optional[List[str]] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    vendors: Optional[List[str]] = Query(None),
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    List invoices with multiple filter options.
    Returns data from invoices table (primary) with document metadata.
    
    Query parameters:
    - status: Filter by status (multiple values supported)
    - date_from: Filter by invoice date >= this date
    - date_to: Filter by invoice date <= this date
    - vendors: Filter by vendor names (multiple values supported)
    - skip: Number of records to skip for pagination
    - limit: Maximum number of records to return (max 100)
    """
    from app.db.models import Invoice
    
    result = []
    
    # Define early-stage document statuses (before invoice creation)
    early_stage_statuses = ['RECEIVED', 'OCR_DONE']
    
    # Check if filtering by early-stage status only
    if status and all(s in early_stage_statuses for s in status):
        # Query documents that DON'T have invoice records yet
        documents_query = db.query(InvoiceDocument).outerjoin(
            Invoice, InvoiceDocument.id == Invoice.document_id
        ).filter(
            Invoice.id.is_(None),  # No invoice record exists
            InvoiceDocument.status.in_(status)
        ).order_by(
            InvoiceDocument.created_at.desc()
        ).offset(skip).limit(min(limit, 100))
        
        return documents_query.all()
    
    # For all other cases, query from invoices table (source of truth)
    query = db.query(Invoice)
    
    # Apply status filter if provided
    if status and len(status) > 0:
        # Filter out early-stage statuses from invoice query
        invoice_statuses = [s for s in status if s not in early_stage_statuses]
        if invoice_statuses:
            query = query.filter(Invoice.status.in_(invoice_statuses))
    
    # Apply date range filters
    if date_from:
        query = query.filter(Invoice.invoice_date >= date_from)
    if date_to:
        query = query.filter(Invoice.invoice_date <= date_to)
    
    # Apply vendor filter
    if vendors and len(vendors) > 0:
        query = query.filter(Invoice.vendor_name.in_(vendors))
    
    # Get invoices with ordering
    invoices = query.order_by(Invoice.created_at.desc()).offset(skip).limit(min(limit, 100)).all()
    
    # Build response with combined data from both tables
    for invoice in invoices:
        document = db.query(InvoiceDocument).filter(
            InvoiceDocument.id == invoice.document_id
        ).first()
        
        # Get purpose from first line item description if available
        purpose = None
        if invoice.line_items and len(invoice.line_items) > 0:
            purpose = invoice.line_items[0].description
        
        result.append({
            "id": str(invoice.id),
            "source": document.source if document else "upload",
            "file_key": document.file_key if document else None,
            "content_type": document.content_type if document else None,
            "sha256": document.sha256 if document else None,
            "status": invoice.status,
            "ocr_confidence": document.ocr_confidence if document else None,
            "extracted_json": document.extracted_json if document else None,
            "error": None,
            "created_at": invoice.created_at,
            "updated_at": invoice.updated_at,
            # Enhanced fields
            "vendor_name": invoice.vendor_name,
            "invoice_number": invoice.invoice_number,
            "invoice_date": invoice.invoice_date.isoformat() if invoice.invoice_date else None,
            "due_date": invoice.due_date.isoformat() if invoice.due_date else None,
            "total": float(invoice.total) if invoice.total else None,
            "currency": invoice.currency,
            "purpose": purpose,
            "purpose_summary": invoice.purpose_summary  # AI-generated summary
        })
    
    return result


@router.get("/vendors")
async def get_vendors(db: Session = Depends(get_db)):
    """
    Get unique vendor names for filter dropdown.
    Returns list of vendor names sorted alphabetically.
    """
    from app.db.models import Invoice
    
    try:
        vendors = db.query(Invoice.vendor_name)\
                    .filter(Invoice.vendor_name.isnot(None))\
                    .distinct()\
                    .order_by(Invoice.vendor_name)\
                    .all()
        
        vendor_list = [v[0] for v in vendors if v[0]]
        
        logger.info("vendors_fetched", count=len(vendor_list))
        return {"vendors": vendor_list}
        
    except Exception as e:
        logger.error("get_vendors_failed", error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get vendors: {str(e)}"
        )


@router.get("/{id}")
async def get_invoice(
    id: str,
    db: Session = Depends(get_db)
):
    """
    Get invoice/document details by ID.
    Handles both document_id (for RECEIVED status) and invoice_id (for processed invoices).
    Returns full invoice data with line items and document info.
    """
    from app.db.models import Invoice
    
    try:
        # Try to find invoice by ID first
        invoice = db.query(Invoice).filter(Invoice.id == id).first()
        
        if invoice:
            # Found invoice - return full data
            document = db.query(InvoiceDocument).filter(
                InvoiceDocument.id == invoice.document_id
            ).first()
            
            response = {
                "id": str(invoice.id),
                "document_id": str(invoice.document_id),
                "vendor_name": invoice.vendor_name,
                "invoice_number": invoice.invoice_number,
                "invoice_date": invoice.invoice_date.isoformat() if invoice.invoice_date else None,
                "currency": invoice.currency,
                "subtotal": float(invoice.subtotal) if invoice.subtotal else None,
                "tax": float(invoice.tax) if invoice.tax else None,
                "total": float(invoice.total) if invoice.total else None,
                "status": invoice.status,
                "line_items": [
                    {
                        "id": str(item.id),
                        "description": item.description,
                        "quantity": float(item.quantity) if item.quantity else None,
                        "unit_price": float(item.unit_price) if item.unit_price else None,
                        "amount": float(item.amount) if item.amount else None
                    }
                    for item in invoice.line_items
                ],
                "extracted_json": document.extracted_json if document else None,
                "file_key": document.file_key if document else None,
                "ocr_confidence": document.ocr_confidence if document else None,
                "contract_id": str(invoice.contract_id) if invoice.contract_id else None,
                "match_score": float(invoice.match_score) if invoice.match_score else None,
                "discrepancies": invoice.discrepancies if invoice.discrepancies else []
            }
            return response
        
        # Not found as invoice - try as document_id
        document = db.query(InvoiceDocument).filter(InvoiceDocument.id == id).first()
        
        if document:
            # Document found but no invoice yet (still in RECEIVED/EXTRACTED status)
            response = {
                "id": str(document.id),
                "document_id": str(document.id),
                "status": document.status,
                "file_key": document.file_key,
                "source": document.source,
                "created_at": document.created_at.isoformat() if document.created_at else None,
                "ocr_confidence": document.ocr_confidence,
                "extracted_json": document.extracted_json,
                "message": f"Document is in {document.status} status. Invoice not yet created."
            }
            return response
        
        # Neither invoice nor document found
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Invoice or document not found"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("get_invoice_failed", id=id, error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get invoice: {str(e)}"
        )


@router.post("/{invoice_id}/accuracy/approve")
async def approve_accuracy(
    invoice_id: str,
    review_data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Approve invoice at accuracy review stage.
    
    Saves corrections (if any), creates audit log with before/after JSON diff,
    and transitions to PENDING_COMPLIANCE status.
    """
    from app.db.models import Invoice, InvoiceReview, InvoiceStatusLog
    
    try:
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Invoice not found"
            )
        
        if invoice.status != "PENDING_ACCURACY":
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail=f"Invoice must be in PENDING_ACCURACY status, current status: {invoice.status}"
            )
        
        # Capture before state
        before_json = {
            "vendor_name": invoice.vendor_name,
            "invoice_number": invoice.invoice_number,
            "invoice_date": invoice.invoice_date.isoformat() if invoice.invoice_date else None,
            "currency": invoice.currency,
            "subtotal": float(invoice.subtotal) if invoice.subtotal else None,
            "tax": float(invoice.tax) if invoice.tax else None,
            "total": float(invoice.total) if invoice.total else None,
            "line_items": [
                {
                    "description": item.description,
                    "quantity": float(item.quantity) if item.quantity else None,
                    "amount": float(item.amount) if item.amount else None
                }
                for item in invoice.line_items
            ]
        }
        
        # Apply corrections if provided
        corrections = review_data.get("corrections", {})
        if corrections:
            for field, value in corrections.items():
                if hasattr(invoice, field):
                    setattr(invoice, field, value)
        
        # Capture after state
        after_json = {
            "vendor_name": invoice.vendor_name,
            "invoice_number": invoice.invoice_number,
            "invoice_date": invoice.invoice_date.isoformat() if invoice.invoice_date else None,
            "currency": invoice.currency,
            "subtotal": float(invoice.subtotal) if invoice.subtotal else None,
            "tax": float(invoice.tax) if invoice.tax else None,
            "total": float(invoice.total) if invoice.total else None
        }
        
        # Create review record
        review = InvoiceReview(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            reviewer_id=current_user.id,
            stage="accuracy",
            action="approve",
            comment=review_data.get("comment"),
            before_json=before_json,
            after_json=after_json if corrections else None,
            created_at=datetime.utcnow()
        )
        db.add(review)
        
        # Log status change
        old_status = invoice.status
        invoice.status = "PENDING_COMPLIANCE"
        invoice.updated_at = datetime.utcnow()
        
        status_log = InvoiceStatusLog(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            old_status=old_status,
            new_status=invoice.status,
            actor=f"user:{current_user.id}",
            created_at=datetime.utcnow()
        )
        db.add(status_log)
        
        db.commit()
        
        logger.info("accuracy_approved",
                   invoice_id=invoice_id,
                   reviewer_id=str(current_user.id),
                   had_corrections=bool(corrections))
        
        return {
            "status": "success",
            "invoice_id": invoice_id,
            "new_status": invoice.status,
            "message": "Invoice approved for compliance review"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("approve_accuracy_failed", invoice_id=invoice_id, error=str(e))
        db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to approve invoice: {str(e)}"
        )


@router.post("/{invoice_id}/accuracy/return")
async def return_to_extraction(
    invoice_id: str,
    reason: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Return invoice to extraction stage for reprocessing.
    
    Creates audit log with reason and sets status back to EXTRACTED.
    """
    from app.db.models import Invoice, InvoiceReview, InvoiceStatusLog
    
    try:
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Invoice not found"
            )
        
        # Create review record
        review = InvoiceReview(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            reviewer_id=current_user.id,
            stage="accuracy",
            action="correct",
            comment=reason.get("reason", "Returned for reprocessing"),
            created_at=datetime.utcnow()
        )
        db.add(review)
        
        # Log status change
        old_status = invoice.status
        invoice.status = "EXTRACTED"  # Return to extraction
        invoice.updated_at = datetime.utcnow()
        
        status_log = InvoiceStatusLog(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            old_status=old_status,
            new_status=invoice.status,
            actor=f"user:{current_user.id}",
            created_at=datetime.utcnow()
        )
        db.add(status_log)
        
        db.commit()
        
        logger.info("invoice_returned_to_extraction",
                   invoice_id=invoice_id,
                   reviewer_id=str(current_user.id))
        
        return {
            "status": "success",
            "invoice_id": invoice_id,
            "new_status": invoice.status,
            "message": "Invoice returned to extraction"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("return_to_extraction_failed", invoice_id=invoice_id, error=str(e))
        db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to return invoice: {str(e)}"
        )


@router.post("/{invoice_id}/compliance/approve")
async def approve_compliance(
    invoice_id: str,
    review_data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Approve invoice at compliance review stage.
    
    Creates audit log, transitions to APPROVED status,
    and creates export record for downstream systems.
    """
    from app.db.models import Invoice, InvoiceReview, InvoiceStatusLog, Export
    
    try:
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Invoice not found"
            )
        
        if invoice.status != "PENDING_COMPLIANCE":
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail=f"Invoice must be in PENDING_COMPLIANCE status, current: {invoice.status}"
            )
        
        # Create review record
        review = InvoiceReview(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            reviewer_id=current_user.id,
            stage="compliance",
            action="approve",
            comment=review_data.get("comment"),
            created_at=datetime.utcnow()
        )
        db.add(review)
        
        # Log status change
        old_status = invoice.status
        invoice.status = "APPROVED"
        invoice.updated_at = datetime.utcnow()
        
        status_log = InvoiceStatusLog(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            old_status=old_status,
            new_status=invoice.status,
            actor=f"user:{current_user.id}",
            created_at=datetime.utcnow()
        )
        db.add(status_log)
        
        # Create export record for approved invoice
        export_payload = {
            "invoice_id": str(invoice.id),
            "vendor_name": invoice.vendor_name,
            "invoice_number": invoice.invoice_number,
            "invoice_date": invoice.invoice_date.isoformat() if invoice.invoice_date else None,
            "total": float(invoice.total) if invoice.total else None,
            "currency": invoice.currency,
            "approved_by": str(current_user.id),
            "approved_at": datetime.utcnow().isoformat()
        }
        
        export = Export(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            payload=export_payload,
            sent_at=None  # Will be set when actually sent to ERP
        )
        db.add(export)
        
        db.commit()
        
        # Trigger Completion Crew (Async)
        try:
            import threading
            from app.crew.crew import InvoiceCompletionCrew
            
            def run_completion_crew(inv_id):
                crew = InvoiceCompletionCrew(inv_id)
                crew.kickoff()
                
            threading.Thread(
                target=run_completion_crew,
                args=(str(invoice.id),),
                daemon=True
            ).start()
            logger.info("crewai_completion_started", invoice_id=str(invoice.id))
        except Exception as e:
            logger.error("failed_to_start_completion_crew", error=str(e), invoice_id=str(invoice.id))

        
        logger.info("compliance_approved",
                   invoice_id=invoice_id,
                   reviewer_id=str(current_user.id))
        
        return {
            "status": "success",
            "invoice_id": invoice_id,
            "new_status": invoice.status,
            "message": "Invoice approved and queued for export"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("approve_compliance_failed", invoice_id=invoice_id, error=str(e))
        db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to approve invoice: {str(e)}"
        )


@router.post("/{invoice_id}/compliance/reject")
async def reject_compliance(
    invoice_id: str,
    review_data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Reject invoice at compliance review stage.
    
    Creates audit log with rejection reason and sets status to REJECTED.
    """
    from app.db.models import Invoice, InvoiceReview, InvoiceStatusLog
    
    try:
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Invoice not found"
            )
        
        if invoice.status != "PENDING_COMPLIANCE":
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail=f"Invoice must be in PENDING_COMPLIANCE status, current: {invoice.status}"
            )
        
        # Create review record with rejection reason
        review = InvoiceReview(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            reviewer_id=current_user.id,
            stage="compliance",
            action="reject",
            comment=review_data.get("reason", "Rejected"),
            created_at=datetime.utcnow()
        )
        db.add(review)
        
        # Log status change
        old_status = invoice.status
        invoice.status = "REJECTED"
        invoice.updated_at = datetime.utcnow()
        
        status_log = InvoiceStatusLog(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            old_status=old_status,
            new_status=invoice.status,
            actor=f"user:{current_user.id}",
            created_at=datetime.utcnow()
        )
        db.add(status_log)
        
        db.commit()
        
        logger.info("compliance_rejected",
                   invoice_id=invoice_id,
                   reviewer_id=str(current_user.id),
                   reason=review_data.get("reason"))
        
        return {
            "status": "success",
            "invoice_id": invoice_id,
            "new_status": invoice.status,
            "message": "Invoice rejected"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("reject_compliance_failed", invoice_id=invoice_id, error=str(e))
        db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reject invoice: {str(e)}"
        )


@router.post("/{invoice_id}/compliance/escalate")
async def escalate_invoice(
    invoice_id: str,
    review_data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Escalate invoice to senior review.
    
    Creates audit log with escalation reason and sets status to PENDING_SENIOR_REVIEW.
    Used when compliance reviewer needs senior decision.
    """
    from app.db.models import Invoice, InvoiceReview, InvoiceStatusLog
    
    try:
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Invoice not found"
            )
        
        if invoice.status != "PENDING_COMPLIANCE":
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail=f"Invoice must be in PENDING_COMPLIANCE status, current: {invoice.status}"
            )
        
        # Create review record with escalation reason
        review = InvoiceReview(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            reviewer_id=current_user.id,
            stage="compliance",
            action="escalate",
            comment=review_data.get("reason", "Escalated to senior review"),
            created_at=datetime.utcnow()
        )
        db.add(review)
        
        # Log status change
        old_status = invoice.status
        invoice.status = "PENDING_SENIOR_REVIEW"
        invoice.updated_at = datetime.utcnow()
        
        status_log = InvoiceStatusLog(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            old_status=old_status,
            new_status=invoice.status,
            actor=f"user:{current_user.id}",
            created_at=datetime.utcnow()
        )
        db.add(status_log)
        
        db.commit()
        
        logger.info("invoice_escalated",
                   invoice_id=invoice_id,
                   reviewer_id=str(current_user.id),
                   reason=review_data.get("reason"))
        
        return {
            "status": "success",
            "invoice_id": invoice_id,
            "new_status": invoice.status,
            "message": "Invoice escalated to senior review"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("escalate_invoice_failed", invoice_id=invoice_id, error=str(e))
        db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to escalate invoice: {str(e)}"
        )


@router.post("/{invoice_id}/senior/approve")
async def senior_approve(
    invoice_id: str,
    review_data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Senior approval for escalated invoice.
    
    Creates audit log and transitions to APPROVED status.
    Creates export record for downstream processing.
    """
    from app.db.models import Invoice, InvoiceReview, InvoiceStatusLog, Export
    
    try:
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Invoice not found"
            )
        
        if invoice.status != "PENDING_SENIOR_REVIEW":
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail=f"Invoice must be in PENDING_SENIOR_REVIEW status, current: {invoice.status}"
            )
        
        # Create review record
        review = InvoiceReview(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            reviewer_id=current_user.id,
            stage="senior",
            action="approve",
            comment=review_data.get("comment"),
            created_at=datetime.utcnow()
        )
        db.add(review)
        
        # Log status change
        old_status = invoice.status
        invoice.status = "APPROVED"
        invoice.updated_at = datetime.utcnow()
        
        status_log = InvoiceStatusLog(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            old_status=old_status,
            new_status=invoice.status,
            actor=f"user:{current_user.id}",
            created_at=datetime.utcnow()
        )
        db.add(status_log)
        
        # Create export record
        export_payload = {
            "invoice_id": str(invoice.id),
            "vendor_name": invoice.vendor_name,
            "invoice_number": invoice.invoice_number,
            "total": float(invoice.total) if invoice.total else None,
            "approved_by_senior": str(current_user.id),
            "approved_at": datetime.utcnow().isoformat()
        }
        
        export = Export(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            payload=export_payload,
            sent_at=None
        )
        db.add(export)
        
        db.commit()
        
        logger.info("senior_approved",
                   invoice_id=invoice_id,
                   reviewer_id=str(current_user.id))
        
        return {
            "status": "success",
            "invoice_id": invoice_id,
            "new_status": invoice.status,
            "message": "Invoice approved by senior and queued for export"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("senior_approve_failed", invoice_id=invoice_id, error=str(e))
        db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to approve invoice: {str(e)}"
        )


@router.post("/{invoice_id}/senior/reject")
async def senior_reject(
    invoice_id: str,
    review_data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Senior rejection for escalated invoice.
    
    Creates audit log with rejection reason and sets status to REJECTED.
    """
    from app.db.models import Invoice, InvoiceReview, InvoiceStatusLog
    
    try:
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Invoice not found"
            )
        
        if invoice.status != "PENDING_SENIOR_REVIEW":
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail=f"Invoice must be in PENDING_SENIOR_REVIEW status, current: {invoice.status}"
            )
        
        # Create review record with rejection reason
        review = InvoiceReview(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            reviewer_id=current_user.id,
            stage="senior",
            action="reject",
            comment=review_data.get("reason", "Rejected by senior reviewer"),
            created_at=datetime.utcnow()
        )
        db.add(review)
        
        # Log status change
        old_status = invoice.status
        invoice.status = "REJECTED"
        invoice.updated_at = datetime.utcnow()
        
        status_log = InvoiceStatusLog(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            old_status=old_status,
            new_status=invoice.status,
            actor=f"user:{current_user.id}",
            created_at=datetime.utcnow()
        )
        db.add(status_log)
        
        db.commit()
        
        logger.info("senior_rejected",
                   invoice_id=invoice_id,
                   reviewer_id=str(current_user.id),
                   reason=review_data.get("reason"))
        
        return {
            "status": "success",
            "invoice_id": invoice_id,
            "new_status": invoice.status,
            "message": "Invoice rejected by senior reviewer"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("senior_reject_failed", invoice_id=invoice_id, error=str(e))
        db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reject invoice: {str(e)}"
        )


@router.post("/{invoice_id}/save-corrections")
async def save_corrections(
    invoice_id: str,
    corrections_data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Save field corrections without changing invoice status.
    
    This endpoint allows accuracy reviewers to save corrections iteratively
    while keeping the invoice in PENDING_ACCURACY status. Creates an audit
    record with before/after JSON for tracking changes.
    
    Request body:
    {
        "corrections": {"vendor_name": "New Name", "total": 5000},
        "comment": "Optional comment"
    }
    """
    from app.db.models import Invoice, InvoiceReview
    
    try:
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Invoice not found"
            )
        
        # Capture before state
        before_json = {
            "vendor_name": invoice.vendor_name,
            "invoice_number": invoice.invoice_number,
            "invoice_date": invoice.invoice_date.isoformat() if invoice.invoice_date else None,
            "due_date": invoice.due_date.isoformat() if invoice.due_date else None,
            "currency": invoice.currency,
            "subtotal": float(invoice.subtotal) if invoice.subtotal else None,
            "tax": float(invoice.tax) if invoice.tax else None,
            "total": float(invoice.total) if invoice.total else None,
            "purchase_order": invoice.purchase_order,
            "payment_terms": invoice.payment_terms
        }
        
        # Apply corrections
        corrections = corrections_data.get("corrections", {})
        corrections_count = 0
        
        for field, value in corrections.items():
            if hasattr(invoice, field):
                # Special handling for line_items - can't directly assign dicts to SQLAlchemy relationship
                if field == 'line_items' and isinstance(value, list):
                    from app.db.models import InvoiceLineItem
                    
                    # Delete existing line items
                    for item in invoice.line_items:
                        db.delete(item)
                    
                    # Flush to complete the deletion before creating new items
                    db.flush()
                    
                    # Create new line items from the list of dicts
                    for item_data in value:
                        new_item = InvoiceLineItem(
                            id=uuid.uuid4(),
                            invoice_id=invoice.id,
                            description=item_data.get('description'),
                            quantity=item_data.get('quantity'),
                            unit_price=item_data.get('unit_price'),
                            amount=item_data.get('amount')
                        )
                        db.add(new_item)
                    
                    # Flush again to ensure new items are persisted
                    db.flush()
                    # Refresh invoice to get updated relationship
                    db.refresh(invoice)
                    
                    corrections_count += len(value)
                
                # Handle date fields specially - parse string to date
                elif field in ['invoice_date', 'due_date'] and isinstance(value, str):
                    from dateutil import parser as date_parser
                    try:
                        value = date_parser.parse(value).date()
                    except Exception:
                        # If parsing fails, keep the original value
                        pass
                    
                    setattr(invoice, field, value)
                    corrections_count += 1
                
                # Normal field update
                else:
                    setattr(invoice, field, value)
                    corrections_count += 1
        
        # Capture after state (after flushing all changes)
        after_json = {
            "vendor_name": invoice.vendor_name,
            "invoice_number": invoice.invoice_number,
            "invoice_date": invoice.invoice_date.isoformat() if invoice.invoice_date else None,
            "due_date": invoice.due_date.isoformat() if invoice.due_date else None,
            "currency": invoice.currency,
            "subtotal": float(invoice.subtotal) if invoice.subtotal else None,
            "tax": float(invoice.tax) if invoice.tax else None,
            "total": float(invoice.total) if invoice.total else None,
            "purchase_order": invoice.purchase_order,
            "payment_terms": invoice.payment_terms,
            "line_items": [
                {
                    "description": item.description,
                    "quantity": float(item.quantity) if item.quantity else None,
                    "unit_price": float(item.unit_price) if item.unit_price else None,
                    "amount": float(item.amount) if item.amount else None
                }
                for item in invoice.line_items
            ]
        }
        
        # Create review record for audit trail
        review = InvoiceReview(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            reviewer_id=current_user.id,
            stage="accuracy",
            action="correct",
            comment=corrections_data.get("comment", f"Saved {corrections_count} correction(s)"),
            before_json=before_json,
            after_json=after_json,
            created_at=datetime.utcnow()
        )
        db.add(review)
        
        # Update timestamp but DON'T change status
        invoice.updated_at = datetime.utcnow()
        
        db.commit()
        
        logger.info("corrections_saved",
                   invoice_id=invoice_id,
                   reviewer_id=str(current_user.id),
                   corrections_count=corrections_count)
        
        return {
            "success": True,
            "invoice_id": invoice_id,
            "corrections_saved": corrections_count,
            "message": f"Saved {corrections_count} correction(s) successfully"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("save_corrections_failed", invoice_id=invoice_id, error=str(e))
        db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save corrections: {str(e)}"
        )


@router.get("/documents/{file_key:path}/url")
async def get_document_url(
    file_key: str,
    db: Session = Depends(get_db)
):
    """
    Get a presigned URL for accessing  a document stored in MinIO.
    
    Returns a temporary URL (1 hour expiration) that can be used
    to view/download the document from the frontend.
    
    The file_key can contain slashes for nested paths (e.g., 'invoices/file.pdf').
    """
    try:
        # Verify file exists in MinIO
        if not minio_client.file_exists(file_key):
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail=f"Document not found: {file_key}"
            )
        
        # Generate presigned URL (1 hour expiration)
        url = minio_client.get_presigned_url(file_key, expiry=3600)
        
        logger.info("document_url_generated",
                   file_key=file_key,
                   expires_in=3600)
        
        return {
            "url": url,
            "expires_in": 3600,
            "file_key": file_key
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("get_document_url_failed", file_key=file_key, error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate document URL: {str(e)}"
        )
