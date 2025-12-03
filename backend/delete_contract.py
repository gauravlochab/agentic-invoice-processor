"""
Script to delete a wrongly extracted contract from the database.
Run this from backend directory: python delete_contract.py
"""
from app.db.base import get_db
from app.db.models import Contract

def delete_contract_by_vendor(vendor_name: str = "RJT Compusolutions Private Limited"):
    """Delete contract with wrong vendor name."""
    
    db = next(get_db())
    
    try:
        # Find contract with wrong vendor
        contract = db.query(Contract).filter(
            Contract.vendor_name == vendor_name
        ).first()
        
        if not contract:
            print(f"❌ No contract found with vendor: {vendor_name}")
            return
        
        print(f"🗑️  Deleting contract:")
        print(f"  • ID: {contract.id}")
        print(f"  • Vendor: {contract.vendor_name}")
        print(f"  • Start Date: {contract.start_date}")
        print(f"  • Currency: {contract.currency}")
        
        # Delete it
        db.delete(contract)
        db.commit()
        
        print("✅ Contract deleted successfully!")
        print("\nNow re-upload the contract PDF to extract with the FIXED prompt.")
        
    finally:
        db.close()


if __name__ == "__main__":
    delete_contract_by_vendor()
