#!/usr/bin/env python3
"""
Safe database checker script - won't crash terminal
Checks invoices table for data to debug N/A display issues
"""
import sys
sys.path.insert(0, '.')

try:
    from sqlalchemy import create_engine, text
    from app.core.config import settings
    
    # Get database URL from settings
    DB_URL = settings.database_url
    print(f"🔗 Connecting to database...")
    
    engine = create_engine(DB_URL)
    
    with engine.connect() as conn:
        # First, check table structure
        print("\n📋 Checking 'invoices' table structure...")
        result = conn.execute(text("""
            SELECT column_name, data_type 
            FROM information_schema.columns 
            WHERE table_name = 'invoices' 
            ORDER BY ordinal_position
        """))
        
        columns = result.fetchall()
        print(f"Found {len(columns)} columns:")
        for col_name, col_type in columns:
            print(f"  - {col_name}: {col_type}")
        
        # Now check actual invoice data
        print("\n📊 Checking invoice data...")
        result = conn.execute(text("""
            SELECT 
                id, 
                vendor_name, 
                invoice_number, 
                invoice_date, 
                due_date, 
                total, 
                currency,
                status,
                created_at
            FROM invoices 
            ORDER BY created_at DESC
            LIMIT 5
        """))
        
        rows = result.fetchall()
        
        if not rows:
            print("⚠️  No invoices found in database!")
        else:
            print(f"\n✅ Found {len(rows)} invoices:\n")
            
            for i, row in enumerate(rows, 1):
                invoice_id, vendor, inv_num, inv_date, due_date, total, currency, status, created_at = row
                
                print(f"{'='*60}")
                print(f"Invoice #{i}")
                print(f"{'='*60}")
                print(f"ID: {str(invoice_id)[:36]}")
                print(f"Vendor Name: {vendor if vendor else '[NULL/MISSING]'}")
                print(f"Invoice Number: {inv_num if inv_num else '[NULL/MISSING]'}")
                print(f"Invoice Date: {inv_date if inv_date else '[NULL/MISSING]'}")
                print(f"Due Date: {due_date if due_date else '[NULL/MISSING]'}")
                print(f"Total: {total if total is not None else '[NULL/MISSING]'}")
                print(f"Currency: {currency if currency else '[NULL/MISSING]'}")
                print(f"Status: {status}")
                print(f"Created: {created_at}")
                print()
        
        # Summary
        print("\n" + "="*60)
        print("📈 SUMMARY")
        print("="*60)
        
        # Count NULL values
        result = conn.execute(text("""
            SELECT 
                COUNT(*) as total_invoices,
                COUNT(vendor_name) as has_vendor,
                COUNT(invoice_number) as has_invoice_num,
                COUNT(invoice_date) as has_date,
                COUNT(due_date) as has_due_date,
                COUNT(total) as has_total
            FROM invoices
        """))
        
        stats = result.fetchone()
        total, has_vendor, has_num, has_date, has_due, has_total = stats
        
        print(f"Total invoices: {total}")
        print(f"With vendor_name: {has_vendor} ({has_vendor/total*100:.1f}% if total else 0)")
        print(f"With invoice_number: {has_num} ({has_num/total*100:.1f}% if total else 0)")
        print(f"With invoice_date: {has_date} ({has_date/total*100:.1f}% if total else 0)")
        print(f"With due_date: {has_due} ({has_due/total*100:.1f}% if total else 0)")
        print(f"With total amount: {has_total} ({has_total/total*100:.1f}% if total else 0)")
        
        # Check if issue is extraction or display
        missing_count = total - has_vendor
        if missing_count > 0:
            print(f"\n⚠️  {missing_count} invoices are missing vendor_name!")
            print("This explains why you're seeing 'Unknown' in the UI.")
            print("\n💡 Solutions:")
            print("1. Upload new invoices - they will have proper extraction")
            print("2. Re-process existing invoices to extract missing fields")
            print("3. Manually update database with vendor names")

except Exception as e:
    print(f"\n❌ Error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n✅ Database check complete!")
