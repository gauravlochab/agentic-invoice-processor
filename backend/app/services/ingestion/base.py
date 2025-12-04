"""
Abstract base class for email fetchers.
Provides a common interface for Gmail, Outlook, and other email providers.
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class EmailProvider(str, Enum):
    """Supported email provider types."""
    GMAIL = "gmail"
    OUTLOOK = "outlook"


class EmailIngestionStatus(str, Enum):
    """Status values for email ingestion processing."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"  # No valid attachments


@dataclass
class EmailAttachment:
    """Represents an email attachment."""
    filename: str
    content_type: str
    content_bytes: bytes
    size: int
    
    @property
    def is_valid_invoice_type(self) -> bool:
        """Check if attachment is a valid invoice file type (PDF or image)."""
        valid_types = [
            'application/pdf',
            'image/png',
            'image/jpeg',
            'image/jpg',
            'image/tiff',
            'image/bmp',
        ]
        # Also check by extension if content_type is generic
        valid_extensions = ['.pdf', '.png', '.jpg', '.jpeg', '.tiff', '.bmp']
        
        if self.content_type.lower() in valid_types:
            return True
        
        # Check extension as fallback
        lower_filename = self.filename.lower()
        for ext in valid_extensions:
            if lower_filename.endswith(ext):
                return True
        
        return False


@dataclass
class EmailMessage:
    """Represents an email message with metadata and attachments."""
    message_id: str  # Unique ID from email provider
    provider: EmailProvider
    sender: str
    subject: str
    received_date: datetime
    attachments: List[EmailAttachment] = field(default_factory=list)
    raw_headers: Dict[str, str] = field(default_factory=dict)
    
    @property
    def has_valid_attachments(self) -> bool:
        """Check if email has at least one valid invoice attachment."""
        return any(att.is_valid_invoice_type for att in self.attachments)
    
    @property
    def valid_attachments(self) -> List[EmailAttachment]:
        """Get only valid invoice attachments."""
        return [att for att in self.attachments if att.is_valid_invoice_type]


@dataclass
class EmailSyncStatus:
    """Status of email sync operation."""
    provider: EmailProvider
    is_connected: bool
    last_sync_time: Optional[datetime]
    last_sync_status: str
    emails_processed_today: int
    pending_emails: int
    is_running: bool
    error_message: Optional[str] = None


class BaseEmailFetcher(ABC):
    """
    Abstract base class for email fetchers.
    
    Provides a common interface for fetching invoices from different
    email providers (Gmail, Outlook, etc.).
    """
    
    @abstractmethod
    def connect(self) -> bool:
        """
        Establish connection to email server.
        
        Returns:
            bool: True if connection successful, False otherwise
        """
        pass
    
    @abstractmethod
    def disconnect(self) -> None:
        """Close connection to email server."""
        pass
    
    @abstractmethod
    def fetch_invoice_emails(
        self, 
        since_date: Optional[datetime] = None,
        limit: Optional[int] = None
    ) -> List[EmailMessage]:
        """
        Fetch emails matching invoice criteria.
        
        Args:
            since_date: Only fetch emails received after this date
            limit: Maximum number of emails to fetch
            
        Returns:
            List of EmailMessage objects with attachments
        """
        pass
    
    @abstractmethod
    def mark_as_processed(self, message_id: str) -> bool:
        """
        Mark email as processed (apply label/move to folder).
        
        Args:
            message_id: The provider's unique message ID
            
        Returns:
            bool: True if marking successful, False otherwise
        """
        pass
    
    @abstractmethod
    def get_provider_name(self) -> EmailProvider:
        """Return the provider type."""
        pass
    
    @property
    @abstractmethod
    def is_connected(self) -> bool:
        """Check if currently connected to email server."""
        pass
    
    def __enter__(self):
        """Context manager entry - connect to server."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - disconnect from server."""
        self.disconnect()
        return False  # Don't suppress exceptions
