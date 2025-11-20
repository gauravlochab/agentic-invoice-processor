"""
Unit tests for invoice upload functionality.
"""
import io
import uuid
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


class TestInvoiceUpload:
    """Test invoice upload endpoint."""

    @patch('app.api.v1.routers.invoices.minio_client')
    @patch('app.api.v1.routers.invoices.enqueue_ocr')
    def test_upload_invoice_success(self, mock_enqueue_ocr, mock_minio_client):
        """Test successful invoice upload."""
        # Mock MinIO upload
        mock_minio_client.upload_file.return_value = "invoices/test.pdf"
        
        # Mock Celery task
        mock_enqueue_ocr.delay = MagicMock(return_value=None)
        
        # Create test file
        file_content = b"PDF content here"
        files = {
            "file": ("test_invoice.pdf", io.BytesIO(file_content), "application/pdf")
        }
        
        response = client.post("/api/v1/invoices/upload", files=files)
        
        assert response.status_code == 200
        data = response.json()
        assert "document_id" in data
        assert "message" in data
        
        # Verify MinIO was called
        mock_minio_client.upload_file.assert_called_once()
    
    @patch('app.api.v1.routers.invoices.minio_client')
    @patch('app.api.v1.routers.invoices.enqueue_ocr')
    def test_upload_duplicate_file(self, mock_enqueue_ocr, mock_minio_client):
        """Test uploading the same file twice returns existing document."""
        # Mock MinIO
        mock_minio_client.upload_file.return_value = "invoices/test.pdf"
        mock_enqueue_ocr.delay = MagicMock(return_value=None)
        
        # Create test file
        file_content = b"Same PDF content"
        files = {
            "file": ("duplicate.pdf", io.BytesIO(file_content), "application/pdf")
        }
        
        # First upload
        response1 = client.post("/api/v1/invoices/upload", files=files)
        assert response1.status_code == 200
        doc_id_1 = response1.json()["document_id"]
        
        # Second upload with same content (duplicate)
        files2 = {
            "file": ("duplicate2.pdf", io.BytesIO(file_content), "application/pdf")
        }
        response2 = client.post("/api/v1/invoices/upload", files=files2)
        assert response2.status_code == 200
        
        data = response2.json()
        # Should return the same document ID
        assert data["document_id"] == doc_id_1
        assert "duplicate" in data["message"].lower() or "exists" in data["message"].lower()


class TestListInvoices:
    """Test invoice listing endpoint."""
    
    def test_list_invoices_empty(self):
        """Test listing invoices when none exist."""
        response = client.get("/api/v1/invoices")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
    
    def test_list_invoices_with_status_filter(self):
        """Test listing invoices with status filter."""
        response = client.get("/api/v1/invoices?status=RECEIVED")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
    
    def test_list_invoices_with_pagination(self):
        """Test listing invoices with pagination parameters."""
        response = client.get("/api/v1/invoices?skip=0&limit=10")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) <= 10


class TestSHA256Computation:
    """Test SHA256 hash computation for deduplication."""
    
    def test_compute_sha256(self):
        """Test SHA256 hash is computed correctly."""
        from app.api.v1.routers.invoices import compute_sha256
        
        test_data = b"test file content"
        hash1 = compute_sha256(test_data)
        hash2 = compute_sha256(test_data)
        
        # Same content should produce same hash
        assert hash1 == hash2
        assert len(hash1) == 64  # SHA256 produces 64 hex characters
    
    def test_different_content_different_hash(self):
        """Test different content produces different hash."""
        from app.api.v1.routers.invoices import compute_sha256
        
        hash1 = compute_sha256(b"content 1")
        hash2 = compute_sha256(b"content 2")
        
        assert hash1 != hash2
