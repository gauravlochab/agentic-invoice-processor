"""
Contract storage and parsing with automated term extraction.
"""
from typing import Dict, Optional, List
from datetime import datetime, date
from difflib import SequenceMatcher
import uuid
import json

from sqlalchemy.orm import Session
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from app.db.models import Contract
from app.services.storage.minio_client import minio_client
from app.services.contracts.parser import contract_parser
from app.core.logging import get_logger
from app.core.config import settings

logger = get_logger(__name__)


class ContractStore:
    """
    Store, retrieve, and parse contracts with automated term extraction.
    """
    
    def __init__(self):
        """Initialize contract store with parser and S3 client."""
        self.parser = contract_parser
        self.storage = minio_client
        
        # Initialize LLM for intelligent vendor matching
        if settings.openai_api_key:
            self.llm = ChatOpenAI(
                model="gpt-4",
                temperature=0,
                api_key=settings.openai_api_key
            )
        else:
            self.llm = None
        
        logger.info("contract_store_initialized")
    
    def upload_contract(
        self,
        db: Session,
        file_bytes: bytes,
        content_type: str
    ) -> uuid.UUID:
        """
        Upload contract file and automatically extract all terms including metadata.
        
        Args:
            db: Database session
            file_bytes: Contract PDF file bytes
            content_type: MIME type of file
            
        Returns:
            UUID of created contract
        """
        logger.info("uploading_contract_with_auto_extraction")
        
        try:
            # Generate file key
            contract_id = uuid.uuid4()
            file_key = f"contracts/{contract_id}.pdf"
            
            # Upload to S3
            from io import BytesIO
            file_obj = BytesIO(file_bytes)
            self.storage.upload_file(
                file_obj,
                file_key,
                content_type=content_type
            )
            logger.info("contract_uploaded_to_s3", file_key=file_key)
            
            # Always parse contract to extract all data
            parsed_terms = None
            extraction_confidence = 0.0
            review_status = "extracted"
            vendor_name = "Unknown Vendor"
            start_date = None
            end_date = None
            currency = "USD"
            
            try:
                parse_result = self.parser.parse_contract(file_bytes, content_type)
                parsed_terms = parse_result["parsed_terms"]
                extraction_confidence = parse_result["confidence"]
                
                # Extract metadata from parsed terms
                if parsed_terms:
                    vendor_name = parsed_terms.get("vendor_name", "Unknown Vendor")
                    
                    # Parse dates if present
                    if parsed_terms.get("start_date"):
                        try:
                            start_date = datetime.fromisoformat(parsed_terms["start_date"]).date()
                        except (ValueError, TypeError):
                            pass
                    
                    if parsed_terms.get("end_date"):
                        try:
                            end_date = datetime.fromisoformat(parsed_terms["end_date"]).date()
                        except (ValueError, TypeError):
                            pass
                    
                    currency = parsed_terms.get("currency", "USD")
                
                logger.info("contract_terms_parsed", 
                           confidence=extraction_confidence,
                           vendor=vendor_name)
            except Exception as e:
                logger.error("contract_parsing_failed", error=str(e))
                # Continue with defaults
            
            # Create contract record
            contract = Contract(
                id=contract_id,
                vendor_name=vendor_name,
                start_date=start_date,
                end_date=end_date,
                currency=currency,
                file_key=file_key,
                parsed_terms=parsed_terms,
                extraction_confidence=extraction_confidence,
                review_status=review_status,
                created_at=datetime.utcnow()
            )
            
            db.add(contract)
            db.commit()
            db.refresh(contract)
            
            logger.info("contract_created", contract_id=str(contract_id))
            return contract_id
            
        except Exception as e:
            logger.error("contract_upload_failed", error=str(e))
            db.rollback()
            raise
    
    def get_contract_by_id(self, db: Session, contract_id: uuid.UUID) -> Optional[Contract]:
        """
        Get contract by ID.
        
        Args:
            db: Database session
            contract_id: Contract UUID
            
        Returns:
            Contract object or None
        """
        return db.query(Contract).filter(Contract.id == contract_id).first()
    
    def get_contract_by_vendor(
        self,
        db: Session,
        vendor_name: str,
        currency: Optional[str] = None,
        invoice_date: Optional[date] = None
    ) -> Optional[Contract]:
        """
        Find best matching active contract for vendor.
        
        Uses fuzzy matching on vendor name and prioritizes currency and date validity.
        
        Args:
            db: Database session
            vendor_name: Vendor name to match
            currency: Optional currency to prioritize (not required)
            invoice_date: Optional date to check contract validity
            
        Returns:
            Best matching contract or None
        """
        logger.info("searching_contract", vendor=vendor_name, currency=currency)
        
        # Get ALL contracts (don't filter by currency yet)
        contracts = db.query(Contract).all()
        
        if not contracts:
            logger.warning("no_contracts_found")
            return None
        
        # Score contracts by vendor name similarity, currency match, and date validity
        scored_contracts = []
        for contract in contracts:
            # Fuzzy match vendor names
            similarity = self._vendor_similarity(vendor_name, contract.vendor_name)
            
            # Check date validity if invoice_date provided
            is_valid = True
            if invoice_date:
                is_valid = (
                    contract.start_date <= invoice_date <= contract.end_date
                    if contract.start_date and contract.end_date
                    else True
                )
            
            # Only consider contracts with 70%+ vendor similarity and valid dates
            if similarity >= 0.7 and is_valid:
                # Calculate composite score: vendor similarity + currency match bonus
                currency_match = (contract.currency == currency) if currency else False
                composite_score = similarity + (0.1 if currency_match else 0.0)
                
                scored_contracts.append((contract, composite_score, similarity, currency_match))
                
                logger.info("contract_candidate",
                           contract_id=str(contract.id),
                           vendor_similarity=similarity,
                           currency_match=currency_match,
                           composite_score=composite_score)
        
        if not scored_contracts:
            logger.warning("no_matching_contracts", vendor=vendor_name)
            return None
        
        # Return contract with highest composite score
        best_match = max(scored_contracts, key=lambda x: x[1])
        best_contract, composite_score, similarity, currency_match = best_match
        
        logger.info("contract_matched", 
                   contract_id=str(best_contract.id),
                   vendor_similarity=similarity,
                   currency_match=currency_match,
                   composite_score=composite_score)
        
        return best_contract
    
    def _vendor_similarity(self, name1: str, name2: str) -> float:
        """
        Calculate similarity between vendor names using LLM if available.
        Falls back to fuzzy matching if LLM not available.
        """
        if not name1 or not name2:
            return 0.0
        
        # Quick exact match check
        if name1.strip().lower() == name2.strip().lower():
            return 1.0
        
        # Use LLM for intelligent matching if available
        if self.llm:
            try:
                return self._llm_vendor_match(name1, name2)
            except Exception as e:
                logger.warning("llm_vendor_match_failed", error=str(e))
                # Fall back to fuzzy matching
        
        # Fallback: Fuzzy matching
        n1 = name1.lower().strip()
        n2 = name2.lower().strip()
        
        # Sequence matcher
        seq_ratio = SequenceMatcher(None, n1, n2).ratio()
        
        # Token-based matching
        tokens1 = set(n1.split())
        tokens2 = set(n2.split())
        
        if tokens1 and tokens2:
            token_ratio = len(tokens1 & tokens2) / len(tokens1 | tokens2)
            return max(seq_ratio, token_ratio)
        
        return seq_ratio
    
    def _llm_vendor_match(self, name1: str, name2: str) -> float:
        """
        Use LLM to determine if two vendor names refer to the same entity.
        
        Returns similarity score from 0.0 to 1.0
        """
        system_prompt = """You are a vendor name matching expert. Determine if two vendor names refer to the same person or company.

IMPORTANT: Vendors can be either COMPANIES or INDIVIDUAL PEOPLE. Match them accordingly.

For PEOPLE, consider:
- Personal titles: Mr., Mrs., Ms., Dr., Prof., etc. should be IGNORED
- First name and last name matches are what matters
- A SINGLE NAME (first name only) should MATCH a full name if that single name matches the first name
- Case differences should be IGNORED (uppercase/lowercase are the same)
- Example: "Gaurav" = "Mr. Gaurav" (MATCH!)
- Example: "John Smith" = "Dr. John Smith" (MATCH!)
- Example: "KARAN" = "Mr. Karan Singh" (MATCH! - "KARAN" matches first name "Karan")
- Example: "karan" = "Karan Singh" (MATCH! - same person, just first name)
- Example: "JOHN" = "John Doe" (MATCH! - first name matches)

For COMPANIES, consider:
- Common abbreviations (Ltd, Pvt Ltd, Private Limited, Corp, Inc, LLC, AG, SA, GmbH, etc.)
- Case differences
- Punctuation differences  
- Minor spelling variations
- Example: "Microsoft India" = "Microsoft India Pvt Ltd" (MATCH!)

IMPORTANT RULE: When one name is just a first name (single word) and the other is a full name,
if the first name matches, they should be considered the SAME person with confidence 0.85.

Return ONLY a JSON object:
{{
  "is_match": true or false,
  "confidence": 0.0 to 1.0,
  "reason": "brief explanation"
}}"""
        
        user_prompt = f"""Vendor 1: "{name1}"
Vendor 2: "{name2}"

Are these the same vendor (person OR company)? Return JSON only."""
        
        try:
            response = self.llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt)
            ])
            
            response_text = response.content.strip()
            
            # Handle markdown code blocks
            if response_text.startswith("```"):
                lines = response_text.split("\n")
                response_text = "\n".join(lines[1:-1]) if len(lines) > 2 else response_text
                response_text = response_text.strip()
            
            result = json.loads(response_text)
            
            if result.get("is_match", False):
                confidence = float(result.get("confidence", 0.8))
                logger.info("llm_vendor_match_success", 
                           name1=name1,
                           name2=name2,
                           match=True,
                           confidence=confidence,
                           reason=result.get("reason"))
                return confidence
            else:
                logger.info("llm_vendor_no_match",
                           name1=name1,
                           name2=name2,
                           reason=result.get("reason"))
                return 0.0
                
        except Exception as e:
            logger.error("llm_vendor_match_error", error=str(e))
            raise
    
    def reparse_contract(
        self,
        db: Session,
        contract_id: uuid.UUID
    ) -> Dict:
        """
        Re-parse existing contract file to extract updated terms.
        
        Args:
            db: Database session
            contract_id: Contract UUID
            
        Returns:
            Dict with new parsed_terms and confidence
        """
        logger.info("reparsing_contract", contract_id=str(contract_id))
        
        # Get contract
        contract = self.get_contract_by_id(db, contract_id)
        if not contract:
            raise ValueError(f"Contract {contract_id} not found")
        
        # Download file from S3
        file_bytes = self.storage.download_file(contract.file_key)
        
        # Re-parse
        parse_result = self.parser.parse_contract(file_bytes, "application/pdf")
        
        # Update contract
        contract.parsed_terms = parse_result["parsed_terms"]
        contract.extraction_confidence = parse_result["confidence"]
        contract.review_status = "extracted"  # Reset to extracted
        
        db.commit()
        db.refresh(contract)
        
        logger.info("contract_reparsed", 
                   contract_id=str(contract_id),
                   confidence=parse_result["confidence"])
        
        return {
            "parsed_terms": parse_result["parsed_terms"],
            "confidence": parse_result["confidence"]
        }
    
    def update_contract_terms(
        self,
        db: Session,
        contract_id: uuid.UUID,
        updated_terms: Dict,
        user_id: Optional[uuid.UUID] = None
    ) -> bool:
        """
        Manually update contract terms.
        
        Args:
            db: Database session
            contract_id: Contract UUID
            updated_terms: New contract terms dict
            user_id: User making the update (optional)
            
        Returns:
            True if successful
        """
        logger.info("updating_contract_terms", 
                   contract_id=str(contract_id),
                   user_id=str(user_id) if user_id else None)
        
        # Get contract
        contract = self.get_contract_by_id(db, contract_id)
        if not contract:
            raise ValueError(f"Contract {contract_id} not found")
        
        # Update terms
        contract.parsed_terms = updated_terms
        contract.review_status = "reviewed"
        contract.last_reviewed_date = datetime.utcnow()
        
        db.commit()
        db.refresh(contract)
        
        logger.info("contract_terms_updated", contract_id=str(contract_id))
        return True
    
    def list_contracts(
        self,
        db: Session,
        vendor_name: Optional[str] = None,
        active_only: bool = False
    ) -> List[Contract]:
        """
        List contracts with optional filters.
        
        Args:
            db: Database session
            vendor_name: Optional vendor name filter
            active_only: Only return active contracts (current date within validity)
            
        Returns:
            List of contracts
        """
        query = db.query(Contract)
        
        if vendor_name:
            query = query.filter(Contract.vendor_name.ilike(f"%{vendor_name}%"))
        
        if active_only:
            today = date.today()
            query = query.filter(
                Contract.start_date <= today,
                Contract.end_date >= today
            )
        
        return query.order_by(Contract.created_at.desc()).all()


# Singleton instance
contract_store = ContractStore()
