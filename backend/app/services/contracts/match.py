"""
Contract matching and discrepancy detection.
"""
from typing import Dict, List, Optional
from difflib import SequenceMatcher
from datetime import datetime, date
from decimal import Decimal
import json
import uuid
import re

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

from app.services.extraction.prompts import (
    CONTRACT_MATCH_SYSTEM_PROMPT,
    CONTRACT_MATCH_USER_PROMPT
)
from app.services.contracts.schemas import EnhancedDiscrepancy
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
        use_llm: bool = False,
        previous_invoice_dates: Optional[List[str]] = None
    ) -> Dict:
        """
        Match invoice against contract and identify discrepancies.
        
        Performs comprehensive validation including basic checks, line item rates,
        service coverage, payment terms, quantity limits, and billing frequency.
        
        Args:
            invoice_data: Extracted invoice data with line_items
            contract_data: Contract data with parsed_terms
            use_llm: Whether to use LLM for additional comparison (default False)
            previous_invoice_dates: List of previous invoice dates from same vendor
            
        Returns:
            {
                "match_score": float (0-1),
                "discrepancies": List[EnhancedDiscrepancy],
                "status": "VALIDATED" | "VALIDATION_FAILED"
            }
        """
        logger.info("matching_invoice_to_contract",
                   invoice_vendor=invoice_data.get("vendor_name"),
                   contract_vendor=contract_data.get("vendor_name"))
        
        discrepancies = []
        
        # Basic checks (vendor, currency, date)
        vendor_match = self.fuzzy_vendor_match(
            invoice_data.get("vendor_name", ""),
            contract_data.get("vendor_name", "")
        )
        if not vendor_match:
            discrepancies.append({
                "id": str(uuid.uuid4()),
                "category": "vendor",
                "field": "vendor_name",
                "invoice_value": invoice_data.get("vendor_name"),
                "contract_value": contract_data.get("vendor_name"),
                "severity": "high",
                "details": f"Invoice vendor '{invoice_data.get('vendor_name')}' "
                          f"doesn't match contract vendor '{contract_data.get('vendor_name')}'",
                "suggested_action": "escalate",
                "auto_resolvable": False
            })
        
        if not self.check_currency_match(
            invoice_data.get("currency", ""),
            contract_data.get("currency", "")
        ):
            discrepancies.append({
                "id": str(uuid.uuid4()),
                "category": "currency",
                "field": "currency",
                "invoice_value": invoice_data.get("currency"),
                "contract_value": contract_data.get("currency"),
                "severity": "high",
                "details": f"Invoice currency '{invoice_data.get('currency')}' "
                          f"doesn't match contract currency '{contract_data.get('currency')}'",
                "suggested_action": "escalate",
                "auto_resolvable": False
            })
        
        if not self.check_date_validity(
            invoice_data.get("invoice_date"),
            contract_data.get("start_date"),
            contract_data.get("end_date")
        ):
            discrepancies.append({
                "id": str(uuid.uuid4()),
                "category": "date",
                "field": "invoice_date",
                "invoice_value": invoice_data.get("invoice_date"),
                "contract_value": f"{contract_data.get('start_date')} to {contract_data.get('end_date')}",
                "severity": "medium",
                "details": f"Invoice date {invoice_data.get('invoice_date')} is outside "
                          f"contract period {contract_data.get('start_date')} to {contract_data.get('end_date')}",
                "suggested_action": "escalate",
                "auto_resolvable": False
            })
        
        # Enhanced checks using parsed contract terms
        parsed_terms = contract_data.get("parsed_terms", {})
        
        if parsed_terms:
            # Line item rate validation
            contract_rates = parsed_terms.get("service_rates", [])
            invoice_items = invoice_data.get("line_items", [])
            
            if contract_rates and invoice_items:
                rate_discrepancies = self.compare_line_item_rates(
                    invoice_items, 
                    contract_rates
                )
                discrepancies.extend(rate_discrepancies)
            
            # Service coverage check
            covered_services = parsed_terms.get("covered_services", [])
            if covered_services and invoice_items:
                coverage_discrepancies = self.check_service_coverage(
                    invoice_items,
                    covered_services
                )
                discrepancies.extend(coverage_discrepancies)
            
            # Payment terms validation
            contract_payment_terms = parsed_terms.get("payment_terms", {})
            invoice_payment_terms = invoice_data.get("payment_terms")
            if contract_payment_terms and invoice_payment_terms:
                payment_discrepancies = self.validate_payment_terms(
                    invoice_payment_terms,
                    contract_payment_terms
                )
                discrepancies.extend(payment_discrepancies)
            
            # Quantity limits check
            invoice_total = invoice_data.get("total")
            quantity_discrepancies = self.check_quantity_limits(
                invoice_items,
                invoice_total,
                parsed_terms
            )
            discrepancies.extend(quantity_discrepancies)
            
            # Billing frequency check
            if previous_invoice_dates and invoice_data.get("invoice_date"):
                billing_frequency = parsed_terms.get("billing_frequency")
                if billing_frequency:
                    frequency_discrepancy = self.check_billing_frequency(
                        invoice_data.get("invoice_date"),
                        previous_invoice_dates,
                        billing_frequency
                    )
                    if frequency_discrepancy:
                        discrepancies.append(frequency_discrepancy)
        
        # Optional: LLM-based comparison for additional insights
        if use_llm and self.llm:
            try:
                llm_discrepancies = self._llm_compare(invoice_data, contract_data)
                # Merge LLM discrepancies (avoiding duplicates by field)
                existing_fields = {d.get("field") for d in discrepancies}
                for disc in llm_discrepancies:
                    if disc.get("field") not in existing_fields:
                        # Add missing fields for LLM discrepancies
                        if "id" not in disc:
                            disc["id"] = str(uuid.uuid4())
                        if "category" not in disc:
                            disc["category"] = "other"
                        if "suggested_action" not in disc:
                            disc["suggested_action"] = "escalate"
                        if "auto_resolvable" not in disc:
                            disc["auto_resolvable"] = False
                        discrepancies.append(disc)
            except Exception as e:
                logger.error("llm_comparison_failed", error=str(e))
        
        # Calculate weighted match score
        match_score = self.calculate_weighted_score(discrepancies)
        
        # Determine status based on severity
        critical_count = sum(1 for d in discrepancies if d.get("severity") == "critical")
        high_severity_count = sum(1 for d in discrepancies if d.get("severity") == "high")
        
        if critical_count > 0 or high_severity_count > 0:
            status = "VALIDATION_FAILED"
        else:
            status = "VALIDATED"
        
        logger.info("contract_match_completed",
                   match_score=match_score,
                   discrepancies_count=len(discrepancies),
                   critical_count=critical_count,
                   high_count=high_severity_count,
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
    
    def compare_line_item_rates(
        self,
        invoice_items: List[Dict],
        contract_rates: List[Dict],
        tolerance_percent: float = 5.0
    ) -> List[Dict]:
        """
        Compare invoice line item rates against contract service rates.
        
        Args:
            invoice_items: List of invoice line items
            contract_rates: List of contract service rates
            tolerance_percent: Acceptable variance percentage
            
        Returns:
            List of discrepancy dicts
        """
        discrepancies = []
        
        if not contract_rates:
            logger.warning("no_contract_rates", message="No contract rates to compare")
            return discrepancies
        
        for item in invoice_items:
            item_desc = item.get("description", "").lower()
            item_rate = item.get("unit_price")
            
            if not item_rate:
                continue
            
            # Find matching contract rate using fuzzy matching
            best_match = None
            best_score = 0.0
            
            for contract_rate in contract_rates:
                service_name = contract_rate.get("service_name", "").lower()
                # Use fuzzy matching on service descriptions
                score = SequenceMatcher(None, item_desc, service_name).ratio()
                
                if score > best_score and score >= 0.7:  # 70% similarity threshold
                    best_score = score
                    best_match = contract_rate
            
            if best_match:
                contract_rate_value = float(best_match.get("rate", 0))
                item_rate_value = float(item_rate)
                
                # Check if rate is within tolerance
                variance_percent = abs(item_rate_value - contract_rate_value) / contract_rate_value * 100
                
                if variance_percent > tolerance_percent:
                    discrepancies.append({
                        "id": str(uuid.uuid4()),
                        "category": "rate",
                        "field": f"line_item_rate_{item.get('description', 'unknown')}",
                        "invoice_value": str(item_rate_value),
                        "contract_value": str(contract_rate_value),
                        "severity": "high" if variance_percent > 15 else "medium",
                        "details": f"Rate for '{item.get('description')}' is ${item_rate_value} "
                                 f"but contract specifies ${contract_rate_value} "
                                 f"({variance_percent:.1f}% variance)",
                        "suggested_action": "override" if variance_percent < 10 else "escalate",
                        "auto_resolvable": False
                    })
            else:
                # No matching rate found
                discrepancies.append({
                    "id": str(uuid.uuid4()),
                    "category": "rate",
                    "field": f"line_item_rate_{item.get('description', 'unknown')}",
                    "invoice_value": str(item_rate),
                    "contract_value": "Not found",
                    "severity": "medium",
                    "details": f"No matching contract rate found for '{item.get('description')}'",
                    "suggested_action": "escalate",
                    "auto_resolvable": False
                })
        
        return discrepancies
    
    def check_service_coverage(
        self,
        invoice_items: List[Dict],
        covered_services: List[str]
    ) -> List[Dict]:
        """
        Verify all invoice items are covered by contract.
        
        Args:
            invoice_items: List of invoice line items
            covered_services: List of service names covered by contract
            
        Returns:
            List of discrepancy dicts
        """
        discrepancies = []
        
        if not covered_services:
            logger.warning("no_covered_services", message="No covered services defined")
            return discrepancies
        
        for item in invoice_items:
            item_desc = item.get("description", "").lower()
            
            # Check if item matches any covered service
            is_covered = False
            for service in covered_services:
                service_lower = service.lower()
                # Check for substring match or fuzzy match
                if service_lower in item_desc or item_desc in service_lower:
                    is_covered = True
                    break
                
                # Fuzzy match
                if SequenceMatcher(None, item_desc, service_lower).ratio() >= 0.7:
                    is_covered = True
                    break
            
            if not is_covered:
                discrepancies.append({
                    "id": str(uuid.uuid4()),
                    "category": "service_coverage",
                    "field": f"service_coverage_{item.get('description', 'unknown')}",
                    "invoice_value": item.get("description"),
                    "contract_value": "Not covered",
                    "severity": "high",
                    "details": f"Service '{item.get('description')}' is not covered by contract",
                    "suggested_action": "escalate",
                    "auto_resolvable": False
                })
        
        return discrepancies
    
    def validate_payment_terms(
        self,
        invoice_payment_terms: Optional[str],
        contract_payment_terms: Dict
    ) -> List[Dict]:
        """
        Compare invoice payment terms with contract terms.
        
        Args:
            invoice_payment_terms: Payment terms from invoice (e.g., "Net 30")
            contract_payment_terms: Payment terms dict from contract
            
        Returns:
            List of discrepancy dicts
        """
        discrepancies = []
        
        if not invoice_payment_terms or not contract_payment_terms:
            return discrepancies
        
        # Parse net days from invoice
        invoice_net_days = self._parse_net_days(invoice_payment_terms)
        contract_net_days = contract_payment_terms.get("net_days")
        
        if invoice_net_days and contract_net_days:
            if invoice_net_days != contract_net_days:
                discrepancies.append({
                    "id": str(uuid.uuid4()),
                    "category": "payment_terms",
                    "field": "payment_net_days",
                    "invoice_value": str(invoice_net_days),
                    "contract_value": str(contract_net_days),
                    "severity": "medium",
                    "details": f"Invoice payment terms are Net {invoice_net_days} "
                             f"but contract specifies Net {contract_net_days}",
                    "suggested_action": "accept",
                    "auto_resolvable": True
                })
        
        return discrepancies
    
    def _parse_net_days(self, payment_terms: str) -> Optional[int]:
        """Extract net days from payment terms string."""
        if not payment_terms:
            return None
        
        # Match patterns like "Net 30", "NET30", "Net-30"
        match = re.search(r'net[\\s-]*(\d+)', payment_terms, re.IGNORECASE)
        if match:
            return int(match.group(1))
        
        return None
    
    def check_quantity_limits(
        self,
        invoice_items: List[Dict],
        invoice_total: Optional[float],
        contract_terms: Dict
    ) -> List[Dict]:
        """
        Validate quantities and amounts against contract limits.
        
        Args:
            invoice_items: List of invoice line items
            invoice_total: Total invoice amount
            contract_terms: Contract terms dict
            
        Returns:
            List of discrepancy dicts
        """
        discrepancies = []
        
        max_monthly = contract_terms.get("max_monthly_amount")
        max_annual = contract_terms.get("max_annual_amount")
        
        # Check monthly cap
        if max_monthly and invoice_total:
            max_monthly_float = float(max_monthly)
            invoice_total_float = float(invoice_total)
            
            if invoice_total_float > max_monthly_float:
                discrepancies.append({
                    "id": str(uuid.uuid4()),
                    "category": "quantity",
                    "field": "monthly_cap",
                    "invoice_value": str(invoice_total_float),
                    "contract_value": str(max_monthly_float),
                    "severity": "high",
                    "details": f"Invoice total ${invoice_total_float} exceeds "
                             f"monthly cap of ${max_monthly_float}",
                    "suggested_action": "escalate",
                    "auto_resolvable": False
                })
        
        return discrepancies
    
    def check_billing_frequency(
        self,
        invoice_date: str,
        previous_invoice_dates: List[str],
        contract_frequency: str
    ) -> Optional[Dict]:
        """
        Validate billing frequency compliance.
        
        Args:
            invoice_date: Current invoice date
            previous_invoice_dates: List of previous invoice dates
            contract_frequency: Contract billing frequency
            
        Returns:
            Discrepancy dict if frequency violated, None otherwise
        """
        if not previous_invoice_dates or not contract_frequency:
            return None
        
        try:
            current_date = datetime.strptime(invoice_date, "%Y-%m-%d").date()
            previous_dates = [
                datetime.strptime(d, "%Y-%m-%d").date() 
                for d in previous_invoice_dates
            ]
            previous_dates.sort(reverse=True)
            
            if not previous_dates:
                return None
            
            last_invoice_date = previous_dates[0]
            days_since_last = (current_date - last_invoice_date).days
            
            # Define expected intervals
            expected_intervals = {
                "monthly": (25, 35),    # 28-32 days typical
                "quarterly": (85, 95),  # ~90 days
                "annual": (355, 375)    # ~365 days
            }
            
            if contract_frequency.lower() in expected_intervals:
                min_days, max_days = expected_intervals[contract_frequency.lower()]
                
                if days_since_last < min_days:
                    return {
                        "id": str(uuid.uuid4()),
                        "category": "frequency",
                        "field": "billing_frequency",
                        "invoice_value": f"{days_since_last} days",
                        "contract_value": contract_frequency,
                        "severity": "medium",
                        "details": f"Invoice received {days_since_last} days after last invoice, "
                                 f"but contract specifies {contract_frequency} billing",
                        "suggested_action": "accept",
                        "auto_resolvable": True
                    }
        
        except Exception as e:
            logger.warning("frequency_check_error", error=str(e))
        
        return None
    
    def calculate_weighted_score(
        self,
        discrepancies: List[Dict]
    ) -> float:
        """
        Calculate overall match score with category weights.
        
        Severity weights:
        - Critical: 1.0 (full penalty)
        - High: 0.25
        - Medium: 0.10
        - Low: 0.05
        
        Args:
            discrepancies: List of discrepancy dicts
            
        Returns:
            Match score from 0.0 to 1.0
        """
        if not discrepancies:
            return 1.0
        
        severity_weights = {
            "critical": 1.0,
            "high": 0.25,
            "medium": 0.10,
            "low": 0.05
        }
        
        total_penalty = 0.0
        for disc in discrepancies:
            severity = disc.get("severity", "medium").lower()
            weight = severity_weights.get(severity, 0.10)
            total_penalty += weight
        
        # Calculate score (max penalty is 1.0)
        score = max(0.0, 1.0 - total_penalty)
        
        return round(score, 3)
    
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
