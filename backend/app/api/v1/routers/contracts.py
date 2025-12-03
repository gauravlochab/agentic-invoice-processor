"""
Contract lookup, upload, and term management router.
"""
import hashlib
import uuid
from datetime import datetime, date
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, Query, Body, status as http_status
from sqlalchemy.orm import Session
from typing import List, Optional, Dict
from pydantic import BaseModel

from app.api.deps import get_db, get_current_user
from app.db.models import Contract, User, Invoice
from app.services.storage import minio_client
from app.services.contracts.store import contract_store
from app.services.contracts.match import contract_matcher
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()


class ContractTermsUpdate(BaseModel):
    """Schema for updating contract terms."""
    parsed_terms: Dict


def compute_sha256(file_data: bytes) -> str:
    """Compute SHA256 hash of file data."""
    return hashlib.sha256(file_data).hexdigest()


@router.post("/upload")
async def upload_contract(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Upload contract file (PDF) with automatic term extraction.
    
    - Stores file in MinIO
    - Automatically extracts contract terms using LLM (if auto_parse=true)
    - Creates contract record with parsed terms
    - Returns contract with extraction confidence
    """
    try:
        # Read file data
        file_data = await file.read()
        
        # Validate file type
        if not file.content_type or 'pdf' not in file.content_type.lower():
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail="Only PDF files are supported"
            )
        
        # Use contract store to upload and parse (always auto-parse)
        contract_id = contract_store.upload_contract(
            db=db,
            file_bytes=file_data,
            content_type=file.content_type or "application/pdf"
        )
        
        # Fetch created contract
        contract = contract_store.get_contract_by_id(db, contract_id)
        
        # Generate presigned URL
        pdf_url = None
        if contract.file_key:
            try:
                pdf_url = minio_client.get_presigned_url(contract.file_key, expiry=3600)
            except Exception as e:
                logger.warning("failed_to_generate_url", error=str(e))
        
        logger.info(
            "contract_uploaded",
            contract_id=str(contract.id),
            vendor_name=contract.vendor_name,
            confidence=float(contract.extraction_confidence) if contract.extraction_confidence else 0.0
        )
        
        return {
            "contract_id": str(contract.id),
            "vendor_name": contract.vendor_name,
            "start_date": contract.start_date.isoformat() if contract.start_date else None,
            "end_date": contract.end_date.isoformat() if contract.end_date else None,
            "currency": contract.currency,
            "parsed_terms": contract.parsed_terms or {},
            "extraction_confidence": float(contract.extraction_confidence) if contract.extraction_confidence else 0.0,
            "review_status": contract.review_status,
            "pdf_url": pdf_url,
            "message": "Contract uploaded and terms extracted successfully"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("contract_upload_failed", error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Upload failed: {str(e)}"
        )


@router.get("")
async def list_contracts(
    vendor_name: Optional[str] = Query(None, description="Filter by vendor name"),
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    List contracts with optional vendor filter.
    
    Returns list of contracts with metadata.
    """
    try:
        query = db.query(Contract)
        
        # Apply vendor filter if provided
        if vendor_name:
            query = query.filter(Contract.vendor_name.ilike(f"%{vendor_name}%"))
        
        # Get contracts with ordering
        contracts = query.order_by(
            Contract.created_at.desc()
        ).offset(skip).limit(min(limit, 100)).all()
        
        result = []
        for contract in contracts:
            result.append({
                "id": str(contract.id),
                "vendor_name": contract.vendor_name,
                "vendor_id": str(contract.vendor_id) if contract.vendor_id else None,
                "start_date": contract.start_date.isoformat() if contract.start_date else None,
                "end_date": contract.end_date.isoformat() if contract.end_date else None,
                "currency": contract.currency,
                "file_key": contract.file_key,
                "created_at": contract.created_at.isoformat() if contract.created_at else None,
                "is_active": (
                    contract.start_date <= date.today() <= contract.end_date
                ) if contract.start_date and contract.end_date else None
            })
        
        logger.info("contracts_listed", count=len(result), vendor_filter=vendor_name)
        return {"contracts": result, "total": len(result)}
        
    except Exception as e:
        logger.error("list_contracts_failed", error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list contracts: {str(e)}"
        )


@router.get("/{contract_id}")
async def get_contract(
    contract_id: str,
    db: Session = Depends(get_db)
):
    """
    Get contract details including parsed terms.
    
    Returns full contract data with presigned PDF URL.
    """
    try:
        contract = db.query(Contract).filter(Contract.id == contract_id).first()
        
        if not contract:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Contract not found"
            )
        
        # Generate presigned URL for PDF
        pdf_url = None
        if contract.file_key:
            try:
                pdf_url = minio_client.get_presigned_url(contract.file_key, expiry=3600)
            except Exception as e:
                logger.warning("failed_to_generate_contract_url", error=str(e))
        
        response = {
            "id": str(contract.id),
            "vendor_name": contract.vendor_name,
            "vendor_id": str(contract.vendor_id) if contract.vendor_id else None,
            "start_date": contract.start_date.isoformat() if contract.start_date else None,
            "end_date": contract.end_date.isoformat() if contract.end_date else None,
            "currency": contract.currency,
            "file_key": contract.file_key,
            "pdf_url": pdf_url,
            "parsed_terms": contract.parsed_terms or {},
            "extraction_confidence": float(contract.extraction_confidence) if contract.extraction_confidence else 0.0,
            "review_status": contract.review_status,
            "last_reviewed_date": contract.last_reviewed_date.isoformat() if contract.last_reviewed_date else None,
            "created_at": contract.created_at.isoformat() if contract.created_at else None,
            "is_active": (
                contract.start_date <= date.today() <= contract.end_date
            ) if contract.start_date and contract.end_date else None
        }
        
        logger.info("contract_fetched", contract_id=contract_id)
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("get_contract_failed", contract_id=contract_id, error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get contract: {str(e)}"
        )


