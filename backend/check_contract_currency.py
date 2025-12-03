#!/usr/bin/env python3
"""
Check contract details in database to verify currency mismatch.
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Add backend to path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

# Load environment variables
env_path = backend_dir.parent / "ops" / ".env"
if env_path.exists():
    load_dotenv(env_path)

from app.db.base import SessionLocal
from app.db.models import Contract

def check_contracts():
    """Check all contracts in database and their currencies"""
    db = SessionLocal()
    try:
        contracts = db.query(Contract).all()
        
        print("=" * 80)
        print("CONTRACTS IN DATABASE")
        print("=" * 80)
        
        if not contracts:
            print("\n❌ No contracts found in database!")
            return
        
        for i, contract in enumerate(contracts, 1):
            print(f"\n--- Contract {i} ---")
            print(f"ID: {contract.id}")
            print(f"Vendor: {contract.vendor_name}")
            print(f"Currency: {contract.currency}")
            print(f"Start Date: {contract.start_date}")
            print(f"End Date: {contract.end_date}")
            print(f"Confidence: {contract.extraction_confidence}")
            
            if contract.parsed_terms:
                print(f"\nParsed Terms Preview:")
                import json
                print(json.dumps(contract.parsed_terms, indent=2, default=str)[:500])
        
        print("\n" + "=" * 80)
        print(f"Total Contracts: {len(contracts)}")
        print("=" * 80)
        
    finally:
        db.close()

if __name__ == "__main__":
    check_contracts()
