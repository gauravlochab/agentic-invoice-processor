"""
Outlook/MS Graph fetcher service.
TODO(ai): Implement MS Graph API integration (Phase 1).
"""
from typing import List, Dict


class OutlookFetcher:
    """
    Fetch invoices from Outlook via MS Graph.
    TODO(ai): Implement MS Graph authentication and fetching (Phase 1).
    """
    
    def __init__(self, client_id: str = None, client_secret: str = None):
        """
        Initialize Outlook fetcher.
        TODO(ai): Setup MS Graph client (Phase 1).
        """
        self.client_id = client_id
        self.client_secret = client_secret
        # TODO(ai): Initialize MS Graph API client
    
    def fetch_new_invoices(self) -> List[Dict]:
        """
        Fetch new invoice emails with attachments from Outlook.
        TODO(ai): Query MS Graph with filters, download attachments (Phase 1).
        """
        # Stub implementation
        return []
    
    def mark_as_processed(self, message_id: str):
        """
        Mark email as processed.
        TODO(ai): Update message metadata in Outlook (Phase 1).
        """
        pass
