"""
Unit tests for contract matching service.
"""
import pytest
from unittest.mock import patch, MagicMock

from app.services.contracts.match import ContractMatcher


class TestFuzzyVendorMatch:
    """Test fuzzy vendor name matching."""

    def test_exact_match(self):
        """Test exact vendor name match."""
        matcher = ContractMatcher()
        assert matcher.fuzzy_vendor_match("Acme Corporation", "Acme Corporation") is True

    def test_case_insensitive_match(self):
        """Test case-insensitive matching."""
        matcher = ContractMatcher()
        assert matcher.fuzzy_vendor_match("ACME CORP", "acme corp") is True

    def test_similar_names(self):
        """Test similar vendor names match."""
        matcher = ContractMatcher()
        # "Acme Corporation" vs "Acme Corp" should match
        assert matcher.fuzzy_vendor_match("Acme Corporation", "Acme Corp", threshold=0.7) is True

    def test_different_names(self):
        """Test different vendor names don't match."""
        matcher = ContractMatcher()
        assert matcher.fuzzy_vendor_match("Acme Corporation", "XYZ Industries") is False

    def test_empty_names(self):
        """Test empty vendor names return False."""
        matcher = ContractMatcher()
        assert matcher.fuzzy_vendor_match("", "Acme") is False
        assert matcher.fuzzy_vendor_match("Acme", "") is False

    def test_token_based_matching(self):
        """Test token-based matching for reordered words."""
        matcher = ContractMatcher()
        # "ABC Company Inc" vs "Company ABC Inc" should have high similarity
        assert matcher.fuzzy_vendor_match("ABC Company Inc", "Company ABC Inc", threshold=0.6) is True


class TestCurrencyCheck:
    """Test currency matching."""

    def test_currency_match_exact(self):
        """Test exact currency match."""
        matcher = ContractMatcher()
        assert matcher.check_currency_match("USD", "USD") is True

    def test_currency_match_case_insensitive(self):
        """Test case-insensitive currency match."""
        matcher = ContractMatcher()
        assert matcher.check_currency_match("usd", "USD") is True
        assert matcher.check_currency_match("EUR", "eur") is True

    def test_currency_mismatch(self):
        """Test currency mismatch."""
        matcher = ContractMatcher()
        assert matcher.check_currency_match("USD", "EUR") is False

    def test_currency_empty(self):
        """Test empty currency returns False."""
        matcher = ContractMatcher()
        assert matcher.check_currency_match("", "USD") is False
        assert matcher.check_currency_match("USD", "") is False


class TestDateValidity:
    """Test date validity checking."""

    def test_date_within_validity(self):
        """Test invoice date within contract period."""
        matcher = ContractMatcher()
        assert matcher.check_date_validity(
            "2024-06-15",
            "2024-01-01",
            "2024-12-31"
        ) is True

    def test_date_before_start(self):
        """Test invoice date before contract start."""
        matcher = ContractMatcher()
        assert matcher.check_date_validity(
            "2023-12-31",
            "2024-01-01",
            "2024-12-31"
        ) is False

    def test_date_after_end(self):
        """Test invoice date after contract end."""
        matcher = ContractMatcher()
        assert matcher.check_date_validity(
            "2025-01-01",
            "2024-01-01",
            "2024-12-31"
        ) is False

    def test_date_on_boundaries(self):
        """Test invoice date on contract boundaries."""
        matcher = ContractMatcher()
        # Start date should be valid
        assert matcher.check_date_validity(
            "2024-01-01",
            "2024-01-01",
            "2024-12-31"
        ) is True
        # End date should be valid
        assert matcher.check_date_validity(
            "2024-12-31",
            "2024-01-01",
            "2024-12-31"
        ) is True

    def test_missing_dates(self):
        """Test missing dates returns True (can't validate)."""
        matcher = ContractMatcher()
        assert matcher.check_date_validity(None, "2024-01-01", "2024-12-31") is True
        assert matcher.check_date_validity("2024-06-15", None, "2024-12-31") is True


class TestContractMatching:
    """Test complete contract matching workflow."""

    def test_match_with_all_checks_passing(self):
        """Test matching when all checks pass."""
        matcher = ContractMatcher()
        
        invoice_data = {
            "vendor_name": "Acme Corporation",
            "currency": "USD",
            "invoice_date": "2024-06-15",
            "total": 1000.00
        }
        
        contract_data = {
            "vendor_name": "Acme Corporation",  # Exact match
            "currency": "USD",
            "start_date": "2024-01-01",
            "end_date": "2024-12-31"
        }
        
        result = matcher.match_invoice_to_contract(
            invoice_data, 
            contract_data,
            use_llm=False  # Disable LLM for unit test
        )
        
        assert result["status"] == "VALIDATED"
        assert result["match_score"] == 1.0  # All checks should pass
        assert len([d for d in result["discrepancies"] if d["severity"] == "high"]) == 0

    def test_match_with_vendor_mismatch(self):
        """Test matching with vendor name mismatch."""
        matcher = ContractMatcher()
        
        invoice_data = {
            "vendor_name": "XYZ Industries",
            "currency": "USD",
            "invoice_date": "2024-06-15"
        }
        
        contract_data = {
            "vendor_name": "Acme Corporation",
            "currency": "USD",
            "start_date": "2024-01-01",
            "end_date": "2024-12-31"
        }
        
        result = matcher.match_invoice_to_contract(
            invoice_data,
            contract_data,
            use_llm=False
        )
        
        assert result["status"] == "VALIDATION_FAILED"
        assert any(d["field"] == "vendor_name" for d in result["discrepancies"])
        assert any(d["severity"] == "high" for d in result["discrepancies"])

    def test_match_with_currency_mismatch(self):
        """Test matching with currency mismatch."""
        matcher = ContractMatcher()
        
        invoice_data = {
            "vendor_name": "Acme Corp",
            "currency": "EUR",
            "invoice_date": "2024-06-15"
        }
        
        contract_data = {
            "vendor_name": "Acme Corp",
            "currency": "USD",
            "start_date": "2024-01-01",
            "end_date": "2024-12-31"
        }
        
        result = matcher.match_invoice_to_contract(
            invoice_data,
            contract_data,
            use_llm=False
        )
        
        assert result["status"] == "VALIDATION_FAILED"
        assert any(d["field"] == "currency" for d in result["discrepancies"])

    def test_match_with_date_outside_period(self):
        """Test matching with invoice date outside contract period."""
        matcher = ContractMatcher()
        
        invoice_data = {
            "vendor_name": "Acme Corp",
            "currency": "USD",
            "invoice_date": "2025-06-15"  # Outside period
        }
        
        contract_data = {
            "vendor_name": "Acme Corp",
            "currency": "USD",
            "start_date": "2024-01-01",
            "end_date": "2024-12-31"
        }
        
        result = matcher.match_invoice_to_contract(
            invoice_data,
            contract_data,
            use_llm=False
        )
        
        # Date outside period is medium severity, so should still validate
        # unless there are high severity issues
        assert any(d["field"] == "invoice_date" for d in result["discrepancies"])
        assert any(d["severity"] == "medium" for d in result["discrepancies"])
