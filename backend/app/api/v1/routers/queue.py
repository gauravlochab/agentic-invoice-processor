"""
Queue management router (next/assign/release).
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
import uuid

from app.api.deps import get_db, get_current_user
from app.db.models import User
from app.db.schemas import QueueNextResponse, AssignRequest
from app.services.queue.assign import queue_assigner
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()


@router.post("/next", response_model=QueueNextResponse)
async def get_next_invoice(
    role: str = Query(..., description="Role: accuracy, compliance, or senior"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get next unassigned invoice for role.
    
    Uses SELECT FOR UPDATE SKIP LOCKED for concurrent safety.
    Automatically assigns the invoice to the current user.
    
    Query params:
    - role: accuracy, compliance, or senior
    """
    # Verify user has the requested role (or is admin)
    if current_user.role != role and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"User role '{current_user.role}' cannot claim invoices for role '{role}'"
        )
    
    # Get next invoice
    invoice_id = queue_assigner.get_next(db, current_user.id, role)
    
    if not invoice_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No invoices available for role: {role}"
        )
    
    return QueueNextResponse(invoice_id=invoice_id)


@router.post("/assign")
async def assign_invoice(
    request: AssignRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Assign specific invoice to current user.
    
    Returns 409 if invoice is already assigned.
    """
    success = queue_assigner.assign(db, request.invoice_id, current_user.id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Invoice is already assigned or not found"
        )
    
    return {
        "status": "success",
        "invoice_id": str(request.invoice_id),
        "assigned_to": str(current_user.id),
        "message": "Invoice assigned successfully"
    }


@router.post("/release")
async def release_invoice(
    request: AssignRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Release invoice assignment.
    
    Only the user who owns the lock can release it.
    """
    success = queue_assigner.release(db, request.invoice_id, current_user.id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot release invoice (not assigned to you or not found)"
        )
    
    return {
        "status": "success",
        "invoice_id": str(request.invoice_id),
        "message": "Invoice released successfully"
    }


@router.post("/heartbeat")
async def heartbeat(
    request: AssignRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Send heartbeat to keep invoice assignment alive.
    
    Should be called every ~30 seconds by UI to prevent auto-release.
    """
    success = queue_assigner.heartbeat(db, request.invoice_id, current_user.id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found or not assigned to you"
        )
    
    return {
        "status": "success",
        "invoice_id": str(request.invoice_id),
        "message": "Heartbeat received"
    }
