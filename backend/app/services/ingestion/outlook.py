"""
Outlook IMAP fetcher service.
Implements email fetching from Outlook using IMAP protocol with SSL.
"""
import imaplib
import email
from email.header import decode_header
from email.utils import parsedate_to_datetime
import ssl
import logging
from typing import List, Optional
from datetime import datetime

from app.core.config import settings
from app.services.ingestion.base import (
    BaseEmailFetcher,
    EmailProvider,
    EmailMessage,
    EmailAttachment,
)

logger = logging.getLogger(__name__)


class OutlookFetcher(BaseEmailFetcher):
    """
    Outlook IMAP fetcher implementation.
    
    Uses IMAP over SSL to connect to Outlook/Office 365 and fetch emails
    matching invoice criteria.
    """
    
    def __init__(
        self,
        email_address: Optional[str] = None,
        app_password: Optional[str] = None,
        imap_host: Optional[str] = None,
        imap_port: Optional[int] = None,
        processed_folder: Optional[str] = None,
        subject_filter: Optional[str] = None,
    ):
        """
        Initialize Outlook fetcher with credentials.
        
        Args:
            email_address: Outlook email address (defaults to settings)
            app_password: Outlook app password (defaults to settings)
            imap_host: IMAP server host (defaults to outlook.office365.com)
            imap_port: IMAP server port (defaults to 993)
            processed_folder: Folder to move processed emails to
            subject_filter: Keyword to filter emails by subject
        """
        self.email_address = email_address or settings.outlook_email
        self.app_password = app_password or settings.outlook_app_password
        self.imap_host = imap_host or settings.outlook_imap_host
        self.imap_port = imap_port or settings.outlook_imap_port
        self.processed_folder = processed_folder or settings.outlook_processed_folder
        self.subject_filter = subject_filter or settings.email_subject_filter
        
        self._connection: Optional[imaplib.IMAP4_SSL] = None
        self._connected = False
    
    def connect(self) -> bool:
        """
        Establish IMAP SSL connection to Outlook.
        
        Returns:
            bool: True if connection successful, False otherwise
        """
        if not self.email_address or not self.app_password:
            logger.error("Outlook credentials not configured")
            return False
        
        try:
            # Create SSL context
            ssl_context = ssl.create_default_context()
            
            # Connect to Outlook IMAP server
            self._connection = imaplib.IMAP4_SSL(
                self.imap_host,
                self.imap_port,
                ssl_context=ssl_context
            )
            
            # Authenticate
            self._connection.login(self.email_address, self.app_password)
            self._connected = True
            
            logger.info(f"Connected to Outlook IMAP as {self.email_address}")
            
            # Ensure processed folder exists
            self._create_processed_folder()
            
            return True
            
        except imaplib.IMAP4.error as e:
            logger.error(f"IMAP authentication failed: {e}")
            self._connected = False
            return False
        except Exception as e:
            logger.error(f"Failed to connect to Outlook IMAP: {e}")
            self._connected = False
            return False
    
    def disconnect(self) -> None:
        """Close IMAP connection safely."""
        if self._connection:
            try:
                self._connection.close()
                self._connection.logout()
            except Exception as e:
                logger.warning(f"Error during disconnect: {e}")
            finally:
                self._connection = None
                self._connected = False
                logger.info("Disconnected from Outlook IMAP")
    
    @property
    def is_connected(self) -> bool:
        """Check if currently connected to Outlook."""
        return self._connected and self._connection is not None
    
    def get_provider_name(self) -> EmailProvider:
        """Return the provider type."""
        return EmailProvider.OUTLOOK
    
    def _create_processed_folder(self) -> bool:
        """
        Create the processed folder in Outlook if it doesn't exist.
        
        Returns:
            bool: True if folder exists or was created
        """
        if not self._connection:
            return False
        
        try:
            # Try to select the processed folder
            status, _ = self._connection.select(self.processed_folder)
            if status == 'OK':
                # Switch back to INBOX
                self._connection.select('INBOX')
                return True
            
            # Create the folder
            self._connection.create(self.processed_folder)
            logger.info(f"Created folder '{self.processed_folder}'")
            
            # Switch back to INBOX
            self._connection.select('INBOX')
            return True
            
        except Exception as e:
            logger.warning(f"Error checking/creating folder: {e}")
            return False
    
    def fetch_invoice_emails(
        self,
        since_date: Optional[datetime] = None,
        limit: Optional[int] = None
    ) -> List[EmailMessage]:
        """
        Fetch emails matching invoice criteria from Outlook.
        
        Args:
            since_date: Only fetch emails received after this date
            limit: Maximum number of emails to fetch
            
        Returns:
            List of EmailMessage objects with attachments
        """
        if not self.is_connected:
            if not self.connect():
                return []
        
        emails: List[EmailMessage] = []
        limit = limit or settings.email_max_fetch_per_cycle
        
        try:
            # Select INBOX
            status, _ = self._connection.select('INBOX')
            if status != 'OK':
                logger.error("Failed to select INBOX")
                return []
            
            # Build search criteria
            search_criteria = self._build_search_criteria(since_date)
            
            # Search for matching emails
            status, message_ids = self._connection.search(None, search_criteria)
            if status != 'OK':
                logger.error("Failed to search emails")
                return []
            
            # Get list of email IDs
            email_ids = message_ids[0].split()
            
            # Limit the number of emails to process
            if limit and len(email_ids) > limit:
                email_ids = email_ids[-limit:]  # Get most recent
            
            logger.info(f"Found {len(email_ids)} emails matching criteria")
            
            # Fetch each email
            for email_id in email_ids:
                try:
                    email_msg = self._fetch_email(email_id)
                    if email_msg:
                        emails.append(email_msg)
                except Exception as e:
                    logger.error(f"Error fetching email {email_id}: {e}")
                    continue
            
            return emails
            
        except Exception as e:
            logger.error(f"Error fetching invoice emails: {e}")
            return []
    
    def _build_search_criteria(self, since_date: Optional[datetime] = None) -> str:
        """
        Build IMAP search criteria string.
        
        Args:
            since_date: Only include emails after this date
            
        Returns:
            IMAP search criteria string
        """
        criteria_parts = []
        
        # Filter by subject containing our keyword
        if self.subject_filter:
            criteria_parts.append(f'(SUBJECT "{self.subject_filter}")')
        
        # Filter by date if provided
        if since_date:
            # IMAP date format: DD-Mon-YYYY
            date_str = since_date.strftime("%d-%b-%Y")
            criteria_parts.append(f'(SINCE {date_str})')
        
        # Only unread emails (not yet processed)
        criteria_parts.append('(UNSEEN)')
        
        # Combine criteria
        if criteria_parts:
            return ' '.join(criteria_parts)
        return 'ALL'
    
    def _fetch_email(self, email_id: bytes) -> Optional[EmailMessage]:
        """
        Fetch and parse a single email.
        
        Args:
            email_id: The IMAP email ID
            
        Returns:
            EmailMessage object or None if parsing fails
        """
        try:
            # Fetch the email
            status, msg_data = self._connection.fetch(email_id, '(RFC822)')
            if status != 'OK':
                return None
            
            # Parse the email
            raw_email = msg_data[0][1]
            msg = email.message_from_bytes(raw_email)
            
            # Extract message ID
            message_id = msg.get('Message-ID', str(email_id))
            if isinstance(message_id, bytes):
                message_id = message_id.decode('utf-8', errors='replace')
            
            # Extract sender
            sender = self._decode_header(msg.get('From', ''))
            
            # Extract subject
            subject = self._decode_header(msg.get('Subject', ''))
            
            # Extract date
            date_str = msg.get('Date', '')
            try:
                received_date = parsedate_to_datetime(date_str)
            except Exception:
                received_date = datetime.utcnow()
            
            # Extract attachments
            attachments = self._extract_attachments(msg)
            
            # Extract headers for audit
            raw_headers = {
                'From': sender,
                'Subject': subject,
                'Date': date_str,
                'Message-ID': message_id,
                'To': self._decode_header(msg.get('To', '')),
            }
            
            return EmailMessage(
                message_id=message_id,
                provider=EmailProvider.OUTLOOK,
                sender=sender,
                subject=subject,
                received_date=received_date,
                attachments=attachments,
                raw_headers=raw_headers,
            )
            
        except Exception as e:
            logger.error(f"Error parsing email {email_id}: {e}")
            return None
    
    def _decode_header(self, header_value: str) -> str:
        """
        Decode email header value (handles encoded headers).
        
        Args:
            header_value: Raw header value
            
        Returns:
            Decoded string
        """
        if not header_value:
            return ''
        
        try:
            decoded_parts = decode_header(header_value)
            decoded_string = ''
            for part, encoding in decoded_parts:
                if isinstance(part, bytes):
                    decoded_string += part.decode(encoding or 'utf-8', errors='replace')
                else:
                    decoded_string += part
            return decoded_string
        except Exception:
            return str(header_value)
    
    def _extract_attachments(self, msg: email.message.Message) -> List[EmailAttachment]:
        """
        Extract PDF and image attachments from email.
        
        Args:
            msg: Parsed email message
            
        Returns:
            List of EmailAttachment objects
        """
        attachments: List[EmailAttachment] = []
        
        for part in msg.walk():
            # Skip non-attachment parts
            content_disposition = part.get('Content-Disposition', '')
            if not content_disposition or 'attachment' not in content_disposition.lower():
                continue
            
            # Get filename
            filename = part.get_filename()
            if not filename:
                continue
            
            # Decode filename if needed
            filename = self._decode_header(filename)
            
            # Get content type
            content_type = part.get_content_type()
            
            # Get content
            try:
                content_bytes = part.get_payload(decode=True)
                if not content_bytes:
                    continue
                
                attachment = EmailAttachment(
                    filename=filename,
                    content_type=content_type,
                    content_bytes=content_bytes,
                    size=len(content_bytes),
                )
                
                # Only include valid invoice types
                if attachment.is_valid_invoice_type:
                    attachments.append(attachment)
                    logger.debug(f"Extracted attachment: {filename} ({content_type})")
                else:
                    logger.debug(f"Skipping non-invoice attachment: {filename} ({content_type})")
                    
            except Exception as e:
                logger.warning(f"Error extracting attachment {filename}: {e}")
                continue
        
        return attachments
    
    def mark_as_processed(self, message_id: str) -> bool:
        """
        Mark email as processed by moving to processed folder.
        
        Args:
            message_id: The Message-ID header value
            
        Returns:
            bool: True if successful
        """
        if not self.is_connected:
            if not self.connect():
                return False
        
        try:
            # Select INBOX
            self._connection.select('INBOX')
            
            # Search for the email by Message-ID
            search_result = self._connection.search(None, f'(HEADER Message-ID "{message_id}")')
            if search_result[0] != 'OK' or not search_result[1][0]:
                logger.warning(f"Could not find email with Message-ID: {message_id}")
                return False
            
            email_id = search_result[1][0].split()[0]
            
            # Copy to processed folder
            self._connection.copy(email_id, self.processed_folder)
            
            # Mark as read
            self._connection.store(email_id, '+FLAGS', '\\Seen')
            
            # Delete from INBOX (move operation)
            self._connection.store(email_id, '+FLAGS', '\\Deleted')
            self._connection.expunge()
            
            logger.info(f"Marked email as processed: {message_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error marking email as processed: {e}")
            return False


def create_outlook_fetcher() -> Optional[OutlookFetcher]:
    """
    Factory function to create an OutlookFetcher if credentials are configured.
    
    Returns:
        OutlookFetcher instance or None if not configured
    """
    if settings.outlook_email and settings.outlook_app_password:
        return OutlookFetcher()
    logger.warning("Outlook credentials not configured, fetcher not available")
    return None
