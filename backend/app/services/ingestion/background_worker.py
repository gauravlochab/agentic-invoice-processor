"""
Background email polling worker.
Runs as a daemon thread to periodically fetch and process emails from configured providers.
"""
import threading
import logging
import time
from typing import Dict, Optional, List
from datetime import datetime
from contextlib import contextmanager

from app.core.config import settings
from app.db.base import SessionLocal
from app.services.ingestion.base import (
    BaseEmailFetcher,
    EmailProvider,
    EmailSyncStatus,
    EmailIngestionStatus,
)
from app.services.ingestion.gmail import create_gmail_fetcher
from app.services.ingestion.outlook import create_outlook_fetcher
from app.services.ingestion.email_processor import EmailProcessor

logger = logging.getLogger(__name__)


class EmailPollingWorker:
    """
    Background worker for polling email providers.
    
    Runs as a daemon thread that periodically polls configured email
    providers and processes incoming invoice emails.
    """
    
    _instance: Optional['EmailPollingWorker'] = None
    _lock = threading.Lock()
    
    def __new__(cls, *args, **kwargs):
        """Singleton pattern to ensure only one worker instance."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self, interval_seconds: Optional[int] = None):
        """
        Initialize email polling worker.
        
        Args:
            interval_seconds: Polling interval in seconds (defaults to settings)
        """
        # Avoid re-initialization for singleton
        if hasattr(self, '_initialized') and self._initialized:
            return
        
        self.interval = interval_seconds or settings.email_poll_interval_seconds
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._fetchers: Dict[EmailProvider, BaseEmailFetcher] = {}
        self._last_sync: Dict[EmailProvider, datetime] = {}
        self._last_status: Dict[EmailProvider, str] = {}
        self._last_error: Dict[EmailProvider, Optional[str]] = {}
        self._is_running = False
        self._cycle_count = 0
        self._emails_processed: Dict[EmailProvider, int] = {}
        self._initialized = True
        
        logger.info(f"EmailPollingWorker initialized with {self.interval}s interval")
    
    def _init_fetchers(self) -> None:
        """Initialize email fetchers for enabled providers."""
        enabled_providers = [
            p.strip().lower() 
            for p in settings.email_enabled_providers.split(',')
            if p.strip()
        ]
        
        logger.info(f"Initializing fetchers for providers: {enabled_providers}")
        
        for provider_name in enabled_providers:
            try:
                if provider_name == 'gmail':
                    fetcher = create_gmail_fetcher()
                    if fetcher:
                        self._fetchers[EmailProvider.GMAIL] = fetcher
                        self._emails_processed[EmailProvider.GMAIL] = 0
                        logger.info("Gmail fetcher initialized")
                    else:
                        logger.warning("Gmail fetcher not configured (missing credentials)")
                        
                elif provider_name == 'outlook':
                    fetcher = create_outlook_fetcher()
                    if fetcher:
                        self._fetchers[EmailProvider.OUTLOOK] = fetcher
                        self._emails_processed[EmailProvider.OUTLOOK] = 0
                        logger.info("Outlook fetcher initialized")
                    else:
                        logger.warning("Outlook fetcher not configured (missing credentials)")
                    
                else:
                    logger.warning(f"Unknown email provider: {provider_name}")
                    
            except Exception as e:
                logger.error(f"Error initializing {provider_name} fetcher: {e}")
    
    def start(self) -> None:
        """Start the background polling thread."""
        if self._is_running:
            logger.warning("EmailPollingWorker already running")
            return
        
        if not settings.email_polling_enabled:
            logger.info("Email polling is disabled in settings")
            return
        
        # Initialize fetchers
        self._init_fetchers()
        
        if not self._fetchers:
            logger.warning("No email fetchers configured, polling disabled")
            return
        
        # Reset stop event
        self._stop_event.clear()
        
        # Start background thread
        self._thread = threading.Thread(
            target=self._poll_loop,
            name="EmailPollingWorker",
            daemon=True
        )
        self._thread.start()
        self._is_running = True
        
        logger.info(f"EmailPollingWorker started (interval: {self.interval}s)")
    
    def stop(self, timeout: float = 10.0) -> None:
        """
        Stop the background polling thread gracefully.
        
        Args:
            timeout: Maximum time to wait for thread to stop
        """
        if not self._is_running:
            return
        
        logger.info("Stopping EmailPollingWorker...")
        
        # Signal thread to stop
        self._stop_event.set()
        
        # Wait for thread to finish
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)
            if self._thread.is_alive():
                logger.warning("EmailPollingWorker did not stop gracefully")
        
        # Disconnect all fetchers
        for provider, fetcher in self._fetchers.items():
            try:
                fetcher.disconnect()
                logger.debug(f"Disconnected {provider.value} fetcher")
            except Exception as e:
                logger.warning(f"Error disconnecting {provider.value}: {e}")
        
        self._fetchers.clear()
        self._is_running = False
        self._thread = None
        
        logger.info("EmailPollingWorker stopped")
    
    def _poll_loop(self) -> None:
        """Main polling loop - runs in background thread."""
        logger.info("Email polling loop started")
        
        while not self._stop_event.is_set():
            try:
                self._poll_cycle()
                self._cycle_count += 1
            except Exception as e:
                logger.error(f"Error in poll cycle: {e}")
            
            # Wait for next cycle or stop signal
            self._stop_event.wait(timeout=self.interval)
        
        logger.info("Email polling loop ended")
    
    def _poll_cycle(self) -> Dict[str, int]:
        """
        Run one polling cycle across all providers.
        
        Returns:
            Dictionary with counts per provider
        """
        results = {}
        
        for provider, fetcher in self._fetchers.items():
            try:
                count = self._poll_provider(provider, fetcher)
                results[provider.value] = count
                self._emails_processed[provider] = self._emails_processed.get(provider, 0) + count
                
            except Exception as e:
                logger.error(f"Error polling {provider.value}: {e}")
                self._last_status[provider] = "error"
                self._last_error[provider] = str(e)
                results[provider.value] = 0
        
        return results
    
    def _poll_provider(self, provider: EmailProvider, fetcher: BaseEmailFetcher) -> int:
        """
        Poll a single email provider.
        
        Args:
            provider: The email provider type
            fetcher: The fetcher instance
            
        Returns:
            Number of emails processed
        """
        logger.debug(f"Polling {provider.value}...")
        
        try:
            # Fetch emails
            emails = fetcher.fetch_invoice_emails(
                limit=settings.email_max_fetch_per_cycle
            )
            
            if not emails:
                self._last_sync[provider] = datetime.utcnow()
                self._last_status[provider] = "ok"
                self._last_error[provider] = None
                logger.debug(f"No new emails from {provider.value}")
                return 0
            
            logger.info(f"Found {len(emails)} emails from {provider.value}")
            
            # Process emails
            processed_count = 0
            with self._get_db_session() as db:
                processor = EmailProcessor(db)
                
                for email in emails:
                    try:
                        doc_ids, status = processor.process_email(email)
                        
                        if status == EmailIngestionStatus.COMPLETED:
                            # Mark email as processed in provider
                            fetcher.mark_as_processed(email.message_id)
                            processed_count += 1
                            logger.info(f"Processed email: {email.subject[:50]}...")
                            
                        elif status == EmailIngestionStatus.SKIPPED:
                            # Still mark as processed to avoid re-fetching
                            fetcher.mark_as_processed(email.message_id)
                            logger.debug(f"Skipped email: {email.subject[:50]}...")
                            
                    except Exception as e:
                        logger.error(f"Error processing email {email.message_id}: {e}")
            
            self._last_sync[provider] = datetime.utcnow()
            self._last_status[provider] = "ok"
            self._last_error[provider] = None
            
            return processed_count
            
        except Exception as e:
            logger.error(f"Error in poll_provider for {provider.value}: {e}")
            self._last_status[provider] = "error"
            self._last_error[provider] = str(e)
            raise
    
    @contextmanager
    def _get_db_session(self):
        """Get a database session for processing."""
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()
    
    def get_status(self, provider: Optional[EmailProvider] = None) -> List[EmailSyncStatus]:
        """
        Get current sync status for providers.
        
        Args:
            provider: Optional specific provider, or all if None
            
        Returns:
            List of EmailSyncStatus objects
        """
        statuses = []
        
        providers = [provider] if provider else list(self._fetchers.keys())
        
        for p in providers:
            fetcher = self._fetchers.get(p)
            
            # Get today's processed count from database
            emails_today = 0
            try:
                with self._get_db_session() as db:
                    processor = EmailProcessor(db)
                    stats = processor.get_processing_stats(p)
                    emails_today = stats.get('today_completed', 0)
            except Exception:
                pass
            
            status = EmailSyncStatus(
                provider=p,
                is_connected=fetcher.is_connected if fetcher else False,
                last_sync_time=self._last_sync.get(p),
                last_sync_status=self._last_status.get(p, "unknown"),
                emails_processed_today=emails_today,
                pending_emails=0,  # Would need to check provider
                is_running=self._is_running,
                error_message=self._last_error.get(p),
            )
            statuses.append(status)
        
        return statuses
    
    def trigger_sync(self, provider: Optional[EmailProvider] = None) -> Dict[str, int]:
        """
        Manually trigger a sync for specified or all providers.
        
        Args:
            provider: Optional specific provider, or all if None
            
        Returns:
            Dictionary with counts per provider
        """
        if not self._is_running:
            logger.warning("Worker not running, starting temporary sync")
            self._init_fetchers()
        
        results = {}
        
        providers = [provider] if provider else list(self._fetchers.keys())
        
        for p in providers:
            fetcher = self._fetchers.get(p)
            if fetcher:
                try:
                    count = self._poll_provider(p, fetcher)
                    results[p.value] = count
                except Exception as e:
                    logger.error(f"Error in manual sync for {p.value}: {e}")
                    results[p.value] = 0
        
        return results
    
    @property
    def is_running(self) -> bool:
        """Check if worker is running."""
        return self._is_running
    
    @property
    def cycle_count(self) -> int:
        """Get number of completed poll cycles."""
        return self._cycle_count


# Singleton instance getter
def get_email_worker() -> EmailPollingWorker:
    """
    Get the singleton EmailPollingWorker instance.
    
    Returns:
        EmailPollingWorker singleton instance
    """
    return EmailPollingWorker()
