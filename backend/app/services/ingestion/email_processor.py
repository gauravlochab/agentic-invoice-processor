"""
Email processing orchestrator.
Handles email processing, attachment storage, and workflow triggering.
"""
import hashlib
import logging
import uuid
from typing import List, Optional, Tuple
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import InvoiceDocument, EmailIngestionLog
from app.services.ingestion.base import (
    EmailMessage,
    EmailAttachment,
    EmailProvider,
    EmailIngestionStatus,
)
from app.services.storage.minio_client import minio_client

logger = logging.getLogger(__name__)


class EmailProcessor:
    """
    Orchestrates email processing and invoice creation.
    
    Handles:
    - Duplicate detection (email and attachment level)
    - Attachment storage in MinIO
    - Invoice document creation
    - Audit logging
    """
    
    def __init__(self, db: Session):
        """
        Initialize email processor.
        
        Args:
            db: SQLAlchemy database session
        """
        self.db = db
    
    def process_email(self, email_msg: EmailMessage) -> Tuple[List[uuid.UUID], str]:
        """
        Process a single email and its attachments.
        
        Args:
            email_msg: The email message to process
            
        Returns:
            Tuple of (list of created document IDs, status message)
        """
        document_ids: List[uuid.UUID] = []
        
        # Check if email was already processed
        if self._is_duplicate_email(email_msg.message_id):
            logger.info(f"Skipping duplicate email: {email_msg.message_id}")
            return [], EmailIngestionStatus.SKIPPED
        
        # Create pending log entry
        log_entry = self._create_ingestion_log(
            email_msg,
            EmailIngestionStatus.PROCESSING,
            []
        )
        
        try:
            # Get valid attachments
            valid_attachments = email_msg.valid_attachments
            
            if not valid_attachments:
                # No valid attachments - mark as skipped
                self._update_ingestion_log(
                    log_entry,
                    EmailIngestionStatus.SKIPPED,
                    [],
                    error_message="No valid invoice attachments found"
                )
                logger.info(f"Email has no valid attachments: {email_msg.subject}")
                return [], EmailIngestionStatus.SKIPPED
            
            # Process each valid attachment
            for attachment in valid_attachments:
                try:
                    doc_id = self._process_attachment(
                        attachment,
                        email_msg,
                        log_entry.id
                    )
                    if doc_id:
                        document_ids.append(doc_id)
                except Exception as e:
                    logger.error(f"Error processing attachment {attachment.filename}: {e}")
                    continue
            
            # Update log with results
            if document_ids:
                self._update_ingestion_log(
                    log_entry,
                    EmailIngestionStatus.COMPLETED,
                    document_ids
                )
                logger.info(f"Processed email with {len(document_ids)} documents: {email_msg.subject}")
                return document_ids, EmailIngestionStatus.COMPLETED
            else:
                # All attachments were duplicates or failed
                self._update_ingestion_log(
                    log_entry,
                    EmailIngestionStatus.SKIPPED,
                    [],
                    error_message="All attachments were duplicates or failed to process"
                )
                return [], EmailIngestionStatus.SKIPPED
                
        except Exception as e:
            logger.error(f"Error processing email {email_msg.message_id}: {e}")
            self._update_ingestion_log(
                log_entry,
                EmailIngestionStatus.FAILED,
                document_ids,
                error_message=str(e)
            )
            return document_ids, EmailIngestionStatus.FAILED
    
    def _is_duplicate_email(self, message_id: str) -> bool:
        """
        Check if an email with this message_id was already processed.
        
        Args:
            message_id: The email's Message-ID header
            
        Returns:
            True if already processed
        """
        existing = self.db.query(EmailIngestionLog).filter(
            EmailIngestionLog.message_id == message_id
        ).first()
        return existing is not None
    
    def _is_duplicate_attachment(self, sha256_hash: str) -> bool:
        """
        Check if an attachment with this hash was already processed.
        
        Args:
            sha256_hash: SHA256 hash of the attachment content
            
        Returns:
            True if already processed
        """
        existing = self.db.query(InvoiceDocument).filter(
            InvoiceDocument.sha256 == sha256_hash
        ).first()
        return existing is not None
    
    def _compute_sha256(self, content: bytes) -> str:
        """
        Compute SHA256 hash of content.
        
        Args:
            content: Bytes to hash
            
        Returns:
            Hex-encoded SHA256 hash
        """
        return hashlib.sha256(content).hexdigest()
    
    def _process_attachment(
        self,
        attachment: EmailAttachment,
        email_msg: EmailMessage,
        log_id: uuid.UUID
    ) -> Optional[uuid.UUID]:
        """
        Process a single attachment: store and create document record.
        
        Args:
            attachment: The attachment to process
            email_msg: Parent email message
            log_id: ID of the ingestion log entry
            
        Returns:
            Document ID if created, None if skipped
        """
        # Compute hash for deduplication
        sha256_hash = self._compute_sha256(attachment.content_bytes)
        
        # Check for duplicate
        if self._is_duplicate_attachment(sha256_hash):
            logger.info(f"Skipping duplicate attachment: {attachment.filename}")
            return None
        
        # Generate file key
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        doc_id = uuid.uuid4()
        file_extension = self._get_file_extension(attachment.filename, attachment.content_type)
        file_key = f"email/{email_msg.provider.value}/{timestamp}_{doc_id}{file_extension}"
        
        # Store in MinIO
        try:
            import io
            file_data = io.BytesIO(attachment.content_bytes)
            minio_client.upload_file(
                file_data=file_data,
                object_name=file_key,
                content_type=attachment.content_type,
            )
            logger.debug(f"Stored attachment in MinIO: {file_key}")
        except Exception as e:
            logger.error(f"Failed to store attachment in MinIO: {e}")
            raise
        
        # Create InvoiceDocument record
        try:
            document = InvoiceDocument(
                id=doc_id,
                source=email_msg.provider.value,
                file_key=file_key,
                content_type=attachment.content_type,
                sha256=sha256_hash,
                status="RECEIVED",
                extracted_json={
                    "email_message_id": email_msg.message_id,
                    "email_subject": email_msg.subject,
                    "email_sender": email_msg.sender,
                    "email_received_date": email_msg.received_date.isoformat() if email_msg.received_date else None,
                    "original_filename": attachment.filename,
                    "ingestion_log_id": str(log_id),
                }
            )
            
            self.db.add(document)
            self.db.commit()
            
            logger.info(f"Created document record: {doc_id} for {attachment.filename}")
            
            # Trigger invoice processing workflow (OCR + LLM extraction)
            self._trigger_workflow(str(doc_id))
            
            return doc_id
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to create document record: {e}")
            raise
    
    def _trigger_workflow(self, document_id: str) -> None:
        """
        Trigger the invoice processing workflow in a background thread.
        
        Args:
            document_id: ID of the document to process
        """
        try:
            import threading
            from app.services.workflow.graph import get_workflow
            
            workflow = get_workflow()
            
            # Run workflow in background thread
            threading.Thread(
                target=workflow.start_workflow,
                args=(document_id,),
                daemon=True
            ).start()
            
            logger.info(f"Triggered workflow for document: {document_id}")
            
        except Exception as e:
            logger.error(f"Failed to trigger workflow for {document_id}: {e}")
            # Don't raise - document was still created successfully
    
    def _get_file_extension(self, filename: str, content_type: str) -> str:
        """
        Get file extension from filename or content type.
        
        Args:
            filename: Original filename
            content_type: MIME content type
            
        Returns:
            File extension with dot (e.g., '.pdf')
        """
        # Try to get from filename
        if '.' in filename:
            return '.' + filename.rsplit('.', 1)[-1].lower()
        
        # Fall back to content type mapping
        type_map = {
            'application/pdf': '.pdf',
            'image/png': '.png',
            'image/jpeg': '.jpg',
            'image/jpg': '.jpg',
            'image/tiff': '.tiff',
            'image/bmp': '.bmp',
        }
        
        return type_map.get(content_type.lower(), '.bin')
    
    def _create_ingestion_log(
        self,
        email_msg: EmailMessage,
        status: EmailIngestionStatus,
        document_ids: List[uuid.UUID],
        error_message: Optional[str] = None
    ) -> EmailIngestionLog:
        """
        Create an email ingestion log entry.
        
        Args:
            email_msg: The email message
            status: Processing status
            document_ids: List of created document IDs
            error_message: Optional error message
            
        Returns:
            Created log entry
        """
        log_entry = EmailIngestionLog(
            message_id=email_msg.message_id,
            provider=email_msg.provider.value,
            sender=email_msg.sender,
            subject=email_msg.subject,
            received_date=email_msg.received_date,
            attachment_count=len(email_msg.attachments),
            processed_count=len(document_ids),
            status=status.value,
            error_message=error_message,
            document_ids=[str(doc_id) for doc_id in document_ids],
        )
        
        self.db.add(log_entry)
        self.db.commit()
        
        return log_entry
    
    def _update_ingestion_log(
        self,
        log_entry: EmailIngestionLog,
        status: EmailIngestionStatus,
        document_ids: List[uuid.UUID],
        error_message: Optional[str] = None
    ) -> None:
        """
        Update an existing ingestion log entry.
        
        Args:
            log_entry: The log entry to update
            status: New processing status
            document_ids: List of created document IDs
            error_message: Optional error message
        """
        log_entry.status = status.value
        log_entry.processed_count = len(document_ids)
        log_entry.document_ids = [str(doc_id) for doc_id in document_ids]
        log_entry.error_message = error_message
        log_entry.updated_at = datetime.utcnow()
        
        self.db.commit()
    
    def get_processing_stats(self, provider: Optional[EmailProvider] = None) -> dict:
        """
        Get email processing statistics.
        
        Args:
            provider: Optional filter by provider
            
        Returns:
            Statistics dictionary
        """
        query = self.db.query(EmailIngestionLog)
        
        if provider:
            query = query.filter(EmailIngestionLog.provider == provider.value)
        
        total = query.count()
        completed = query.filter(EmailIngestionLog.status == EmailIngestionStatus.COMPLETED.value).count()
        failed = query.filter(EmailIngestionLog.status == EmailIngestionStatus.FAILED.value).count()
        skipped = query.filter(EmailIngestionLog.status == EmailIngestionStatus.SKIPPED.value).count()
        pending = query.filter(EmailIngestionLog.status == EmailIngestionStatus.PENDING.value).count()
        processing = query.filter(EmailIngestionLog.status == EmailIngestionStatus.PROCESSING.value).count()
        
        # Today's stats
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        today_query = query.filter(EmailIngestionLog.created_at >= today_start)
        today_total = today_query.count()
        today_completed = today_query.filter(
            EmailIngestionLog.status == EmailIngestionStatus.COMPLETED.value
        ).count()
        
        return {
            "total": total,
            "completed": completed,
            "failed": failed,
            "skipped": skipped,
            "pending": pending,
            "processing": processing,
            "today_total": today_total,
            "today_completed": today_completed,
        }
