"""
Fix invoices with old ESCALATED status to use standardized PENDING_SENIOR_REVIEW status.
This ensures consistency after migration 004.
"""
from app.db.base import SessionLocal
from app.db.models import Invoice, InvoiceStatusLog
from datetime import datetime

def fix_escalated_status():
    """Update any invoices with ESCALATED status to PENDING_SENIOR_REVIEW."""
    db = SessionLocal()
    
    try:
        # Find all invoices with ESCALATED status
        escalated_invoices = db.query(Invoice).filter(
            Invoice.status == "ESCALATED"
        ).all()
        
        if not escalated_invoices:
            print("✅ No invoices found with old ESCALATED status. All good!")
            return
        
        print(f"Found {len(escalated_invoices)} invoice(s) with old ESCALATED status")
        
        for invoice in escalated_invoices:
            print(f"  Updating {invoice.invoice_number} from ESCALATED → PENDING_SENIOR_REVIEW")
            
            # Update status
            invoice.status = "PENDING_SENIOR_REVIEW"
            invoice.updated_at = datetime.utcnow()
            
            # Log the status change
            status_log = InvoiceStatusLog(
                invoice_id=invoice.id,
                old_status="ESCALATED",
                new_status="PENDING_SENIOR_REVIEW",
                actor="system:status_standardization",
                created_at=datetime.utcnow()
            )
            db.add(status_log)
        
        db.commit()
        print(f"✅ Successfully updated {len(escalated_invoices)} invoice(s)")
        
    except Exception as e:
        db.rollback()
        print(f"❌ Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    fix_escalated_status()
