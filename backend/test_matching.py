#!/usr/bin/env python3
"""
Test script to verify contract matching works with:
- Invoice vendor: "Gaurav"  
- Contract vendor: "Mr. Gaurav"
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Add backend to path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

# Load environment variables from ops/.env
env_path = backend_dir.parent / "ops" / ".env"
if env_path.exists():
    load_dotenv(env_path)
    print(f"✓ Loaded environment from: {env_path}")
else:
    print(f"⚠ Warning: Could not find .env file at: {env_path}")

os.environ.setdefault("DATABASE_URL", "sqlite:///./invoices.db")

from app.services.contracts.match import ContractMatcher

def test_vendor_matching():
    """Test if vendor matching works for 'Gaurav' vs 'Mr. Gaurav'"""
    
    # Initialize matcher
    matcher = ContractMatcher()
    
    # Test invoice data (vendor = Gaurav)
    invoice_data = {
        "vendor_name": "Gaurav",
        "invoice_number": "INV-001",
        "invoice_date": "2024-01-15",
        "total": 5000.0,
        "currency": "INR",
        "line_items": [
            {
                "description": "Consulting Services",
                "quantity": 10,
                "unit_price": 500.0,
                "amount": 5000.0
            }
        ]
    }
    
    # Test contract data (vendor = Mr. Gaurav)
    contract_data = {
        "vendor_name": "Mr. Gaurav",
        "start_date": "2024-01-01",
        "end_date": "2024-12-31",
        "currency": "INR",
        "parsed_terms": {
            "service_rates": [
                {
                    "service_name": "Consulting Services",
                    "rate": 500.0,
                    "unit": "hour"
                }
            ],
            "covered_services": ["Consulting Services"],
            "max_monthly_amount": 10000.0
        }
    }
    
    print("=" * 60)
    print("TESTING CONTRACT MATCHING")
    print("=" * 60)
    print(f"\nInvoice Vendor: {invoice_data['vendor_name']}")
    print(f"Contract Vendor: {contract_data['vendor_name']}")
    print("\nRunning LLM-based matching...")
    
    # Run matching
    try:
        result = matcher.match_invoice_to_contract(
            invoice_data=invoice_data,
            contract_data=contract_data,
            use_llm=True
        )
        
        print(f"\n✓ Matching completed successfully!")
        print(f"\nMatch Score: {result['match_score']}")
        print(f"Status: {result['status']}")
        print(f"Discrepancies Found: {len(result['discrepancies'])}")
        
        if result['discrepancies']:
            print("\nDiscrepancy Details:")
            for disc in result['discrepancies']:
                print(f"\n  - Category: {disc.get('category')}")
                print(f"    Field: {disc.get('field')}")
                print(f"    Invoice Value: {disc.get('invoice_value')}")
                print(f"    Contract Value: {disc.get('contract_value')}")
                print(f"    Severity: {disc.get('severity')}")
                print(f"    Details: {disc.get('details')}")
        else:
            print("\n✓ No discrepancies found - PERFECT MATCH!")
        
        # Verify vendor matching specifically
        vendor_discrepancies = [d for d in result['discrepancies'] 
                               if d.get('category') == 'vendor']
        
        if vendor_discrepancies:
            print("\n❌ VENDOR MATCHING FAILED!")
            print("The LLM should have recognized 'Gaurav' = 'Mr. Gaurav'")
            return False
        else:
            print("\n✓ VENDOR MATCHING SUCCESSFUL!")
            print("LLM correctly matched 'Gaurav' with 'Mr. Gaurav'")
            return True
            
    except Exception as e:
        print(f"\n❌ Error during matching: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_vendor_matching()
    
    if success:
        print("\n" + "=" * 60)
        print("✓ ALL TESTS PASSED!")
        print("The matching logic should work correctly in production")
        print("=" * 60)
    else:
        print("\n" + "=" * 60)
        print("❌ TESTS FAILED - Further investigation needed")
        print("=" * 60)
    
    sys.exit(0 if success else 1)
