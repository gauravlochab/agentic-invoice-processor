"""
Polling watcher for all ingestion sources.
TODO(ai): Implement polling & enqueue logic (Phase 1).
"""
from typing import List
import hashlib

# TODO(ai): Import fetchers
# TODO(ai): Import Celery tasks
# TODO(ai): Import DB session and models


class IngestionWatcher:
    """
    Polls all configured sources and enqueues new invoices.
    TODO(ai): Implement polling loop with configurable intervals (Phase 1).
    """
    
    def __init__(self):
        """
        Initialize watcher with all fetchers.
        TODO(ai): Initialize Gmail, Outlook, Drive, S3 fetchers from config (Phase 1).
        """
        # TODO(ai): Initialize fetchers based on settings
        pass
    
    def run_poll_cycle(self):
        """
        Run one poll cycle across all sources.
        TODO(ai): Poll each source, dedupe, enqueue OCR tasks (Phase 1).
        """
        # TODO(ai): For each enabled source:
        # 1. Fetch new invoices
        # 2. Compute SHA256
        # 3. Check if already exists in DB
        # 4. If new: store file, create invoice_documents row, enqueue OCR task
        # 5. Mark as processed in source
        pass
    
    def compute_sha256(self, content_bytes: bytes) -> str:
        """
        Compute SHA256 hash for deduplication.
        """
        return hashlib.sha256(content_bytes).hexdigest()
