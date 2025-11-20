#!/usr/bin/env python3
"""
Backfill AI-generated purpose summaries for existing invoices.

This script:
1. Loads environment variables from ops/.env
2. Finds all invoices without purpose_summary
3. Generates AI summaries using GPT-4o-mini
4. Updates the database

Cost: ~$0.01 per 1000 invoices
"""
import sys
import os
from pathlib import Path

# Add backend to path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

# Load environment variables from ops/.env
from dotenv import load_dotenv
env_path = backend_dir.parent / 'ops' / '.env'
if env_path.exists():
    load_dotenv(env_path)
    print(f"✅ Loaded environment from {env_path}")
else:
    print(f"⚠️  Warning: {env_path} not found, using existing environment")

# Now import after env is loaded
from app.db.base import SessionLocal
from app.db.models import Invoice
from app.services.invoice_summarizer import generate_purpose_summary

def main():
    db = SessionLocal()
    
    try:
        # Get invoices without summaries  
        invoices = db.query(Invoice).filter(
            Invoice.purpose_summary.is_(None)
        ).all()
        
        print(f'\n📊 Found {len(invoices)} invoices to backfill\n')
        
        if len(invoices) == 0:
            print("✅ All invoices already have purpose summaries!")
            return
        
        success_count = 0
        error_count = 0
        
        for inv in invoices:
            # Get purpose from first line item
            if inv.line_items and len(inv.line_items) > 0:
                purpose = inv.line_items[0].description
                if purpose:
                    try:
                        summary = generate_purpose_summary(purpose)
                        inv.purpose_summary = summary
                        db.commit()
                        print(f'✅ {inv.vendor_name[:30]:30} → {summary}')
                        success_count += 1
                    except Exception as e:
                        print(f'❌ {inv.vendor_name[:30]:30} → Error: {str(e)[:50]}')
                        error_count += 1
                        db.rollback()
                else:
                    print(f'⚠️  {inv.vendor_name[:30]:30} → No line items')
            else:
                print(f'⚠️  {inv.vendor_name[:30]:30} → No line items')
        
        print(f'\n📈 Summary:')
        print(f'   ✅ Success: {success_count}')
        print(f'   ❌ Errors: {error_count}')
        print(f'   Total: {len(invoices)}')
        print(f'\n🎉 Backfill complete!\n')
        
    finally:
        db.close()

if __name__ == '__main__':
    main()
