"""
Unit tests for OCR service.
"""
import pytest
from unittest.mock import patch, MagicMock
from app.services.ocr.ocr import OCRService


class TestOCRService:
    """Test OCR service functionality."""

    def test_normalize_text_whitespace(self):
        """Test text normalization removes excess whitespace."""
        service = OCRService()
        text = "Hello    world\n\n\nThis  is   text"
        normalized = service.normalize_text(text)
        assert "    " not in normalized
        assert normalized == "Hello world This is text"

    def test_normalize_text_hyphenation(self):
        """Test text normalization joins hyphenated words."""
        service = OCRService()
        text = "This is a hyph- enated word"
        normalized = service.normalize_text(text)
        assert "hyphenated" in normalized

    def test_normalize_text_unicode(self):
        """Test text normalization converts unicode quotes and dashes."""
        service = OCRService()
        text = "It\u2019s \u201cquoted\u201d with \u2013 dash"
        normalized = service.normalize_text(text)
        assert "It's" in normalized
        assert '"quoted"' in normalized
        assert " - " in normalized

    def test_normalize_text_empty(self):
        """Test normalization handles empty strings."""
        service = OCRService()
        assert service.normalize_text("") == ""
        assert service.normalize_text(None) == ""

    @patch('app.services.ocr.ocr.PDFLIBS_AVAILABLE', True)
    @patch('app.services.ocr.ocr.pdfplumber')
    def test_extract_from_pdf_with_text(self, mock_pdfplumber):
        """Test PDF text extraction when PDF has selectable text."""
        service = OCRService()
        
        # Mock pdfplumber with enough text to avoid OCR fallback (> 50 chars)
        mock_pdf = MagicMock()
        mock_page = MagicMock()
        long_text = """
        INVOICE #12345
        Date: 2024-01-15
        Vendor: Acme Corporation
        Total: $100.00
        Payment Terms: Net 30
        """
        mock_page.extract_text.return_value = long_text
        mock_pdf.pages = [mock_page]
        mock_pdf.__enter__.return_value = mock_pdf
        mock_pdf.__exit__.return_value = None
        mock_pdfplumber.open.return_value = mock_pdf
        
        pdf_bytes = b"%PDF-1.4 mock pdf content"
        result = service._extract_from_pdf(pdf_bytes)
        
        assert result["method"] == "text_extraction"
        assert result["ocr_confidence"] == 1.0
        assert "Invoice" in result["raw_text"] or "INVOICE" in result["raw_text"]
        assert len(result["page_texts"]) == 1

    def test_extract_text_unsupported_type(self):
        """Test that unsupported content types raise ValueError."""
        service = OCRService()
        
        with pytest.raises(ValueError, match="Unsupported content type"):
            service.extract_text(b"data", "application/unknown")

    def test_ocr_service_initialization(self):
        """Test OCR service initializes with correct parameters."""
        service = OCRService(lang="fra", confidence_threshold=0.8)
        assert service.lang == "fra"
        assert service.confidence_threshold == 0.8


class TestTextNormalization:
    """Test various text normalization scenarios."""

    def test_multiple_line_breaks(self):
        """Test normalization of multiple line breaks."""
        service = OCRService()
        text = "Line 1\n\n\n\nLine 2"
        normalized = service.normalize_text(text)
        assert "\n\n\n" not in normalized

    def test_tabs_and_spaces(self):
        """Test normalization of tabs and spaces."""
        service = OCRService()
        text = "Word1\t\tWord2    Word3"
        normalized = service.normalize_text(text)
        assert "\t" not in normalized
        assert "Word1 Word2 Word3" in normalized

    def test_leading_trailing_whitespace(self):
        """Test removal of leading/trailing whitespace."""
        service = OCRService()
        text = "  \n  Content here  \n  "
        normalized = service.normalize_text(text)
        assert not normalized.startswith(" ")
        assert not normalized.endswith(" ")

    def test_preserves_single_spaces(self):
        """Test that single spaces are preserved."""
        service = OCRService()
        text = "One Two Three"
        normalized = service.normalize_text(text)
        assert normalized == "One Two Three"
