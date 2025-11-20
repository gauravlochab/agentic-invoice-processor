"""
Unit tests for extraction service.
"""
import pytest
from decimal import Decimal
from unittest.mock import patch, MagicMock
from pydantic import ValidationError

from app.services.extraction.schema import InvoiceExtract, LineItem
from app.services.extraction.extractor import InvoiceExtractor


class TestInvoiceExtractSchema:
    """Test invoice extraction Pydantic schema."""

    def test_valid_invoice_extract(self):
        """Test creating valid InvoiceExtract."""
        data = {
            "vendor_name": "Acme Corp",
            "invoice_number": "INV-001",
            "invoice_date": "2024-01-15",
            "currency": "USD",
            "total": 100.00,
            "line_items": [
                {"description": "Service", "amount": 100.00}
            ]
        }
        invoice = InvoiceExtract(**data)
        assert invoice.vendor_name == "Acme Corp"
        assert invoice.total == 100.00
        assert len(invoice.line_items) == 1

    def test_invalid_date_format(self):
        """Test that invalid date format raises validation error."""
        data = {
            "vendor_name": "Acme Corp",
            "invoice_number": "INV-001",
            "invoice_date": "01/15/2024",  # Invalid format
            "currency": "USD",
            "total": 100.00,
            "line_items": [{"description": "Item", "amount": 100.00}]
        }
        with pytest.raises(ValidationError):
            InvoiceExtract(**data)

    def test_missing_required_fields(self):
        """Test that missing required fields raise validation error."""
        data = {
            "vendor_name": "Acme Corp"
            # Missing other required fields
        }
        with pytest.raises(ValidationError):
            InvoiceExtract(**data)


class TestTotalsValidation:
    """Test invoice totals validation."""

    def test_validate_totals_correct(self):
        """Test validation passes when totals match."""
        data = {
            "vendor_name": "Acme Corp",
            "invoice_number": "INV-001",
            "invoice_date": "2024-01-15",
            "currency": "USD",
            "subtotal": Decimal("100.00"),
            "tax": Decimal("10.00"),
            "total": Decimal("110.00"),
            "line_items": [
                {"description": "Item 1", "amount": Decimal("60.00")},
                {"description": "Item 2", "amount": Decimal("40.00")}
            ]
        }
        invoice = InvoiceExtract(**data)
        errors = invoice.validate_totals()
        assert len(errors) == 0

    def test_validate_totals_subtotal_mismatch(self):
        """Test validation catches subtotal mismatch."""
        data = {
            "vendor_name": "Acme Corp",
            "invoice_number": "INV-001",
            "invoice_date": "2024-01-15",
            "currency": "USD",
            "subtotal": Decimal("100.00"),
            "tax": Decimal("10.00"),
            "total": Decimal("110.00"),
            "line_items": [
                {"description": "Item 1", "amount": Decimal("50.00")},  # Only 50, not 100
                {"description": "Item 2", "amount": Decimal("30.00")}   # Total 80, not 100
            ]
        }
        invoice = InvoiceExtract(**data)
        errors = invoice.validate_totals()
        assert len(errors) > 0
        assert "Subtotal mismatch" in errors[0]

    def test_validate_totals_total_mismatch(self):
        """Test validation catches total mismatch."""
        data = {
            "vendor_name": "Acme Corp",
            "invoice_number": "INV-001",
            "invoice_date": "2024-01-15",
            "currency": "USD",
            "subtotal": Decimal("100.00"),
            "tax": Decimal("10.00"),
            "total": Decimal("120.00"),  # Should be 110
            "line_items": [
                {"description": "Item", "amount": Decimal("100.00")}
            ]
        }
        invoice = InvoiceExtract(**data)
        errors = invoice.validate_totals()
        assert len(errors) > 0
        assert "Total mismatch" in errors[0]

    def test_validate_totals_no_line_items(self):
        """Test validation with no line items returns no errors."""
        data = {
            "vendor_name": "Acme Corp",
            "invoice_number": "INV-001",
            "invoice_date": "2024-01-15",
            "currency": "USD",
            "total": Decimal("100.00"),
            "line_items": []
        }
        invoice = InvoiceExtract(**data)
        errors = invoice.validate_totals()
        assert len(errors) == 0


class TestInvoiceExtractor:
    """Test invoice extractor functionality."""

    def test_extract_json_from_response_plain_json(self):
        """Test extracting plain JSON from response."""
        extractor = InvoiceExtractor()
        response = '{"vendor_name": "Test Corp", "total": 100}'
        result = extractor._extract_json_from_response(response)
        assert result["vendor_name"] == "Test Corp"
        assert result["total"] == 100

    def test_extract_json_from_markdown(self):
        """Test extracting JSON from markdown code block."""
        extractor = InvoiceExtractor()
        response = '```json\n{"vendor_name": "Test", "total": 50}\n```'
        result = extractor._extract_json_from_response(response)
        assert result["vendor_name"] == "Test"

    def test_extract_json_with_prose(self):
        """Test extracting JSON when mixed with prose."""
        extractor = InvoiceExtractor()
        response = 'Here is the extracted data: {"vendor_name": "Test"} as requested.'
        result = extractor._extract_json_from_response(response)
        assert "vendor_name" in result

    def test_compute_confidence_all_required_fields(self):
        """Test confidence computation with all required fields."""
        extractor = InvoiceExtractor()
        data = {
            "vendor_name": "Acme",
            "invoice_number": "INV-001",
            "invoice_date": "2024-01-15",
            "currency": "USD",
            "total": 100.00,
            "line_items": [{"description": "Item", "amount": 100.00}]
        }
        confidence = extractor.compute_confidence(data)
        assert confidence > 0.5  # Should have decent confidence

    def test_compute_confidence_with_optional_fields(self):
        """Test confidence increases with optional fields."""
        extractor = InvoiceExtractor()
        data_minimal = {
            "vendor_name": "Acme",
            "invoice_number": "INV-001",
            "invoice_date": "2024-01-15",
            "currency": "USD",
            "total": 100.00,
            "line_items": []
        }
        data_complete = {
            **data_minimal,
            "vendor_address": "123 Main St",
            "subtotal": 90.00,
            "tax": 10.00,
            "due_date": "2024-02-15",
            "purchase_order": "PO-001",
            "payment_terms": "Net 30",
            "line_items": [{"description": "Item", "amount": 90.00}]
        }
        
        conf_minimal = extractor.compute_confidence(data_minimal)
        conf_complete = extractor.compute_confidence(data_complete)
        
        assert conf_complete > conf_minimal

    def test_compute_confidence_with_math_check(self):
        """Test confidence includes math consistency check."""
        extractor = InvoiceExtractor()
        data_correct = {
            "vendor_name": "Acme",
            "invoice_number": "INV-001",
            "invoice_date": "2024-01-15",
            "currency": "USD",
            "subtotal": 100.00,
            "tax": 10.00,
            "total": 110.00,
            "line_items": [{"description": "Item", "amount": 100.00}]
        }
        data_wrong = {
            **data_correct,
            "total": 150.00  # Wrong total
        }
        
        conf_correct = extractor.compute_confidence(data_correct)
        conf_wrong = extractor.compute_confidence(data_wrong)
        
        assert conf_correct > conf_wrong
