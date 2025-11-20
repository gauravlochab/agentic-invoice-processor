"""
Analytics and statistics router.
Phase 9 - Analytics & Observability
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Dict

from app.api.deps import get_db, require_roles
from app.db.models import InvoiceDocument, Invoice, InvoiceReview, User
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()


@router.get("/stats")
async def get_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "senior"))
):
    """
    Get invoice processing statistics.
    
    Returns counts by status, processing times, and queue depths.
    Requires admin or senior role.
    """
    try:
        # Count by document status
        document_counts = db.query(
            InvoiceDocument.status,
            func.count(InvoiceDocument.id).label('count')
        ).group_by(InvoiceDocument.status).all()
        
        # Count by invoice status
        invoice_counts = db.query(
            Invoice.status,
            func.count(Invoice.id).label('count')
        ).group_by(Invoice.status).all()
        
        # Queue depths (unassigned invoices by status)
        queue_depths = db.query(
            Invoice.status,
            func.count(Invoice.id).label('count')
        ).filter(
            Invoice.assigned_user.is_(None)
        ).group_by(Invoice.status).all()
        
        # Assigned invoices by role
        assigned_by_role = db.query(
            User.role,
            func.count(Invoice.id).label('count')
        ).join(
            Invoice,
            Invoice.assigned_user == User.id
        ).group_by(User.role).all()
        
        # Review counts by stage
        review_counts = db.query(
            InvoiceReview.stage,
            InvoiceReview.action,
            func.count(InvoiceReview.id).label('count')
        ).group_by(
            InvoiceReview.stage,
            InvoiceReview.action
        ).all()
        
        # Total counts
        total_documents = db.query(func.count(InvoiceDocument.id)).scalar()
        total_invoices = db.query(func.count(Invoice.id)).scalar()
        total_approved = db.query(func.count(Invoice.id)).filter(
            Invoice.status == 'APPROVED'
        ).scalar()
        total_rejected = db.query(func.count(Invoice.id)).filter(
            Invoice.status == 'REJECTED'
        ).scalar()
        
        return {
            "document_statuses": {
                status: count for status, count in document_counts
            },
            "invoice_statuses": {
                status: count for status, count in invoice_counts
            },
            "queue_depths": {
                status: count for status, count in queue_depths
            },
            "assigned_by_role": {
                role: count for role, count in assigned_by_role
            },
            "reviews": [
                {"stage": stage, "action": action, "count": count}
                for stage, action, count in review_counts
            ],
            "totals": {
                "documents": total_documents,
                "invoices": total_invoices,
                "approved": total_approved,
                "rejected": total_rejected,
                "approval_rate": round(total_approved / total_invoices * 100, 2) if total_invoices > 0 else 0
            }
        }
        
    except Exception as e:
        logger.error("stats_query_failed", error=str(e))
        raise


@router.get("/health/detailed")
async def get_detailed_health(
    db: Session = Depends(get_db)
):
    """
    Get detailed health check with system status.
    
    Returns database connectivity, queue depths, and processing status.
    """
    try:
        # Test DB connection
        db.execute("SELECT 1")
        db_status = "healthy"
        
        # Get queue depths
        pending_accuracy = db.query(func.count(Invoice.id)).filter(
            Invoice.status == 'PENDING_ACCURACY',
            Invoice.assigned_user.is_(None)
        ).scalar()
        
        pending_compliance = db.query(func.count(Invoice.id)).filter(
            Invoice.status == 'PENDING_COMPLIANCE',
            Invoice.assigned_user.is_(None)
        ).scalar()
        
        escalated = db.query(func.count(Invoice.id)).filter(
            Invoice.status == 'ESCALATED',
            Invoice.assigned_user.is_(None)
        ).scalar()
        
        return {
            "status": "healthy",
            "database": db_status,
            "queues": {
                "accuracy_review": pending_accuracy,
                "compliance_review": pending_compliance,
                "senior_review": escalated
            },
            "service": "invoice-agent-api",
            "version": "0.1.0"
        }
        
    except Exception as e:
        logger.error("detailed_health_check_failed", error=str(e))
        return {
            "status": "unhealthy",
            "database": "error",
            "error": str(e)
        }
