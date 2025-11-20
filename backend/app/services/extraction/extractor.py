"""
LangChain-based invoice extraction.
"""
from typing import Dict, Optional, List
import json
import re

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from pydantic import ValidationError

from app.services.extraction.prompts import (
    EXTRACTION_SYSTEM_PROMPT,
    EXTRACTION_USER_PROMPT,
    PROMPT_VERSION
)
from app.services.extraction.schema import InvoiceExtract
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class InvoiceExtractor:
    """
    Extract structured invoice data from raw text using LLM.
    Implements robust retry logic for invalid JSON responses.
    """
    
    def __init__(self, model_name: str = None, temperature: float = 0.0):
        """
        Initialize extractor with LLM.
        
        Args:
            model_name: OpenAI model name (defaults to settings.llm_model)
            temperature: LLM temperature (0 for deterministic)
        """
        self.model_name = model_name or settings.llm_model
        self.temperature = temperature if temperature is not None else settings.llm_temperature
        
        # Initialize LLM
        if not settings.openai_api_key:
            logger.warning("openai_api_key_not_set", 
                          message="Extraction will fail without API key")
        
        self.llm = ChatOpenAI(
            model=self.model_name,
            temperature=self.temperature,
            api_key=settings.openai_api_key
        )
        
        # Create prompt template
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", EXTRACTION_SYSTEM_PROMPT),
            ("user", EXTRACTION_USER_PROMPT)
        ])
        
        logger.info("extractor_initialized", 
                   model=self.model_name,
                   prompt_version=PROMPT_VERSION)
    
    def extract(self, raw_text: str, retry_count: int = 3) -> Dict:
        """
        Extract invoice data from raw text with retry logic.
        
        Args:
            raw_text: OCR'd or extracted text from invoice
            retry_count: Maximum number of retry attempts for invalid JSON
            
        Returns:
            {
                "extracted": InvoiceExtract dict,
                "confidence": float,
                "validation_errors": List[str],
                "prompt_version": str
            }
        """
        logger.info("starting_extraction", text_length=len(raw_text))
        
        for attempt in range(retry_count):
            try:
                # Build prompt
                messages = self.prompt.format_messages(raw_text=raw_text)
                
                # Call LLM
                response = self.llm.invoke(messages)
                response_text = response.content.strip()
                
                logger.info("llm_response_received", 
                           attempt=attempt + 1,
                           response_length=len(response_text))
                
                # Try to extract JSON from response
                json_data = self._extract_json_from_response(response_text)
                
                # Validate with Pydantic schema
                extracted = InvoiceExtract(**json_data)
                
                # Run validation checks
                validation_errors = extracted.validate_totals()
                
                # Compute confidence score
                confidence = self.compute_confidence(extracted.dict())
                
                logger.info("extraction_successful",
                           attempt=attempt + 1,
                           confidence=confidence,
                           validation_errors_count=len(validation_errors))
                
                return {
                    "extracted": extracted.dict(),
                    "confidence": confidence,
                    "validation_errors": validation_errors,
                    "prompt_version": PROMPT_VERSION
                }
                
            except (json.JSONDecodeError, ValidationError) as e:
                logger.warning("extraction_validation_failed",
                              attempt=attempt + 1,
                              error=str(e))
                
                if attempt < retry_count - 1:
                    # Retry with correction message
                    correction_msg = "You must return ONLY valid JSON matching the schema. No prose, no markdown, just JSON."
                    messages.append(("assistant", response_text))
                    messages.append(("user", correction_msg))
                    logger.info("retrying_extraction", attempt=attempt + 2)
                else:
                    # Final attempt failed
                    logger.error("extraction_failed_all_retries", error=str(e))
                    raise ValueError(f"Failed to extract valid invoice data after {retry_count} attempts: {str(e)}")
            
            except Exception as e:
                logger.error("extraction_error", error=str(e), attempt=attempt + 1)
                if attempt >= retry_count - 1:
                    raise
    
    def _extract_json_from_response(self, response_text: str) -> Dict:
        """
        Extract JSON from LLM response, handling markdown code blocks and schema text.
        
        Args:
            response_text: Raw LLM response
            
        Returns:
            Parsed JSON as dictionary
        """
        # Clean the response text
        cleaned = response_text.strip()
        
        # Try direct JSON parse first
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            pass
        
        # Try to extract from markdown code block (non-greedy match)
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', cleaned, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass
        
        # Try to find a JSON object that looks like invoice data (not schema)
        # Look for objects that have vendor_name or invoice_number (data fields)
        # This filters out schema objects that have "type", "properties", etc.
        json_objects = re.findall(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', cleaned, re.DOTALL)
        
        for json_str in json_objects:
            try:
                parsed = json.loads(json_str)
                # Check if this looks like invoice data (has data fields, not schema fields)
                if isinstance(parsed, dict):
                    # If it has vendor_name or invoice_number, it's likely invoice data
                    if 'vendor_name' in parsed or 'invoice_number' in parsed:
                        return parsed
                    # Skip if it's a schema object (has "type", "properties", "required" at top level)
                    if 'type' in parsed and 'properties' in parsed:
                        continue
                    # If it has reasonable invoice-like structure, use it
                    if any(key in parsed for key in ['vendor_name', 'invoice_number', 'total', 'currency']):
                        return parsed
            except json.JSONDecodeError:
                continue
        
        # Last resort: try to parse the whole text as JSON
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as e:
            # Log the problematic response for debugging
            logger.error("json_extraction_failed", 
                        response_preview=cleaned[:500],
                        error=str(e))
            raise json.JSONDecodeError(f"No valid invoice JSON found in response. Error: {str(e)}", response_text, 0)
    
    def compute_confidence(self, extracted: Dict) -> float:
        """
        Compute confidence score based on completeness and consistency.
        
        Heuristic based on:
        - Field completeness (required vs optional fields filled)
        - Math consistency (line items sum vs total)
        - Data validity (dates, numbers)
        
        Returns:
            Confidence score between 0.0 and 1.0
        """
        score = 0.0
        total_checks = 0
        passed_checks = 0
        
        # Required fields completeness (50% weight)
        required_fields = ['vendor_name', 'invoice_number', 'invoice_date', 
                          'currency', 'total', 'line_items']
        for field in required_fields:
            total_checks += 1
            if extracted.get(field):
                passed_checks += 1
        
        # Optional fields bonus
        optional_fields = ['vendor_address', 'subtotal', 'tax', 'due_date', 
                          'purchase_order', 'payment_terms']
        for field in optional_fields:
            total_checks += 0.5
            if extracted.get(field):
                passed_checks += 0.5
        
        # Math consistency (if line items present)
        if extracted.get('line_items'):
            total_checks += 2
            try:
                line_sum = sum(float(item.get('amount', 0) or 0) for item in extracted['line_items'])
                
                # Check subtotal matches
                subtotal = extracted.get('subtotal')
                if subtotal is not None:
                    diff = abs(float(subtotal) - line_sum)
                    if diff < 0.02:
                        passed_checks += 1
                
                # Check total consistency
                total = extracted.get('total')
                if total is not None:
                    tax = extracted.get('tax')
                    expected_total = line_sum + (float(tax) if tax is not None else 0)
                    diff = abs(float(total) - expected_total)
                    if diff < 0.02:
                        passed_checks += 1
            except (ValueError, TypeError) as e:
                # If any conversion fails, skip math checks
                logger.warning("confidence_math_check_failed", error=str(e))
        
        # Calculate final score
        if total_checks > 0:
            score = passed_checks / total_checks
        
        return min(1.0, max(0.0, score))  # Clamp between 0 and 1


# Singleton instance
invoice_extractor = InvoiceExtractor()
