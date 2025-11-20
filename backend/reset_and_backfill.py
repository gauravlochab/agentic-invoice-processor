#!/usr/bin/env python3
"""
Reset purpose summaries and regenerate with AI.

This script:
1. Resets all purpose_summary fields to NULL
2. Loads environment from ops/.env  
3. Generates real AI summaries using GPT-4o-mini
4. Updates database

Run from backend directory with backend services running.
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
    
    # Verify OpenAI key is loaded
    api_key = os.getenv('OPENAI_API_KEY')
    if api_key:
        print(f"✅ OpenAI API key found: {api_key[:20]}...")
    else:
        print("⚠️  WARNING: OPENAI_API_KEY not found in environment!")
else:
    print(f"⚠️  Warning: {env_path} not found")

# Now import after env is loaded
from app.db.base import SessionLocal
from app.db.models import Invoice
from app.services.invoice_summarizer import generate_purpose_summary

def main():
    db = SessionLocal()
    
    try:
        # Step 1: Reset all summaries
        print("\n🔄 Step 1: Resetting all purpose summaries to NULL...")
        invoices = db.query(Invoice).all()
        reset_count = 0
        for inv in invoices:
            if inv.purpose_summary is not None:
                inv.purpose_summary = None
                reset_count += 1
        db.commit()
        print(f"✅ Reset {reset_count} summaries\n")
        
        # Step 2: Generate new AI summaries
        print("🤖 Step 2: Generating AI summaries...\n")
        
        invoices_to_process = db.query(Invoice).filter(
            Invoice.purpose_summary.is_(None)
        ).all()
        
        print(f'📊 Found {len(invoices_to_process)} invoices to process\n')
        
        success_count = 0
        error_count = 0
        
        for inv in invoices_to_process:
            # Get purpose from first line item
            if inv.line_items and len(inv.line_items) > 0:
                purpose = inv.line_items[0].description
                if purpose:
                    try:
                        print(f'Processing: {inv.vendor_name[:40]:40} ', end='')
                        summary = generate_purpose_summary(purpose)
                        inv.purpose_summary = summary
                        db.commit()
                        print(f'→ ✅ {summary}')
                        success_count += 1
                    except Exception as e:
                        print(f'→ ❌ {str(e)[:50]}')
                        error_count += 1
                        db.rollback()
                else:
                    print(f'⚠️  {inv.vendor_name[:40]:40} → No description')
            else:
                print(f'⚠️  {inv.vendor_name[:40]:40} → No line items')
        
        print(f'\n📈 Summary:')
        print(f'   ✅ Success: {success_count}')
        print(f'   ❌ Errors: {error_count}')
        print(f'   Total: {len(invoices_to_process)}')
        print(f'\n🎉 Backfill complete!\n')
        print(f'💡 Refresh your frontend to see the new AI summaries!')
        
    finally:
        db.close()

if __name__ == '__main__':
    main()
