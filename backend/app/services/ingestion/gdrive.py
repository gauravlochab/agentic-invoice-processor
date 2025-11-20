"""
Google Drive fetcher service.
TODO(ai): Implement Google Drive API integration (Phase 1).
"""
from typing import List, Dict


class GDriveFetcher:
    """
    Fetch invoices from Google Drive.
    TODO(ai): Implement Google Drive API authentication and fetching (Phase 1).
    """
    
    def __init__(self, credentials_path: str = None, folder_id: str = None):
        """
        Initialize Google Drive fetcher.
        TODO(ai): Setup Drive API client (Phase 1).
        """
        self.credentials_path = credentials_path
        self.folder_id = folder_id
        # TODO(ai): Initialize Drive API client
    
    def fetch_new_invoices(self) -> List[Dict]:
        """
        Fetch new invoice files from monitored Drive folder.
        TODO(ai): Query Drive API for new files, download (Phase 1).
        """
        # Stub implementation
        return []
    
    def mark_as_processed(self, file_id: str):
        """
        Mark file as processed (move to processed folder or add property).
        TODO(ai): Update file metadata in Drive (Phase 1).
        """
        pass
