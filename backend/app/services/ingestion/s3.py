"""
S3/MinIO fetcher service.
TODO(ai): Implement S3/MinIO integration (Phase 1).
"""
from typing import List, Dict


class S3Fetcher:
    """
    Fetch invoices from S3/MinIO bucket.
    TODO(ai): Implement S3 client and bucket monitoring (Phase 1).
    """
    
    def __init__(self, endpoint: str = None, access_key: str = None, secret_key: str = None, bucket: str = None):
        """
        Initialize S3 fetcher.
        TODO(ai): Setup boto3/MinIO client (Phase 1).
        """
        self.endpoint = endpoint
        self.access_key = access_key
        self.secret_key = secret_key
        self.bucket = bucket
        # TODO(ai): Initialize S3/MinIO client
    
    def fetch_new_invoices(self) -> List[Dict]:
        """
        Fetch new invoice files from S3 bucket.
        TODO(ai): List and download new objects from bucket (Phase 1).
        """
        # Stub implementation
        return []
    
    def mark_as_processed(self, object_key: str):
        """
        Mark object as processed (move to processed prefix or tag).
        TODO(ai): Update object tags/metadata or move (Phase 1).
        """
        pass
    
    def upload_file(self, file_bytes: bytes, filename: str) -> str:
        """
        Upload file to S3 and return object key.
        TODO(ai): Implement file upload to S3 (Phase 1).
        """
        raise NotImplementedError("S3 upload not implemented")
