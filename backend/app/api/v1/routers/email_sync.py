"""
Email sync API endpoints.
Provides status monitoring and manual sync triggers for email ingestion.
"""
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.config import settings
from app.db.models import EmailIngestionLog
from app.services.ingestion.base import EmailProvider, EmailSyncStatus
from app.services.ingestion.background_worker import get_email_worker
from app.services.ingestion.email_processor import EmailProcessor

router = APIRouter()


# Pydantic models for API responses
class EmailSyncStatusResponse(BaseModel):
    """Response model for sync status."""
    provider: str
    is_connected: bool
    last_sync_time: Optional[datetime]
    last_sync_status: str
    emails_processed_today: int
    pending_emails: int
    is_running: bool
    error_message: Optional[str] = None

    class Config:
        from_attributes = True


class SyncTriggerResponse(BaseModel):
    """Response model for manual sync trigger."""
    success: bool
    message: str
    results: dict


class IngestionLogResponse(BaseModel):
    """Response model for ingestion log entry."""
    id: str
    message_id: str
    provider: str
    sender: Optional[str]
    subject: Optional[str]
    received_date: Optional[datetime]
    attachment_count: int
    processed_count: int
    status: str
    error_message: Optional[str]
    document_ids: Optional[List[str]]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProcessingStatsResponse(BaseModel):
    """Response model for processing statistics."""
    total: int
    completed: int
    failed: int
    skipped: int
    pending: int
    processing: int
    today_total: int
    today_completed: int


class ProviderConfigResponse(BaseModel):
    """Response model for provider configuration."""
    provider: str
    enabled: bool
    configured: bool
    email: Optional[str] = None


@router.get("/status", response_model=List[EmailSyncStatusResponse])
async def get_sync_status(
    provider: Optional[str] = Query(None, description="Filter by provider (gmail, outlook)")
):
    """
    Get current sync status for email providers.
    
    Returns status information including connection state, last sync time,
    and processing statistics.
    """
    worker = get_email_worker()
    
    # Parse provider if specified
    email_provider = None
    if provider:
        try:
            email_provider = EmailProvider(provider.lower())
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid provider: {provider}. Valid values: gmail, outlook"
            )
    
    statuses = worker.get_status(email_provider)
    
    # Convert to response model
    return [
        EmailSyncStatusResponse(
            provider=s.provider.value,
            is_connected=s.is_connected,
            last_sync_time=s.last_sync_time,
            last_sync_status=s.last_sync_status,
            emails_processed_today=s.emails_processed_today,
            pending_emails=s.pending_emails,
            is_running=s.is_running,
            error_message=s.error_message,
        )
        for s in statuses
    ]


@router.post("/sync", response_model=SyncTriggerResponse)
async def trigger_sync(
    provider: Optional[str] = Query(None, description="Specific provider to sync")
):
    """
    Manually trigger email sync.
    
    Triggers an immediate sync cycle for the specified provider or all
    configured providers if none specified.
    """
    worker = get_email_worker()
    
    # Parse provider if specified
    email_provider = None
    if provider:
        try:
            email_provider = EmailProvider(provider.lower())
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid provider: {provider}. Valid values: gmail, outlook"
            )
    
    try:
        results = worker.trigger_sync(email_provider)
        
        total_processed = sum(results.values())
        
        return SyncTriggerResponse(
            success=True,
            message=f"Sync completed. Processed {total_processed} email(s).",
            results=results
        )
    except Exception as e:
        return SyncTriggerResponse(
            success=False,
            message=f"Sync failed: {str(e)}",
            results={}
        )


@router.get("/logs", response_model=List[IngestionLogResponse])
async def get_ingestion_logs(
    db: Session = Depends(get_db),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    status: Optional[str] = Query(None, description="Filter by status"),
    limit: int = Query(50, ge=1, le=500, description="Maximum logs to return"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
):
    """
    Get email ingestion logs.
    
    Returns a paginated list of ingestion logs with optional filtering
    by provider and status.
    """
    query = db.query(EmailIngestionLog)
    
    if provider:
        query = query.filter(EmailIngestionLog.provider == provider.lower())
    
    if status:
        query = query.filter(EmailIngestionLog.status == status.lower())
    
    # Order by most recent first
    query = query.order_by(EmailIngestionLog.created_at.desc())
    
    # Apply pagination
    logs = query.offset(offset).limit(limit).all()
    
    return [
        IngestionLogResponse(
            id=str(log.id),
            message_id=log.message_id,
            provider=log.provider,
            sender=log.sender,
            subject=log.subject,
            received_date=log.received_date,
            attachment_count=log.attachment_count,
            processed_count=log.processed_count,
            status=log.status,
            error_message=log.error_message,
            document_ids=log.document_ids,
            created_at=log.created_at,
            updated_at=log.updated_at,
        )
        for log in logs
    ]


@router.get("/stats", response_model=ProcessingStatsResponse)
async def get_processing_stats(
    db: Session = Depends(get_db),
    provider: Optional[str] = Query(None, description="Filter by provider"),
):
    """
    Get email processing statistics.
    
    Returns aggregate statistics about email processing including
    total counts, success/failure rates, and today's activity.
    """
    email_provider = None
    if provider:
        try:
            email_provider = EmailProvider(provider.lower())
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid provider: {provider}"
            )
    
    processor = EmailProcessor(db)
    stats = processor.get_processing_stats(email_provider)
    
    return ProcessingStatsResponse(**stats)


@router.get("/providers", response_model=List[ProviderConfigResponse])
async def get_provider_config():
    """
    Get configured email providers.
    
    Returns information about which providers are enabled and configured.
    """
    from app.core.config import settings
    
    enabled = [p.strip().lower() for p in settings.email_enabled_providers.split(',')]
    
    providers = [
        ProviderConfigResponse(
            provider="gmail",
            enabled="gmail" in enabled,
            configured=bool(settings.gmail_email and settings.gmail_app_password),
            email=settings.gmail_email if settings.gmail_email else None,
        ),
        ProviderConfigResponse(
            provider="outlook",
            enabled="outlook" in enabled,
            configured=bool(settings.outlook_email and settings.outlook_app_password),
            email=settings.outlook_email if settings.outlook_email else None,
        ),
    ]
    
    return providers


@router.get("/worker/status")
async def get_worker_status():
    """
    Get background worker status.
    
    Returns information about the email polling worker including
    whether it's running and cycle count.
    """
    worker = get_email_worker()
    
    return {
        "is_running": worker.is_running,
        "cycle_count": worker.cycle_count,
        "polling_enabled": settings.email_polling_enabled if hasattr(settings, 'email_polling_enabled') else True,
    }


@router.post("/worker/start")
async def start_worker():
    """
    Start the email polling worker.
    
    Starts the background worker if it's not already running.
    """
    worker = get_email_worker()
    
    if worker.is_running:
        return {"message": "Worker is already running", "started": False}
    
    worker.start()
    
    return {"message": "Worker started", "started": True}


@router.post("/worker/stop")
async def stop_worker():
    """
    Stop the email polling worker.
    
    Gracefully stops the background worker.
    """
    worker = get_email_worker()
    
    if not worker.is_running:
        return {"message": "Worker is not running", "stopped": False}
    
    worker.stop()
    
    return {"message": "Worker stopped", "stopped": True}