@router.put("/{contract_id}/terms")
async def update_contract_terms(
    contract_id: str,
    terms_update: ContractTermsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Manually update extracted contract terms.
    
    Allows reviewers to correct or enhance automatically extracted terms.
    Updates review_status to 'reviewed' and sets last_reviewed_date.
    """
    try:
        # Update terms using contract store
        success = contract_store.update_contract_terms(
            db=db,
            contract_id=uuid.UUID(contract_id),
            updated_terms=terms_update.parsed_terms,
            user_id=current_user.id
        )
        
        if not success:
            raise HTTPException(
                status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to update contract terms"
            )
        
        # Fetch updated contract
        contract = contract_store.get_contract_by_id(db, uuid.UUID(contract_id))
        
        logger.info(
            "contract_terms_updated",
            contract_id=contract_id,
            user_id=str(current_user.id)
        )
        
        return {
            "contract_id": str(contract.id),
            "parsed_terms": contract.parsed_terms,
            "review_status": contract.review_status,
            "last_reviewed_date": contract.last_reviewed_date.isoformat() if contract.last_reviewed_date else None,
            "message": "Contract terms updated successfully"
        }
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error("update_terms_failed", contract_id=contract_id, error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update terms: {str(e)}"
        )


@router.post("/{contract_id}/reparse")
async def reparse_contract(
    contract_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Re-run term extraction on existing contract.
    
    Downloads PDF from storage and re-parses with current LLM.
    Useful for:
    - Improving extraction with better prompts
    - Re-extracting after model upgrades
    - Fixing extraction errors
    """
    try:
        # Reparse using contract store
        result = contract_store.reparse_contract(
            db=db,
            contract_id=uuid.UUID(contract_id)
        )
        
        logger.info(
            "contract_reparsed",
            contract_id=contract_id,
            confidence=result["confidence"]
        )
        
        return {
            "contract_id": contract_id,
            "parsed_terms": result["parsed_terms"],
            "confidence": result["confidence"],
            "message": "Contract reparsed successfully"
        }
        
    except ValueError as e:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error("reparse_failed", contract_id=contract_id, error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reparse contract: {str(e)}"
        )


@router.get("/invoices/{invoice_id}/comparison")
async def get_invoice_contract_comparison(
    invoice_id: str,
    db: Session = Depends(get_db)
):
    """
    Get detailed comparison between invoice and its matched contract.
    
    Returns:
    - Invoice data
    - Contract data
    - Categorized discrepancies
    - Match score
    - Side-by-side field comparison
    """
    try:
        # Fetch invoice with line items
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        
        if not invoice:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Invoice not found"
            )
        
        # Fetch contract if matched
        contract = None
        if invoice.contract_id:
            contract = db.query(Contract).filter(Contract.id == invoice.contract_id).first()
        
        if not contract:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="No contract matched to this invoice"
            )
        
        # Prepare invoice data
        invoice_data = {
            "id": str(invoice.id),
            "vendor_name": invoice.vendor_name,
            "invoice_number": invoice.invoice_number,
            "invoice_date": invoice.invoice_date.isoformat() if invoice.invoice_date else None,
            "currency": invoice.currency,
            "total": float(invoice.total) if invoice.total else None,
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
        
        # Prepare contract data
        contract_data = {
            "id": str(contract.id),
            "vendor_name": contract.vendor_name,
            "start_date": contract.start_date.isoformat() if contract.start_date else None,
            "end_date": contract.end_date.isoformat() if contract.end_date else None,
            "currency": contract.currency,
            "parsed_terms": contract.parsed_terms or {}
        }
        
        # Run enhanced matching
        match_result = contract_matcher.match_invoice_to_contract(
            invoice_data=invoice_data,
            contract_data=contract_data,
            use_llm=False  # Use deterministic checks only for UI
        )
        
        # Get previous invoice dates for frequency check
        previous_invoices = db.query(Invoice).filter(
            Invoice.vendor_name == invoice.vendor_name,
            Invoice.invoice_date < invoice.invoice_date,
            Invoice.id != invoice.id
        ).order_by(Invoice.invoice_date.desc()).limit(5).all()
        
        previous_dates = [
            inv.invoice_date.isoformat() 
            for inv in previous_invoices 
            if inv.invoice_date
        ]
        
        # Generate field-by-field matching details
        field_matches = _generate_field_matches(invoice_data, contract_data)
        
        logger.info(
            "invoice_contract_comparison",
            invoice_id=invoice_id,
            contract_id=str(contract.id),
            discrepancies_count=len(match_result["discrepancies"]),
            match_score=match_result["match_score"],
            field_matches_count=len(field_matches)
        )
        
        return {
            "invoice": invoice_data,
            "contract": contract_data,
            "match_score": match_result["match_score"],
            "status": match_result["status"],
            "discrepancies": match_result["discrepancies"],
            "previous_invoice_dates": previous_dates,
            "field_matches": field_matches,
            "matched_count": sum(1 for f in field_matches if f["status"] == "match"),
            "total_count": len(field_matches)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("comparison_failed", invoice_id=invoice_id, error=str(e))
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get comparison: {str(e)}"
        )


def _generate_field_matches(invoice_data: Dict, contract_data: Dict) -> List[Dict]:
    """
    Generate field-by-field match analysis.
    
    Returns list of field match details with scores and status.
    """
    from difflib import SequenceMatcher
    
    def calculate_similarity(val1: any, val2: any) -> float:
        """Calculate similarity score between two values (0-100)."""
        if val1 == val2:
            return 100.0
        if val1 is None or val2 is None:
            return 0.0
        
        # Convert to strings for comparison
        str1 = str(val1).lower().strip()
        str2 = str(val2).lower().strip()
        
        if str1 == str2:
            return 100.0
        
        # Use sequence matcher for fuzzy matching
        ratio = SequenceMatcher(None, str1, str2).ratio()
        return round(ratio * 100, 1)
    
    def get_status(score: float) -> str:
        """Determine match status based on score."""
        if score >= 95:
            return "match"
        elif score >= 70:
            return "partial"
        else:
            return "mismatch"
    
    field_matches = []
    
    # High priority fields
    # Vendor name
    vendor_score = calculate_similarity(
        invoice_data.get("vendor_name"),
        contract_data.get("vendor_name")
    )
    field_matches.append({
        "field": "vendor_name",
        "priority": "high",
        "invoiceValue": invoice_data.get("vendor_name"),
        "contractValue": contract_data.get("vendor_name"),
        "matchScore": vendor_score,
        "status": get_status(vendor_score),
        "notes": "Minor name variation" if vendor_score >= 70 and vendor_score < 95 else None
    })
    
    # Currency
    currency_score = calculate_similarity(
        invoice_data.get("currency"),
        contract_data.get("currency")
    )
    field_matches.append({
        "field": "currency",
        "priority": "high",
        "invoiceValue": invoice_data.get("currency"),
        "contractValue": contract_data.get("currency"),
        "matchScore": currency_score,
        "status": get_status(currency_score)
    })
    
    # Invoice total (compared to contract limits if available)
    invoice_total = invoice_data.get("total")
    contract_terms = contract_data.get("parsed_terms", {})
    max_amount = contract_terms.get("max_monthly_amount") or contract_terms.get("max_annual_amount")
    
    if invoice_total and max_amount:
        # Check if within limits
        total_score = 100.0 if invoice_total <= max_amount else 50.0
        field_matches.append({
            "field": "invoice_total",
            "priority": "high",
            "invoiceValue": invoice_total,
            "contractValue": f"Max: {max_amount}",
            "matchScore": total_score,
            "status": get_status(total_score),
            "notes": "Amount exceeds contract maximum" if total_score < 95 else None
        })
    else:
        field_matches.append({
            "field": "invoice_total",
            "priority": "high",
            "invoiceValue": invoice_total,
            "contractValue": "No limit specified",
            "matchScore": 100.0,
            "status": "match"
        })
    
    # Payment terms
    invoice_terms = invoice_data.get("payment_terms", "")
    contract_terms_obj = contract_terms.get("payment_terms", {})
    contract_net_days = contract_terms_obj.get("net_days") if isinstance(contract_terms_obj, dict) else None
    
    if contract_net_days:
        payment_score = calculate_similarity(invoice_terms, f"Net {contract_net_days}")
        field_matches.append({
            "field": "payment_terms",
            "priority": "high",
            "invoiceValue": invoice_terms or "Not specified",
            "contractValue": f"Net {contract_net_days}",
            "matchScore": payment_score,
            "status": get_status(payment_score)
        })
    
    # Medium priority fields
    # Invoice date (check if within contract period)
    invoice_date_str = invoice_data.get("invoice_date")
    contract_start = contract_data.get("start_date")
    contract_end = contract_data.get("end_date")
    
    if invoice_date_str and contract_start and contract_end:
        from datetime import datetime
        try:
            invoice_date = datetime.fromisoformat(invoice_date_str.replace('Z', '+00:00')).date() if isinstance(invoice_date_str, str) else invoice_date_str
            start_date = datetime.fromisoformat(contract_start.replace('Z', '+00:00')).date() if isinstance(contract_start, str) else contract_start
            end_date = datetime.fromisoformat(contract_end.replace('Z', '+00:00')).date() if isinstance(contract_end, str) else contract_end
            
            date_in_range = start_date <= invoice_date <= end_date
            date_score = 100.0 if date_in_range else 30.0
            
            field_matches.append({
                "field": "invoice_date",
                "priority": "medium",
                "invoiceValue": invoice_date_str,
                "contractValue": f"{contract_start} to {contract_end}",
                "matchScore": date_score,
                "status": get_status(date_score),
                "notes": "Invoice date outside contract period" if not date_in_range else None
            })
        except:
            # If date parsing fails, skip this field
            pass
    
    # Invoice number (just list it, always matches)
    invoice_number = invoice_data.get("invoice_number")
    if invoice_number:
        field_matches.append({
            "field": "invoice_number",
            "priority": "medium",
            "invoiceValue": invoice_number,
            "contractValue": "—",
            "matchScore": 100.0,
            "status": "match"
        })
    
    return field_matches
