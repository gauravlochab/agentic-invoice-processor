"""
Queue assignment with locking using SELECT FOR UPDATE SKIP LOCKED.
"""
from typing import Optional
import uuid
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.db.models import Invoice
from app.core.logging import get_logger

logger = get_logger(__name__)


class QueueAssigner:
    """
    Manage invoice assignment and locking using database row-level locks.
    Uses PostgreSQL's SELECT FOR UPDATE SKIP LOCKED for concurrent safety.
    """
    
    def __init__(self, lock_ttl_seconds: int = 900):
        """
        Initialize queue assigner.
        
        Args:
            lock_ttl_seconds: Lock TTL in seconds (default 15 minutes)
        """
        self.lock_ttl_seconds = lock_ttl_seconds
        logger.info("queue_assigner_initialized", lock_ttl=lock_ttl_seconds)
    
    def get_next(self, db: Session, user_id: uuid.UUID, role: str) -> Optional[uuid.UUID]:
        """
        Get next unassigned invoice for role using SELECT FOR UPDATE SKIP LOCKED.
        
        Args:
            db: Database session
            user_id: User ID to assign to
            role: User role (accuracy, compliance, senior)
            
        Returns:
            Invoice ID if available, None otherwise
        """
        # Map role to invoice status
        role_status_map = {
            "accuracy": "PENDING_ACCURACY",
            "compliance": "PENDING_COMPLIANCE",
            "senior": "ESCALATED"
        }
        
        status = role_status_map.get(role)
        if not status:
            logger.error("invalid_role_for_queue", role=role)
            return None
        
        try:
            # Query for next unassigned invoice with row-level lock
            invoice = db.query(Invoice).filter(
                and_(
                    Invoice.status == status,
                    Invoice.assigned_user.is_(None)
                )
            ).order_by(
                Invoice.created_at
            ).with_for_update(
                skip_locked=True
            ).first()
            
            if not invoice:
                logger.info("no_invoices_available", role=role, status=status)
                return None
            
            # Assign to user
            invoice.assigned_user = user_id
            invoice.updated_at = datetime.utcnow()
            db.commit()
            
            logger.info("invoice_assigned",
                       invoice_id=str(invoice.id),
                       user_id=str(user_id),
                       role=role)
            
            return invoice.id
            
        except Exception as e:
            logger.error("get_next_failed", error=str(e), role=role)
            db.rollback()
            return None
    
    def assign(self, db: Session, invoice_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        """
        Assign specific invoice to user.
        
        Args:
            db: Database session
            invoice_id: Invoice ID to assign
            user_id: User ID to assign to
            
        Returns:
            True if successful, False if already assigned
        """
        try:
            # Lock the invoice row
            invoice = db.query(Invoice).filter(
                Invoice.id == invoice_id
            ).with_for_update(
                skip_locked=True
            ).first()
            
            if not invoice:
                logger.warning("invoice_not_found_for_assign", invoice_id=str(invoice_id))
                return False
            
            # Check if already assigned
            if invoice.assigned_user is not None:
                logger.warning("invoice_already_assigned",
                              invoice_id=str(invoice_id),
                              assigned_to=str(invoice.assigned_user))
                return False
            
            # Assign to user
            invoice.assigned_user = user_id
            invoice.updated_at = datetime.utcnow()
            db.commit()
            
            logger.info("invoice_manually_assigned",
                       invoice_id=str(invoice_id),
                       user_id=str(user_id))
            
            return True
            
        except Exception as e:
            logger.error("assign_failed", error=str(e), invoice_id=str(invoice_id))
            db.rollback()
            return False
    
    def release(self, db: Session, invoice_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        """
        Release invoice assignment.
        
        Verifies user owns the lock before releasing.
        
        Args:
            db: Database session
            invoice_id: Invoice ID to release
            user_id: User ID (must own the lock)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            invoice = db.query(Invoice).filter(
                Invoice.id == invoice_id
            ).with_for_update().first()
            
            if not invoice:
                logger.warning("invoice_not_found_for_release", invoice_id=str(invoice_id))
                return False
            
            # Verify user owns the lock
            if invoice.assigned_user != user_id:
                logger.warning("release_unauthorized",
                              invoice_id=str(invoice_id),
                              assigned_to=str(invoice.assigned_user),
                              requested_by=str(user_id))
                return False
            
            # Release assignment
            invoice.assigned_user = None
            invoice.updated_at = datetime.utcnow()
            db.commit()
            
            logger.info("invoice_released",
                       invoice_id=str(invoice_id),
                       user_id=str(user_id))
            
            return True
            
        except Exception as e:
            logger.error("release_failed", error=str(e), invoice_id=str(invoice_id))
            db.rollback()
            return False
    
    def heartbeat(self, db: Session, invoice_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        """
        Update lock timestamp to keep assignment alive.
        
        Args:
            db: Database session
            invoice_id: Invoice ID
            user_id: User ID (must own the lock)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            invoice = db.query(Invoice).filter(
                and_(
                    Invoice.id == invoice_id,
                    Invoice.assigned_user == user_id
                )
            ).first()
            
            if not invoice:
                return False
            
            invoice.updated_at = datetime.utcnow()
            db.commit()
            
            logger.debug("heartbeat_updated",
                        invoice_id=str(invoice_id),
                        user_id=str(user_id))
            
            return True
            
        except Exception as e:
            logger.error("heartbeat_failed", error=str(e))
            db.rollback()
            return False
    
    def auto_release_expired(self, db: Session) -> int:
        """
        Auto-release invoices with expired locks (TTL exceeded).
        
        Should be called periodically as a background task.
        
        Args:
            db: Database session
            
        Returns:
            Number of invoices released
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(seconds=self.lock_ttl_seconds)
            
            # Find expired assignments
            expired_invoices = db.query(Invoice).filter(
                and_(
                    Invoice.assigned_user.isnot(None),
                    Invoice.updated_at < cutoff_time,
                    Invoice.status.in_([
                        "PENDING_ACCURACY",
                        "PENDING_COMPLIANCE",
                        "ESCALATED"
                    ])
                )
            ).all()
            
            released_count = 0
            for invoice in expired_invoices:
                logger.warning("auto_releasing_expired_lock",
                              invoice_id=str(invoice.id),
                              assigned_to=str(invoice.assigned_user),
                              locked_since=invoice.updated_at)
                
                invoice.assigned_user = None
                invoice.updated_at = datetime.utcnow()
                released_count += 1
            
            db.commit()
            
            if released_count > 0:
                logger.info("auto_released_expired_locks", count=released_count)
            
            return released_count
            
        except Exception as e:
            logger.error("auto_release_failed", error=str(e))
            db.rollback()
            return 0


# Singleton instance
queue_assigner = QueueAssigner()
