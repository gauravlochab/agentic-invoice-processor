"""
MinIO/S3 client for file storage.
"""
import io
from typing import BinaryIO
from minio import Minio
from minio.error import S3Error

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class MinIOClient:
    """MinIO client wrapper for file operations."""

    def __init__(self):
        """Initialize MinIO client with settings (lazy connection)."""
        # Parse endpoint to remove http:// or https://
        endpoint = settings.s3_endpoint.replace("http://", "").replace("https://", "")
        secure = settings.s3_endpoint.startswith("https://")
        
        self.client = Minio(
            endpoint,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            secure=secure
        )
        self.bucket = settings.s3_bucket
        self._initialized = False

    def _ensure_bucket(self):
        """Ensure the bucket exists, create if it doesn't."""
        try:
            if not self.client.bucket_exists(self.bucket):
                self.client.make_bucket(self.bucket)
                logger.info("created_minio_bucket", bucket=self.bucket)
        except S3Error as e:
            logger.error("minio_bucket_error", error=str(e), bucket=self.bucket)
            raise

    def upload_file(self, file_data: BinaryIO, object_name: str, content_type: str) -> str:
        """
        Upload a file to MinIO.
        
        Args:
            file_data: Binary file data
            object_name: Name/key for the object in MinIO
            content_type: MIME type of the file
            
        Returns:
            The object key/name
            
        Raises:
            S3Error: If upload fails
        """
        try:
            # Get file size
            file_data.seek(0, 2)  # Seek to end
            file_size = file_data.tell()
            file_data.seek(0)  # Reset to beginning
            
            self.client.put_object(
                self.bucket,
                object_name,
                file_data,
                length=file_size,
                content_type=content_type
            )
            logger.info(
                "uploaded_to_minio",
                object_name=object_name,
                size=file_size,
                content_type=content_type
            )
            return object_name
        except S3Error as e:
            logger.error("minio_upload_error", error=str(e), object_name=object_name)
            raise

    def download_file(self, object_name: str) -> bytes:
        """
        Download a file from MinIO.
        
        Args:
            object_name: Name/key of the object in MinIO
            
        Returns:
            File content as bytes
            
        Raises:
            S3Error: If download fails
        """
        try:
            response = self.client.get_object(self.bucket, object_name)
            data = response.read()
            response.close()
            response.release_conn()
            logger.info("downloaded_from_minio", object_name=object_name, size=len(data))
            return data
        except S3Error as e:
            logger.error("minio_download_error", error=str(e), object_name=object_name)
            raise

    def delete_file(self, object_name: str):
        """
        Delete a file from MinIO.
        
        Args:
            object_name: Name/key of the object to delete
            
        Raises:
            S3Error: If deletion fails
        """
        try:
            self.client.remove_object(self.bucket, object_name)
            logger.info("deleted_from_minio", object_name=object_name)
        except S3Error as e:
            logger.error("minio_delete_error", error=str(e), object_name=object_name)
            raise

    def file_exists(self, object_name: str) -> bool:
        """
        Check if a file exists in MinIO.
        
        Args:
            object_name: Name/key of the object
            
        Returns:
            True if file exists, False otherwise
        """
        try:
            self.client.stat_object(self.bucket, object_name)
            return True
        except S3Error:
            return False

    def get_presigned_url(self, object_name: str, expiry: int = 3600) -> str:
        """
        Generate a presigned URL for accessing an object.
        
        Args:
            object_name: Name/key of the object
            expiry: URL expiration time in seconds (default: 1 hour)
            
        Returns:
            Presigned URL string
            
        Raises:
            S3Error: If URL generation fails
        """
        try:
            from datetime import timedelta
            url = self.client.presigned_get_object(
                self.bucket,
                object_name,
                expires=timedelta(seconds=expiry)
            )
            logger.info(
                "generated_presigned_url",
                object_name=object_name,
                expiry=expiry
            )
            return url
        except S3Error as e:
            logger.error(
                "presigned_url_error",
                error=str(e),
                object_name=object_name
            )
            raise


# Singleton instance
minio_client = MinIOClient()
