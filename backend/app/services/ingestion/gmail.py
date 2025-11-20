"""
Gmail fetcher service.
TODO(ai): Implement Gmail API integration (Phase 1 - stub for MVP).
"""
from typing import List, Dict


class GmailFetcher:
    """
    Fetch invoices from Gmail.
    TODO(ai): Implement Gmail API authentication and fetching (Phase 1).
    """
    
    def __init__(self, credentials_path: str = None):
        """
        Initialize Gmail fetcher.
        TODO(ai): Setup Gmail API client (Phase 1).
        """
        self.credentials_path = credentials_path
        # TODO(ai): Initialize Gmail API client
    
    def fetch_new_invoices(self) -> List[Dict]:
        """
        Fetch new invoice emails with attachments.
        TODO(ai): Query Gmail with filters, download attachments (Phase 1).
        Returns list of {email_id, subject, from, attachments[{filename, content_bytes}]}
        """
        # Stub implementation
        return []
    
    def mark_as_processed(self, email_id: str):
        """
        Mark email as processed (apply label or archive).
        TODO(ai): Apply Gmail label to processed emails (Phase 1).
        """
        pass
