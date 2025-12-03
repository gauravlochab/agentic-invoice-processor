"""
Complete diagnostic and fix script for contract matching issue.
Run: python verify_and_fix.py
"""
from app.db.base import get_db
from app.db.models import Invoice, Contract

def verify_and_fix():
    """Check current state and fix mismatches."""
    
    db = next(get_db())
    
    try:
        print("=" * 60)
        print("DIAGNOSTIC CHECK - Current Database State")
        print("=" * 60)
        
        # Check invoice
        invoice = db.query(Invoice).filter(
            Invoice.invoice_number == "INV-002"
        ).first()
        
        if invoice:
            print(f"\n✅ Invoice Found:")
            print(f"  • Vendor: {invoice.vendor_name}")
            print(f"  • Status: {invoice.status}")
            print(f"  • Total: ₹{float(invoice.total):,.2f}")
        else:
            print("\n❌ No invoice INV-002 found")
            return
        
        # Check contracts
        contracts = db.query(Contract).all()
        
        print(f"\n📋 Contracts in Database: {len(contracts)}")
        
        for contract in contracts:
            print(f"\n  Contract ID: {contract.id}")
            print(f"  • Vendor: {contract.vendor_name}")
            print(f"  • Currency: {contract.currency}")
            print(f"  • Start: {contract.start_date}")
            
            # Access service_rates from parsed_terms
            parsed_terms = contract.parsed_terms or {}
            service_rates = parsed_terms.get('service_rates', []) if isinstance(parsed_terms, dict) else []
            print(f"  • Service Rates: {len(service_rates)}")
        
        print("\n" + "=" * 60)
        print("ANALYSIS")
        print("=" * 60)
        
        # Check if vendor names match
        correct_contract = None
        wrong_contracts = []
        
        for contract in contracts:
            if contract.vendor_name and "Gaurav" in contract.vendor_name:
                correct_contract = contract
                print(f"\n✅ Found CORRECT contract:")
                print(f"  • Vendor: {contract.vendor_name}")
            elif contract.vendor_name and ("RJT" in contract.vendor_name or "Compusolutions" in contract.vendor_name):
                wrong_contracts.append(contract)
                print(f"\n❌ Found WRONG contract (extracted with old prompt):")
                print(f"  • Vendor: {contract.vendor_name}")
        
        print("\n" + "=" * 60)
        print("FIX ACTIONS")
        print("=" * 60)
        
        if wrong_contracts:
            print(f"\n🗑️  Deleting {len(wrong_contracts)} wrongly extracted contract(s)...")
            
            for contract in wrong_contracts:
                print(f"  Deleting: {contract.vendor_name}")
                db.delete(contract)
            
            db.commit()
            print("\n✅ Wrong contracts deleted!")
        
        if not correct_contract:
            print("\n⚠️  No contract found for vendor 'Gaurav'")
            print("\n📝 NEXT STEPS:")
            print("1. Make sure backend server is restarted (to pick up new prompt)")
            print("   - Stop: Ctrl+C in the terminal running uvicorn")
            print("   - Start: uvicorn app.main:app --reload")
            print("\n2. Upload the contract PDF again through the web UI")
            print("   - The new prompt will correctly extract 'Gaurav' as vendor")
            print("\n3. Run this script again to verify")
            print("\n4. Then run: python show_invoice_details.py")
        else:
            print("\n✅ Correct contract exists!")
            print(f"  • Vendor: {correct_contract.vendor_name}")
            print("\n🎉 Contract matching should work now!")
            print("\n▶️  Run: python show_invoice_details.py")
        
    finally:
        db.close()


if __name__ == "__main__":
    verify_and_fix()
