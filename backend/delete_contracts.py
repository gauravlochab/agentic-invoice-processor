#!/usr/bin/env python3
"""
Delete all contracts from the database (keeps invoices).
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.db.base import SessionLocal
from app.db.models import Contract


def delete_contracts():
    """Delete all contracts from database."""
    db = SessionLocal()
    
    try:
        print("🗑️  Deleting all contracts...")
        deleted = db.query(Contract).delete()
        db.commit()
        print(f"✅ Deleted {deleted} contract(s)")
        print("\n✨ Now re-upload your contract and it will extract correctly!")
        return True
    except Exception as e:
        db.rollback()
        print(f"❌ Error: {e}")
        return False
    finally:
        db.close()


if __name__ == "__main__":
    delete_contracts()
