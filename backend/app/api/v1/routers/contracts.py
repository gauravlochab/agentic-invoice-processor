"""
Contract lookup and upload router.
"""
import hashlib
import uuid
from datetime import datetime, date
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, Query, status as http_status
from sqlalchemy.orm import Session
from typing import List, Optional

from app.api.deps import get_db, get_current_user
from app.db.models import Contract, User
from app.services.storage import minio_client
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()


def compute_sha256(file_data: bytes) -> str:
    """Compute SHA256 hash of file data."""
    return hashlib.sha256(file_data).hexdigest()


@router.post("/upload")
async def upload_contract(
    file: UploadFile = File(...),
    vendor_name: str = Query(..., description="Vendor name"),
    start_date: date = Query(..., description="Contract start date (YYYY-MM-DD)"),
    end_date: date = Query(..., description="Contract end date (YYYY-MM-DD)"),
    currency: str = Query(..., description="Currency code (e.g., USD, EUR)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Upload contract file (PDF).
    
    - Stores file in MinIO
    - Creates contracts table row
    - Accepts metadata: vendor_name, start_date, end_date, currency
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
        
        # Compute SHA256 for deduplication
        file_hash = compute_sha256(file_data)
        
        # Check if contract already exists
        existing_contract = db.query(Contract).filter(
            Contract.vendor_name == vendor_name,
            Contract.start_date == start_date,
            Contract.end_date == end_date
        ).first()
        
        if existing_contract:
            logger.info(
                "duplicate_contract_detected",
                contract_id=str(existing_contract.id),
                vendor_name=vendor_name
            )
            return {
                "contract_id": str(existing_contract.id),
                "message": "Contract already exists"
            }
        
        # Generate unique file key
        safe_vendor_name = vendor_name.replace(' ', '_').replace('/', '_')
        contract_id = uuid.uuid4()
        file_key = f"contracts/{safe_vendor_name}_{contract_id}.pdf"
        
        # Upload to MinIO
        import io
        file_stream = io.BytesIO(file_data)
        minio_client.upload_file(
            file_stream,
            file_key,
            file.content_type or "application/pdf"
        )
        
        # Create contract row
        contract = Contract(
            id=contract_id,
            vendor_name=vendor_name,
            start_date=start_date,
            end_date=end_date,
            currency=currency.upper(),
            file_key=file_key,
            parsed_terms={},  # TODO: Implement contract parsing with LLM
            created_at=datetime.utcnow()
        )
        db.add(contract)
        db.commit()
        db.refresh(contract)
        
        logger.info(
            "contract_uploaded",
            contract_id=str(contract.id),
            vendor_name=vendor_name,
            file_key=file_key,
            size=len(file_data)
        )
        
        return {
            "contract_id": str(contract.id),
            "vendor_name": vendor_name,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "currency": currency,
            "file_key": file_key,
            "message": "Contract uploaded successfully"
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
