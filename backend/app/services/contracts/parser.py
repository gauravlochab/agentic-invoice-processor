"""
Contract term extraction service using OCR + LLM.
"""
import json
from typing import Dict, List, Optional
from decimal import Decimal

from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from app.core.logging import get_logger
from app.core.config import settings
from app.services.ocr.ocr import ocr_service
from app.services.extraction.prompts import (
    CONTRACT_PARSE_SYSTEM_PROMPT,
    CONTRACT_PARSE_USER_PROMPT
)
from .schemas import ContractTerms, ServiceRate, PaymentTerms, VolumeDiscount

logger = get_logger(__name__)


class ContractParser:
    """
    Extract structured contract terms from PDF documents using OCR + LLM.
    """
    
    def __init__(self, model_name: str = "gpt-4-turbo"):
        """
        Initialize parser with LLM.
        
        Args:
            model_name: OpenAI model to use for extraction
        """
        self.model_name = model_name
        self.llm = ChatOpenAI(
            model=model_name,
            temperature=0,
            api_key=settings.openai_api_key
        )
        logger.info("contract_parser_initialized", model=model_name)
    
    def parse_contract(self, pdf_bytes: bytes, content_type: str) -> Dict:
        """
        Main parsing function.
        
        Args:
            pdf_bytes: Contract PDF file bytes
            content_type: MIME type of the file
            
        Returns:
            {
                "parsed_terms": ContractTerms (as dict),
                "confidence": float,
                "raw_text": str,
                "extraction_method": str
            }
        """
        logger.info("parsing_contract", content_type=content_type, size=len(pdf_bytes))
        
        try:
            # Step 1: Extract text from PDF
            ocr_result = self._extract_text_from_pdf(pdf_bytes, content_type)
            raw_text = ocr_result["raw_text"]
            ocr_confidence = ocr_result["ocr_confidence"]
            
            if not raw_text or len(raw_text.strip()) < 50:
                logger.warning("insufficient_text_extracted", char_count=len(raw_text))
                raise ValueError("Insufficient text extracted from contract")
            
            # Step 2: Use LLM to parse structured terms
            parsed_terms = self._llm_parse_terms(raw_text)
            
            # Step 3: Validate extracted terms
            validation_issues = self._validate_extracted_terms(parsed_terms)
            
            # Step 4: Calculate confidence score
            confidence = self._calculate_confidence(
                parsed_terms, 
                ocr_confidence, 
                validation_issues
            )
            
            logger.info("contract_parsed_successfully", 
                       confidence=confidence,
                       service_rates_count=len(parsed_terms.get("service_rates", [])),
                       covered_services_count=len(parsed_terms.get("covered_services", [])))
            
            return {
                "parsed_terms": parsed_terms,
                "confidence": confidence,
                "raw_text": raw_text,
                "extraction_method": ocr_result["method"]
            }
            
        except Exception as e:
            logger.error("contract_parsing_failed", error=str(e), error_type=type(e).__name__)
            raise
    
    def _extract_text_from_pdf(self, pdf_bytes: bytes, content_type: str) -> Dict:
        """
        Use existing OCR service to extract text from PDF.
        
        Args:
            pdf_bytes: PDF file bytes
            content_type: MIME type
            
        Returns:
            OCR result dict with raw_text, ocr_confidence, method
        """
        try:
            return ocr_service.extract_text(pdf_bytes, content_type)
        except Exception as e:
            logger.error("ocr_extraction_failed", error=str(e))
            raise
    
    def _llm_parse_terms(self, text: str) -> Dict:
        """
        Use LLM to extract structured contract terms from text.
        
        Args:
            text: Raw contract text
            
        Returns:
            Parsed contract terms as dict
        """
        try:
            # Prepare messages
            system_message = SystemMessage(content=CONTRACT_PARSE_SYSTEM_PROMPT)
            user_message = HumanMessage(
                content=CONTRACT_PARSE_USER_PROMPT.format(raw_text=text)
            )
            
            # Call LLM
            logger.info("calling_llm_for_contract_parsing", model=self.model_name)
            response = self.llm.invoke([system_message, user_message])
            response_text = response.content.strip()
            
            # Parse JSON response
            parsed_json = self._extract_json_from_response(response_text)
            
            # Validate against schema
            terms = self._validate_against_schema(parsed_json)
            
            return terms
            
        except Exception as e:
            logger.error("llm_parsing_failed", error=str(e))
            raise
    
    def _extract_json_from_response(self, response_text: str) -> Dict:
        """
        Extract JSON from LLM response (handles markdown code blocks).
        
        Args:
            response_text: Raw LLM response
            
        Returns:
            Parsed JSON dict
        """
        # Remove markdown code blocks if present
        text = response_text.strip()
        if text.startswith("```"):
            # Remove opening ```json or ```
            lines = text.split("\n")
            text = "\n".join(lines[1:-1]) if len(lines) > 2 else text
            text = text.strip()
        
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            logger.error("json_parse_failed", error=str(e), response_preview=text[:200])
            raise ValueError(f"Failed to parse JSON from LLM response: {e}")
    
    def _validate_against_schema(self, parsed_json: Dict) -> Dict:
        """
        Validate parsed JSON against ContractTerms schema.
        
        Args:
            parsed_json: Raw parsed JSON
            
        Returns:
            Validated terms dict (with Decimals converted to floats)
        """
        try:
            # Convert to Pydantic model for validation
            terms = ContractTerms(**parsed_json)
            # Convert back to dict for JSON storage
            terms_dict = terms.model_dump()
            # Convert all Decimal objects to float for JSON serialization
            return self._convert_decimals_to_float(terms_dict)
        except Exception as e:
            logger.error("schema_validation_failed", error=str(e))
            # Try to salvage what we can
            result = self._create_minimal_terms(parsed_json)
            return self._convert_decimals_to_float(result)
    
    def _convert_decimals_to_float(self, data):
        """Recursively convert Decimal objects to float for JSON serialization."""
        if isinstance(data, Decimal):
            return float(data)
        elif isinstance(data, dict):
            return {k: self._convert_decimals_to_float(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self._convert_decimals_to_float(item) for item in data]
        else:
            return data
    
    def _create_minimal_terms(self, parsed_json: Dict) -> Dict:
        """
        Create minimal valid contract terms from partial data.
        
        Args:
            parsed_json: Partially valid parsed data
            
        Returns:
            Minimal valid terms dict
        """
        logger.warning("creating_minimal_terms_fallback")
        
        # Extract payment terms or use defaults
        payment_terms = parsed_json.get("payment_terms", {})
        if not isinstance(payment_terms, dict) or "net_days" not in payment_terms:
            payment_terms = {"net_days": 30}  # Default Net 30
        
        minimal_terms = {
            "vendor_name": parsed_json.get("vendor_name"),
            "start_date": parsed_json.get("start_date"),
            "end_date": parsed_json.get("end_date"),
            "currency": parsed_json.get("currency"),
            "contract_number": parsed_json.get("contract_number"),
            "contract_value": parsed_json.get("contract_value"),
            "service_rates": parsed_json.get("service_rates", []),
            "payment_terms": payment_terms,
            "billing_frequency": parsed_json.get("billing_frequency"),
            "covered_services": parsed_json.get("covered_services", []),
            "scope_of_work": parsed_json.get("scope_of_work"),
            "deliverables": parsed_json.get("deliverables", []),
            "volume_discounts": parsed_json.get("volume_discounts", []),
            "max_monthly_amount": parsed_json.get("max_monthly_amount"),
            "max_annual_amount": parsed_json.get("max_annual_amount"),
            "auto_renewal": parsed_json.get("auto_renewal", False),
            "renewal_terms": parsed_json.get("renewal_terms"),
            "notice_period_days": parsed_json.get("notice_period_days"),
            "termination_clauses": parsed_json.get("termination_clauses"),
            "penalties": parsed_json.get("penalties"),
            "sla_terms": parsed_json.get("sla_terms"),
            "special_terms": parsed_json.get("special_terms")
        }
        
        return minimal_terms
    
    def _validate_extracted_terms(self, terms: Dict) -> List[str]:
        """
        Validate term completeness and consistency.
        
        Args:
            terms: Extracted contract terms
            
        Returns:
            List of validation issues (empty if all valid)
        """
        issues = []
        
        # Check required fields
        if not terms.get("service_rates"):
            issues.append("No service rates extracted")
        
        if not terms.get("payment_terms"):
            issues.append("No payment terms extracted")
        elif not isinstance(terms["payment_terms"], dict):
            issues.append("Invalid payment terms format")
        elif "net_days" not in terms["payment_terms"]:
            issues.append("Missing net_days in payment terms")
        
        if not terms.get("covered_services"):
            issues.append("No covered services extracted")
        
        if not terms.get("billing_frequency"):
            issues.append("No billing frequency extracted")
        elif terms["billing_frequency"] not in ["monthly", "quarterly", "annual", "as-needed"]:
            issues.append(f"Invalid billing frequency: {terms['billing_frequency']}")
        
        # Check data consistency
        service_rates = terms.get("service_rates", [])
        for i, rate in enumerate(service_rates):
            if not rate.get("service_name"):
                issues.append(f"Service rate {i}: missing service name")
            if not rate.get("rate"):
                issues.append(f"Service rate {i}: missing rate")
            if not rate.get("unit"):
                issues.append(f"Service rate {i}: missing unit")
        
        # Check volume discounts
        volume_discounts = terms.get("volume_discounts", [])
        for i, discount in enumerate(volume_discounts):
            if not discount.get("threshold_amount"):
                issues.append(f"Volume discount {i}: missing threshold amount")
            if not discount.get("discount_percent"):
                issues.append(f"Volume discount {i}: missing discount percent")
        
        if issues:
            logger.warning("validation_issues_found", count=len(issues), issues=issues)
        
        return issues
    
    def _calculate_confidence(
        self, 
        terms: Optional[Dict], 
        ocr_confidence: float,
        validation_issues: List[str]
    ) -> float:
        """
        Calculate extraction confidence score.
        
        Args:
            terms: Extracted contract terms (can be None if extraction failed)
            ocr_confidence: Confidence from OCR (0.0 - 1.0)
            validation_issues: List of validation issues
            
        Returns:
            Overall confidence score (0.0 - 1.0)
        """
        # If terms is None, return 0 confidence
        if terms is None:
            logger.error("confidence_calculation_with_none_terms")
            return 0.0
        
        # Start with OCR confidence
        confidence = ocr_confidence
        
        # Penalize for validation issues
        critical_issues = len([i for i in validation_issues if "missing" in i.lower()])
        minor_issues = len(validation_issues) - critical_issues
        
        confidence -= (critical_issues * 0.15)  # -15% per critical issue
        confidence -= (minor_issues * 0.05)     # -5% per minor issue
        
        # Boost for completeness
        completeness_score = 0.0
        if terms.get("service_rates"):
            completeness_score += 0.3
        
        payment_terms = terms.get("payment_terms")
        if payment_terms and isinstance(payment_terms, dict) and payment_terms.get("net_days"):
            completeness_score += 0.2
        
        if terms.get("covered_services"):
            completeness_score += 0.2
        if terms.get("billing_frequency"):
            completeness_score += 0.1
        if terms.get("volume_discounts") or terms.get("max_monthly_amount") or terms.get("max_annual_amount"):
            completeness_score += 0.2
        
        # Weighted combination: 60% OCR + validation, 40% completeness
        final_confidence = (confidence * 0.6) + (completeness_score * 0.4)
        
        # Clamp to [0, 1]
        final_confidence = max(0.0, min(1.0, final_confidence))
        
        logger.info("confidence_calculated",
                   ocr_confidence=ocr_confidence,
                   completeness_score=completeness_score,
                   final_confidence=final_confidence,
                   validation_issues_count=len(validation_issues))
        
        return round(final_confidence, 3)


# Singleton instance
contract_parser = ContractParser()
