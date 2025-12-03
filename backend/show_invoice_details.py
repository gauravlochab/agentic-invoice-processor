"""
Script to show extracted invoice data and contract matching results for INV-002.
Run this from the backend directory: python show_invoice_details.py
"""
from app.db.base import get_db
from app.db.models import Invoice
import json


def show_invoice_details(invoice_number: str = "INV-002"):
    """Display extracted data and contract matching for an invoice."""
    
    # Get database session
    db = next(get_db())
    
    try:
        # Query invoice
        invoice = db.query(Invoice).filter(
            Invoice.invoice_number == invoice_number
        ).first()
        
        if not invoice:
            print(f"❌ Invoice {invoice_number} not found in database")
            print("Please ensure the invoice has been uploaded and processed")
            return
        
        # Display extracted invoice data
        print("=" * 60)
        print(f"INVOICE {invoice_number} - EXTRACTED DATA")
        print("=" * 60)
        print()
        
        print(f"📄 Basic Information:")
        print(f"  • ID: {invoice.id}")
        print(f"  • Invoice Number: {invoice.invoice_number}")
        print(f"  • Vendor: {invoice.vendor_name}")
        print(f"  • Date: {invoice.invoice_date}")
        print(f"  • Status: {invoice.status}")
        print()
        
        print(f"💰 Financial Details:")
        print(f"  • Currency: {invoice.currency}")
        print(f"  • Subtotal: ₹{float(invoice.subtotal):,.2f}" if invoice.subtotal else "  • Subtotal: Not extracted")
        print(f"  • Tax: ₹{float(invoice.tax):,.2f}" if invoice.tax else "  • Tax: Not extracted")
        print(f"  • Total: ₹{float(invoice.total):,.2f}")
        print()
        
        print(f"📋 Payment Terms:")
        print(f"  • Terms: {invoice.payment_terms if invoice.payment_terms else 'Not extracted'}")
        print(f"  • Due Date: {invoice.due_date if invoice.due_date else 'Not extracted'}")
        print()
        
        # Display line items
        if invoice.line_items:
            print("=" * 60)
            print("LINE ITEMS")
            print("=" * 60)
            print()
            
            # line_items is already a list, no need to parse JSON
            line_items = invoice.line_items if isinstance(invoice.line_items, list) else []
            
            for i, item in enumerate(line_items, 1):
                # Each item is a LineItem object, access attributes directly
                print(f"Item {i}:")
                print(f"  • Description: {item.description if hasattr(item, 'description') else 'N/A'}")
                print(f"  • Quantity: {item.quantity if hasattr(item, 'quantity') and item.quantity else 'N/A'}")
                
                if hasattr(item, 'unit_price') and item.unit_price:
                    print(f"  • Unit Price: ₹{float(item.unit_price):,.2f}")
                else:
                    print(f"  • Unit Price: Not extracted")
                
                print(f"  • Amount: ₹{float(item.amount):,.2f}" if hasattr(item, 'amount') else "  • Amount: N/A")
                
                if hasattr(item, 'tax_rate') and item.tax_rate:
                    print(f"  • Tax Rate: {float(item.tax_rate)}%")
                
                print()
        
        # Display contract matching results
        print("=" * 60)
        print("CONTRACT MATCHING RESULTS")
        print("=" * 60)
        print()
        
        # Check if contract matching was performed
        if invoice.match_score is not None or invoice.discrepancies:
            # Get match score
            match_score = float(invoice.match_score) * 100 if invoice.match_score else 0.0
            
            # Determine status based on discrepancies
            discrepancies_list = invoice.discrepancies if invoice.discrepancies else []
            
            # Count high severity issues
            critical_count = sum(1 for d in discrepancies_list if d.get('severity') == 'critical')
            high_count = sum(1 for d in discrepancies_list if d.get('severity') == 'high')
            
            if critical_count > 0 or high_count > 0:
                status = "VALIDATION_FAILED"
            else:
                status = "VALIDATED"
            
            print(f"📊 Overall Match:")
            print(f"  • Match Score: {match_score:.1f}%")
            print(f"  • Validation Status: {status}")
            print()
            
            discrepancies = discrepancies_list
            
            if discrepancies:
                print(f"⚠️  Found {len(discrepancies)} discrepanc{'y' if len(discrepancies) == 1 else 'ies'}:")
                print()
                
                # Group by severity
                critical = [d for d in discrepancies if d.get('severity') == 'critical']
                high = [d for d in discrepancies if d.get('severity') == 'high']
                medium = [d for d in discrepancies if d.get('severity') == 'medium']
                low = [d for d in discrepancies if d.get('severity') == 'low']
                
                if critical:
                    print(f"🔴 CRITICAL Issues ({len(critical)}):")
                    for disc in critical:
                        print(f"  ├─ {disc.get('field', 'Unknown')}")
                        print(f"  │  Invoice: {disc.get('invoice_value', 'N/A')}")
                        print(f"  │  Contract: {disc.get('contract_value', 'N/A')}")
                        print(f"  │  {disc.get('details', 'No details')}")
                        print(f"  └─ Action: {disc.get('suggested_action', 'escalate').upper()}")
                        print()
                
                if high:
                    print(f"🔴 HIGH Priority Issues ({len(high)}):")
                    for disc in high:
                        print(f"  ├─ {disc.get('field', 'Unknown')}")
                        print(f"  │  Invoice: {disc.get('invoice_value', 'N/A')}")
                        print(f"  │  Contract: {disc.get('contract_value', 'N/A')}")
                        print(f"  │  {disc.get('details', 'No details')}")
                        print(f"  └─ Action: {disc.get('suggested_action', 'escalate').upper()}")
                        print()
                
                if medium:
                    print(f"⚠️  MEDIUM Priority Issues ({len(medium)}):")
                    for disc in medium:
                        print(f"  ├─ {disc.get('field', 'Unknown')}")
                        print(f"  │  Invoice: {disc.get('invoice_value', 'N/A')}")
                        print(f"  │  Contract: {disc.get('contract_value', 'N/A')}")
                        print(f"  │  {disc.get('details', 'No details')}")
                        print(f"  └─ Action: {disc.get('suggested_action', 'accept').upper()}")
                        print()
                
                if low:
                    print(f"💚 LOW Priority Issues ({len(low)}):")
                    for disc in low:
                        print(f"  ├─ {disc.get('field', 'Unknown')}")
                        print(f"  │  {disc.get('details', 'No details')}")
                        print()
            else:
                print("✅ No discrepancies found - Perfect contract match!")
                print("   All invoice details match the contract terms.")
        else:
            print("⚠️  Contract matching not yet performed")
            print("   Run contract matching workflow to see results")
        
        print()
        print("=" * 60)
        
    finally:
        db.close()


if __name__ == "__main__":
    show_invoice_details("INV-002")
