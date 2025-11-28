"""
Contract storage and parsing with automated term extraction.
"""
from typing import Dict, Optional, List
from datetime import datetime, date
from difflib import SequenceMatcher
import uuid

from sqlalchemy.orm import Session

from app.db.models import Contract
from app.services.storage.minio_client import minio_client
from app.services.contracts.parser import contract_parser
from app.core.logging import get_logger

logger = get_logger(__name__)


class ContractStore:
    """
    Store, retrieve, and parse contracts with automated term extraction.
    """
    
    def __init__(self):
        """Initialize contract store with parser and S3 client."""
        self.parser = contract_parser
        self.storage = minio_client
        logger.info("contract_store_initialized")
    
    def upload_contract(
        self,
        db: Session,
        file_bytes: bytes,
        content_type: str,
        vendor_name: str,
        start_date: date,
        end_date: date,
        currency: str,
        auto_parse: bool = True
    ) -> uuid.UUID:
        """
        Upload contract file, optionally parse terms, and create DB record.
        
        Args:
            db: Database session
            file_bytes: Contract PDF file bytes
            content_type: MIME type of file
            vendor_name: Vendor name
            start_date: Contract start date
            end_date: Contract end date
            currency: Contract currency
            auto_parse: Whether to automatically parse terms (default True)
            
        Returns:
            UUID of created contract
        """
        logger.info("uploading_contract", vendor=vendor_name, auto_parse=auto_parse)
        
        try:
            # Generate file key
            contract_id = uuid.uuid4()
            file_key = f"contracts/{contract_id}.pdf"
            
            # Upload to S3
            self.storage.upload_file(
                file_bytes,
                file_key,
                content_type=content_type
            )
            logger.info("contract_uploaded_to_s3", file_key=file_key)
            
            # Parse terms if requested
            parsed_terms = None
            extraction_confidence = 0.0
            review_status = "extracted"
            
            if auto_parse:
                try:
                    parse_result = self.parser.parse_contract(file_bytes, content_type)
                    parsed_terms = parse_result["parsed_terms"]
                    extraction_confidence = parse_result["confidence"]
                    logger.info("contract_terms_parsed", confidence=extraction_confidence)
                except Exception as e:
                    logger.error("contract_parsing_failed", error=str(e))
                    # Continue without parsed terms
                    parsed_terms = None
                    extraction_confidence = 0.0
            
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
        
        Uses fuzzy matching on vendor name and filters by currency and date validity.
        
        Args:
            db: Database session
            vendor_name: Vendor name to match
            currency: Optional currency filter
            invoice_date: Optional date to check contract validity
            
        Returns:
            Best matching contract or None
        """
        logger.info("searching_contract", vendor=vendor_name, currency=currency)
        
        # Get all contracts
        query = db.query(Contract)
        
        # Filter by currency if provided
        if currency:
            query = query.filter(Contract.currency == currency)
        
        contracts = query.all()
        
        if not contracts:
            logger.warning("no_contracts_found")
            return None
        
        # Score contracts by vendor name similarity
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
            
            if similarity >= 0.7 and is_valid:  # 70% similarity threshold
                scored_contracts.append((contract, similarity))
        
        if not scored_contracts:
            logger.warning("no_matching_contracts", vendor=vendor_name)
            return None
        
        # Return contract with highest similarity
        best_contract = max(scored_contracts, key=lambda x: x[1])[0]
        logger.info("contract_matched", 
                   contract_id=str(best_contract.id),
                   similarity=max(scored_contracts, key=lambda x: x[1])[1])
        
        return best_contract
    
    def _vendor_similarity(self, name1: str, name2: str) -> float:
        """Calculate similarity between vendor names."""
        if not name1 or not name2:
            return 0.0
        
        n1 = name1.lower().strip()
        n2 = name2.lower().strip()
        
        if n1 == n2:
            return 1.0
        
        # Sequence matcher
        seq_ratio = SequenceMatcher(None, n1, n2).ratio()
        
        # Token-based matching
        tokens1 = set(n1.split())
        tokens2 = set(n2.split())
        
        if tokens1 and tokens2:
            token_ratio = len(tokens1 & tokens2) / len(tokens1 | tokens2)
            return max(seq_ratio, token_ratio)
        
        return seq_ratio
    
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
