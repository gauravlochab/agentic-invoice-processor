"""
Contract matching and discrepancy detection.
"""
from typing import Dict, List, Optional
from difflib import SequenceMatcher
from datetime import datetime, date
import json

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

from app.services.extraction.prompts import (
    CONTRACT_MATCH_SYSTEM_PROMPT,
    CONTRACT_MATCH_USER_PROMPT
)
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class ContractMatcher:
    """
    Match invoice against contract and detect discrepancies.
    Combines deterministic checks with LLM-based comparison.
    """
    
    def __init__(self, model_name: str = None):
        """
        Initialize contract matcher with LLM.
        
        Args:
            model_name: OpenAI model name (defaults to settings.llm_model)
        """
        self.model_name = model_name or settings.llm_model
        
        # Initialize LLM for contract comparison
        if settings.openai_api_key:
            self.llm = ChatOpenAI(
                model=self.model_name,
                temperature=0.0,
                api_key=settings.openai_api_key
            )
            
            self.prompt = ChatPromptTemplate.from_messages([
                ("system", CONTRACT_MATCH_SYSTEM_PROMPT),
                ("user", CONTRACT_MATCH_USER_PROMPT)
            ])
        else:
            self.llm = None
            logger.warning("contract_matcher_without_llm", 
                          message="LLM comparison disabled without API key")
    
    def match_invoice_to_contract(
        self, 
        invoice_data: Dict, 
        contract_data: Dict,
        use_llm: bool = True
    ) -> Dict:
        """
        Match invoice against contract and identify discrepancies.
        
        Performs both deterministic checks and LLM-based comparison.
        
        Args:
            invoice_data: Extracted invoice data
            contract_data: Contract data with parsed terms
            use_llm: Whether to use LLM for comparison (default True)
            
        Returns:
            {
                "match_score": float (0-1),
                "discrepancies": List[{field, issue, severity, details}],
                "status": "VALIDATED" | "VALIDATION_FAILED"
            }
        """
        logger.info("matching_invoice_to_contract",
                   invoice_vendor=invoice_data.get("vendor_name"),
                   contract_vendor=contract_data.get("vendor_name"))
        
        discrepancies = []
        
        # Deterministic checks
        vendor_match = self.fuzzy_vendor_match(
            invoice_data.get("vendor_name", ""),
            contract_data.get("vendor_name", "")
        )
        if not vendor_match:
            discrepancies.append({
                "field": "vendor_name",
                "issue": "Vendor name mismatch",
                "severity": "high",
                "details": f"Invoice vendor '{invoice_data.get('vendor_name')}' "
                          f"doesn't match contract vendor '{contract_data.get('vendor_name')}'"
            })
        
        # Currency check
        if not self.check_currency_match(
            invoice_data.get("currency", ""),
            contract_data.get("currency", "")
        ):
            discrepancies.append({
                "field": "currency",
                "issue": "Currency mismatch",
                "severity": "high",
                "details": f"Invoice currency '{invoice_data.get('currency')}' "
                          f"doesn't match contract currency '{contract_data.get('currency')}'"
            })
        
        # Date validity check
        if not self.check_date_validity(
            invoice_data.get("invoice_date"),
            contract_data.get("start_date"),
            contract_data.get("end_date")
        ):
            discrepancies.append({
                "field": "invoice_date",
                "issue": "Invoice date outside contract validity period",
                "severity": "medium",
                "details": f"Invoice date {invoice_data.get('invoice_date')} is outside "
                          f"contract period {contract_data.get('start_date')} to {contract_data.get('end_date')}"
            })
        
        # LLM-based comparison (if enabled and available)
        if use_llm and self.llm:
            try:
                llm_discrepancies = self._llm_compare(invoice_data, contract_data)
                # Merge with deterministic discrepancies (avoiding duplicates)
                existing_fields = {d["field"] for d in discrepancies}
                for disc in llm_discrepancies:
                    if disc["field"] not in existing_fields:
                        discrepancies.append(disc)
            except Exception as e:
                logger.error("llm_comparison_failed", error=str(e))
        
        # Calculate match score
        total_checks = 3  # vendor, currency, date
        passed_checks = sum([
            vendor_match,
            self.check_currency_match(invoice_data.get("currency", ""), contract_data.get("currency", "")),
            self.check_date_validity(invoice_data.get("invoice_date"), 
                                    contract_data.get("start_date"), 
                                    contract_data.get("end_date"))
        ])
        match_score = passed_checks / total_checks if total_checks > 0 else 0.0
        
        # Determine status based on severity
        high_severity_count = sum(1 for d in discrepancies if d["severity"] == "high")
        status = "VALIDATED" if high_severity_count == 0 else "VALIDATION_FAILED"
        
        logger.info("contract_match_completed",
                   match_score=match_score,
                   discrepancies_count=len(discrepancies),
                   status=status)
        
        return {
            "match_score": match_score,
            "discrepancies": discrepancies,
            "status": status
        }
    
    def _llm_compare(self, invoice_data: Dict, contract_data: Dict) -> List[Dict]:
        """
        Use LLM to compare invoice and contract for discrepancies.
        
        Uses Prompt A3 from playbook.
        """
        if not self.llm:
            return []
        
        try:
            # Format prompts
            messages = self.prompt.format_messages(
                invoice_json=json.dumps(invoice_data, indent=2),
                contract_json=json.dumps(contract_data, indent=2)
            )
            
            # Call LLM
            response = self.llm.invoke(messages)
            response_text = response.content.strip()
            
            # Parse JSON response
            result = self._extract_json_from_response(response_text)
            
            return result.get("discrepancies", [])
            
        except Exception as e:
            logger.error("llm_comparison_error", error=str(e))
            return []
    
    def _extract_json_from_response(self, response_text: str) -> Dict:
        """Extract JSON from LLM response."""
        import re
        
        # Try direct parse
        try:
            return json.loads(response_text)
        except json.JSONDecodeError:
            pass
        
        # Try markdown code block
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', response_text, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass
        
        # Find JSON object
        json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
        if json_match:
            return json.loads(json_match.group(0))
        
        raise json.JSONDecodeError("No valid JSON in response", response_text, 0)
    
    def fuzzy_vendor_match(self, vendor1: str, vendor2: str, threshold: float = 0.8) -> bool:
        """
        Fuzzy match vendor names using token set ratio.
        
        Args:
            vendor1: First vendor name
            vendor2: Second vendor name
            threshold: Minimum similarity ratio (0-1)
            
        Returns:
            True if vendors match, False otherwise
        """
        if not vendor1 or not vendor2:
            return False
        
        # Normalize names
        v1 = vendor1.lower().strip()
        v2 = vendor2.lower().strip()
        
        # Exact match
        if v1 == v2:
            return True
        
        # Sequence matcher ratio
        ratio = SequenceMatcher(None, v1, v2).ratio()
        
        # Token-based matching (split and compare tokens)
        tokens1 = set(v1.split())
        tokens2 = set(v2.split())
        
        if tokens1 and tokens2:
            token_ratio = len(tokens1 & tokens2) / len(tokens1 | tokens2)
            # Use max of sequence ratio and token ratio
            ratio = max(ratio, token_ratio)
        
        return ratio >= threshold
    
    def check_currency_match(self, invoice_currency: str, contract_currency: str) -> bool:
        """Check if currencies match."""
        if not invoice_currency or not contract_currency:
            return False
        return invoice_currency.upper() == contract_currency.upper()
    
    def check_date_validity(
        self, 
        invoice_date: Optional[str], 
        contract_start: Optional[str], 
        contract_end: Optional[str]
    ) -> bool:
        """
        Check if invoice date falls within contract validity period.
        
        Args:
            invoice_date: Invoice date as string (YYYY-MM-DD)
            contract_start: Contract start date
            contract_end: Contract end date
            
        Returns:
            True if valid or dates not available, False if outside period
        """
        if not all([invoice_date, contract_start, contract_end]):
            return True  # Can't validate without dates
        
        try:
            # Parse dates
            inv_date = datetime.strptime(invoice_date, "%Y-%m-%d").date()
            start_date = datetime.strptime(contract_start, "%Y-%m-%d").date() if isinstance(contract_start, str) else contract_start
            end_date = datetime.strptime(contract_end, "%Y-%m-%d").date() if isinstance(contract_end, str) else contract_end
            
            return start_date <= inv_date <= end_date
        except (ValueError, AttributeError) as e:
            logger.warning("date_validation_error", error=str(e))
            return True  # Assume valid if parsing fails


# Singleton instance
contract_matcher = ContractMatcher()
