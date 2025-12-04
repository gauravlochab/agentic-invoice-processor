#!/usr/bin/env python3
"""
Clean ALL data from the database - invoices, contracts, emails, and chats.
Use this for a complete fresh start when testing.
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
    Export,
    Contract,
    EmailIngestionLog,
    ChatSession,
    ChatMessage,
)


def clean_all_data():
    """Delete all invoice AND contract data from database."""
    db = SessionLocal()
    
    try:
        print("🗑️  Starting COMPLETE cleanup (invoices + contracts)...")
        print()
        
        # Delete invoices first (respecting foreign keys)
        print("📄 INVOICES:")
        print("  Deleting line items...")
        deleted_items = db.query(InvoiceLineItem).delete()
        print(f"    ✓ Deleted {deleted_items} line items")
        
        print("  Deleting status logs...")
        deleted_logs = db.query(InvoiceStatusLog).delete()
        print(f"    ✓ Deleted {deleted_logs} status logs")
        
        print("  Deleting reviews...")
        deleted_reviews = db.query(InvoiceReview).delete()
        print(f"    ✓ Deleted {deleted_reviews} reviews")
        
        print("  Deleting exports...")
        deleted_exports = db.query(Export).delete()
        print(f"    ✓ Deleted {deleted_exports} exports")
        
        print("  Deleting invoices...")
        deleted_invoices = db.query(Invoice).delete()
        print(f"    ✓ Deleted {deleted_invoices} invoices")
        
        print("  Deleting invoice documents...")
        deleted_docs = db.query(InvoiceDocument).delete()
        print(f"    ✓ Deleted {deleted_docs} documents")
        
        print()
        print("📋 CONTRACTS:")
        print("  Deleting contracts...")
        deleted_contracts = db.query(Contract).delete()
        print(f"    ✓ Deleted {deleted_contracts} contracts")
        
        print()
        print("📧 EMAIL LOGS:")
        print("  Deleting email ingestion logs...")
        deleted_email_logs = db.query(EmailIngestionLog).delete()
        print(f"    ✓ Deleted {deleted_email_logs} email logs")
        
        print()
        print("💬 CHAT HISTORY:")
        print("  Deleting chat messages...")
        deleted_chat_messages = db.query(ChatMessage).delete()
        print(f"    ✓ Deleted {deleted_chat_messages} chat messages")
        
        print("  Deleting chat sessions...")
        deleted_chat_sessions = db.query(ChatSession).delete()
        print(f"    ✓ Deleted {deleted_chat_sessions} chat sessions")
        
        # Commit all changes
        db.commit()
        
        print()
        print("✅ ALL data cleared successfully!")
        print()
        print(f"Summary:")
        print(f"  📄 Invoices: {deleted_invoices} invoices, {deleted_docs} documents")
        print(f"  📋 Contracts: {deleted_contracts} contracts")
        print(f"  📧 Emails: {deleted_email_logs} email logs")
        print(f"  💬 Chats: {deleted_chat_sessions} sessions, {deleted_chat_messages} messages")
        print(f"  📊 Related: {deleted_items} items, {deleted_logs} logs, {deleted_reviews} reviews, {deleted_exports} exports")
        print()
        print("🎯 Ready for fresh testing with matching vendors!")
        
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
    success = clean_all_data()
    sys.exit(0 if success else 1)
