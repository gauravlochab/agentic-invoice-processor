#!/usr/bin/env python3
"""
Script to manually process invoices stuck in RECEIVED status.
This triggers the LangGraph workflow for uploaded invoices.
"""
import os
import sys

# Set environment variables
os.environ['DATABASE_URL'] = 'postgresql://postgres:postgres@localhost:5433/invoice_agent'
os.environ['OPENAI_API_KEY'] = 'REDACTED_OPENAI_KEY'
os.environ['S3_ENDPOINT'] = 'http://localhost:9000'
os.environ['REDIS_URL'] = 'redis://localhost:6379/0'

# Add backend to path
sys.path.insert(0, '/Users/gauravlochab/Agentic_Invoice_system/backend')

from app.services.workflow.graph import get_workflow
from app.db.base import SessionLocal
from app.db.models import InvoiceDocument

def process_received_invoices():
    """Process all invoices in RECEIVED status."""
    print("="*60)
    print("🚀 Invoice Processing Script")
    print("="*60)
    
    db = SessionLocal()
    try:
        # Get all documents in RECEIVED status
        docs = db.query(InvoiceDocument).filter(
            InvoiceDocument.status == "RECEIVED"
        ).order_by(InvoiceDocument.created_at.desc()).all()
        
        if not docs:
            print("\n❌ No documents found in RECEIVED status")
            return
        
        print(f"\n✅ Found {len(docs)} document(s) to process\n")
        
        # Get workflow instance (pass None for checkpoint to avoid parsing issues)
        from app.services.workflow.graph import InvoiceWorkflow
        workflow = InvoiceWorkflow(checkpoint_conn_string=None)
        
        # Process each document
        for i, doc in enumerate(docs, 1):
            print(f"\n{'='*60}")
            print(f"📄 Processing {i}/{len(docs)}: {doc.id}")
            print(f"   File: {doc.file_key}")
            print(f"   Created: {doc.created_at}")
            print(f"{'='*60}")
            
            try:
                print("\n🔄 Starting LangGraph workflow...")
                print("   Steps:")
                print("   1️⃣  OCR extraction")
                print("   2️⃣  GPT-4 structured extraction")
                print("   3️⃣  Contract validation")
                print("   4️⃣  Database persistence")
                print("   5️⃣  Status → PENDING_ACCURACY")
                
                result = workflow.start_workflow(str(doc.id))
                
                print(f"\n✅ SUCCESS! Workflow completed for {doc.id}")
                print(f"   Final state: {result}")
                
            except Exception as e:
                print(f"\n❌ ERROR processing {doc.id}")
                print(f"   Error: {str(e)}")
                import traceback
                print("\n" + "="*60)
                print("Full traceback:")
                print("="*60)
                traceback.print_exc()
                print("="*60)
        
        print(f"\n{'='*60}")
        print("✨ Processing complete!")
        print(f"{'='*60}")
        print("\n💡 Tip: Refresh your browser to see the updated statuses!")
        
    finally:
        db.close()

if __name__ == "__main__":
    process_received_invoices()
