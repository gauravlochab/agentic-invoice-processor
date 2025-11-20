#!/usr/bin/env python3
"""
Clean all invoice data from the database.
This script removes all invoices, documents, line items, logs, reviews, and exports.
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.db.base import SessionLocal
from app.db.models import (
    Invoice, 
    InvoiceDocument, 
    InvoiceLineItem, 
    InvoiceStatusLog, 
    InvoiceReview, 
    Export
)


def clean_all_invoices():
    """Delete all invoice-related data from database."""
    db = SessionLocal()
    
    try:
        print("🗑️  Starting invoice cleanup...")
        print()
        
        # Delete in order to respect foreign key constraints
        print("Deleting invoice line items...")
        deleted_items = db.query(InvoiceLineItem).delete()
        print(f"  ✓ Deleted {deleted_items} line items")
        
        print("Deleting invoice status logs...")
        deleted_logs = db.query(InvoiceStatusLog).delete()
        print(f"  ✓ Deleted {deleted_logs} status logs")
        
        print("Deleting invoice reviews...")
        deleted_reviews = db.query(InvoiceReview).delete()
        print(f"  ✓ Deleted {deleted_reviews} reviews")
        
        print("Deleting exports...")
        deleted_exports = db.query(Export).delete()
        print(f"  ✓ Deleted {deleted_exports} exports")
        
        print("Deleting invoices...")
        deleted_invoices = db.query(Invoice).delete()
        print(f"  ✓ Deleted {deleted_invoices} invoices")
        
        print("Deleting invoice documents...")
        deleted_docs = db.query(InvoiceDocument).delete()
        print(f"  ✓ Deleted {deleted_docs} documents")
        
        # Commit all changes
        db.commit()
        
        print()
        print("✅ All invoice data cleared successfully!")
        print()
        print(f"Summary:")
        print(f"  - {deleted_invoices} invoices")
        print(f"  - {deleted_docs} documents")
        print(f"  - {deleted_items} line items")
        print(f"  - {deleted_logs} status logs")
        print(f"  - {deleted_reviews} reviews")
        print(f"  - {deleted_exports} exports")
        
        return True
        
    except Exception as e:
        db.rollback()
        print()
        print(f"❌ Error: {e}")
        print("Database rolled back. No changes made.")
        return False
        
    finally:
        db.close()


if __name__ == "__main__":
    success = clean_all_invoices()
    sys.exit(0 if success else 1)
