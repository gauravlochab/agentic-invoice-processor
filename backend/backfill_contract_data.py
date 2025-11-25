"""
Backfill contract matching data for existing invoices.
Reads contract match results from invoice_documents.extracted_json and updates invoices table.
"""
import sys
from pathlib import Path

# Add backend directory to Python path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

from app.db.base import SessionLocal
from app.db.models import Invoice, InvoiceDocument
from app.core.logging import get_logger
import uuid

logger = get_logger(__name__)


def backfill_contract_data():
    """
    Backfill contract_id, match_score, and discrepancies for existing invoices.
    """
    db = SessionLocal()
    
    try:
        # Get all invoices
        invoices = db.query(Invoice).all()
        updated_count = 0
        
        for invoice in invoices:
            # Get associated document
            document = db.query(InvoiceDocument).filter(
                InvoiceDocument.id == invoice.document_id
            ).first()
            
            if not document or not document.extracted_json:
                continue
            
            # Check if contract_match data exists in extracted_json
            contract_match = document.extracted_json.get("contract_match")
            
            if not contract_match:
                logger.info("no_contract_match_data", invoice_id=str(invoice.id))
                continue
            
            # Update invoice with contract data
            contract_id_str = contract_match.get("contract_id")
            
            invoice.contract_id = uuid.UUID(contract_id_str) if contract_id_str else None
            invoice.match_score = contract_match.get("match_score")
            invoice.discrepancies = contract_match.get("discrepancies", [])
            
            updated_count += 1
            logger.info("updated_invoice_contract_data",
                       invoice_id=str(invoice.id),
                       contract_id=contract_id_str,
                       match_score=invoice.match_score)
        
        db.commit()
        
        print(f"✅ Successfully updated {updated_count} invoices with contract data")
        logger.info("backfill_completed", updated_count=updated_count)
        
    except Exception as e:
        logger.error("backfill_failed", error=str(e))
        db.rollback()
        print(f"❌ Backfill failed: {str(e)}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    print("Starting contract data backfill...")
    backfill_contract_data()
