"""
Contract matching and discrepancy detection using LLM.
"""
from typing import Dict, List, Optional
from datetime import datetime
import json
import uuid

from langchain_openai import ChatOpenAI

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class ContractMatcher:
    """
    Match invoice against contract using LLM for intelligent comparison.
    """
    
    def __init__(self, model_name: str = None):
        """Initialize with LLM for intelligent matching."""
        self.model_name = model_name or "gpt-4o"
        
        if settings.openai_api_key:
            self.llm = ChatOpenAI(
                model=self.model_name,
                temperature=0.0,
                api_key=settings.openai_api_key
            )
            logger.info("contract_matcher_initialized", model=self.model_name)
        else:
            self.llm = None
            logger.warning("contract_matcher_without_llm")
    
    def match_invoice_to_contract(
        self, 
        invoice_data: Dict, 
        contract_data: Dict,
        use_llm: bool = True,
        previous_invoice_dates: Optional[List[str]] = None
    ) -> Dict:
        """
        Match invoice against contract using LLM for ALL validation.
        
        The LLM handles:
        - Vendor name matching (with intelligent normalization)
        - Currency matching  
        - Date range validation
        - Line item rate comparison
        - Service coverage verification
        - Payment terms validation
        
        Returns:
            {
                "match_score": float (0-1),
                "discrepancies": List[Dict],
                "status": "VALIDATED" | "VALIDATION_FAILED"
            }
        """
        logger.info("matching_invoice_to_contract_via_llm",
                   invoice_vendor=invoice_data.get("vendor_name"),
                   contract_vendor=contract_data.get("vendor_name"))
        
        # Use LLM for comprehensive comparison
        if use_llm and self.llm:
            try:
                discrepancies = self._llm_compare(invoice_data, contract_data)
                
                # Ensure required fields
                for disc in discrepancies:
                    if "id" not in disc:
                        disc["id"] = str(uuid.uuid4())
                    if "category" not in disc:
                        disc["category"] = "other"
                    if "suggested_action" not in disc:
                        disc["suggested_action"] = "escalate"
                    if "auto_resolvable" not in disc:
                        disc["auto_resolvable"] = False
                        
            except Exception as e:
                logger.error("llm_comparison_failed", error=str(e))
                discrepancies = []
        else:
            logger.warning("matching_without_llm")
            discrepancies = []
        
        # Calculate match score
        match_score = self.calculate_weighted_score(discrepancies)
        
        # Determine status
        critical_count = sum(1 for d in discrepancies if d.get("severity") == "critical")
        high_severity_count = sum(1 for d in discrepancies if d.get("severity") == "high")
        
        status = "VALIDATION_FAILED" if (critical_count > 0 or high_severity_count > 0) else "VALIDATED"
        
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
        Use LLM to compare invoice and contract for ALL discrepancies.
        
        Single LLM call handles all validation logic intelligently.
        """
        if not self.llm:
            return []
        
        try:
            # Comprehensive matching prompt
            system_prompt = """You are an expert contract analyst. Compare the invoice against the contract and identify ALL discrepancies.

For each discrepancy, provide JSON with:
- field: which field has the issue
- issue: brief description  
- severity: "critical", "high", "medium", or "low"
- details: detailed explanation
- invoice_value: value from invoice
- contract_value: value from contract

CRITICAL CHECKS:

1. VENDOR MATCHING - Do vendor names match?
   Consider: Mr./Mrs./Dr., Ltd/LLC/Inc/Pvt, abbreviations, word order, typos
   Examples that SHOULD match:
   - "Gaurav" = "Mr. Gaurav"
   - "ABC Corp" = "ABC Corporation Ltd"
   - "Microsoft India" = "Microsoft India Pvt Ltd"

2. CURRENCY - Match currency codes exactly

3. DATES - Is invoice date within contract period?

4. RATES - Do line item rates match contract rates (within 5% tolerance)?

5. SERVICE COVERAGE - Are invoice services covered by contract?

6. PAYMENT TERMS - Do payment terms (Net days) match?

Return ONLY JSON: {"discrepancies": [...]}
If everything matches perfectly, return: {"discrepancies": []}"""

            user_prompt = f"""Invoice Data:
{json.dumps(invoice_data, indent=2)}

Contract Data:  
{json.dumps(contract_data, indent=2)}

Analyze and return discrepancies."""

            # Call LLM
            response = self.llm.invoke([
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ])
            
            response_text = response.content.strip()
            
            # Parse JSON response
            result = self._extract_json_from_response(response_text)
            
            return result.get("discrepancies", [])
            
        except Exception as e:
            logger.error("llm_comparison_error", error=str(e))
            return []
    
    def _extract_json_from_response(self, response_text: str) -> Dict:
        """Extract JSON from LLM response (handles markdown blocks)."""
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
    
    def calculate_weighted_score(self, discrepancies: List[Dict]) -> float:
        """
        Calculate match score with severity weighting.
        
        Weights: Critical=1.0, High=0.25, Medium=0.10, Low=0.05
        """
        if not discrepancies:
            return 1.0
        
        severity_weights = {
            "critical": 1.0,
            "high": 0.25,
            "medium": 0.10,
            "low": 0.05
        }
        
        total_penalty = sum(
            severity_weights.get(d.get("severity", "medium").lower(), 0.10)
            for d in discrepancies
        )
        
        score = max(0.0, 1.0 - total_penalty)
        return round(score, 3)


# Singleton instance
contract_matcher = ContractMatcher()
