#!/usr/bin/env python3
"""
Re-trigger contract validation for an existing invoice.
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from datetime import datetime

# Add backend to path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

# Load environment
env_path = backend_dir.parent / "ops" / ".env"
if env_path.exists():
    load_dotenv(env_path)

from app.db.base import SessionLocal
from app.db.models import Invoice, InvoiceDocument
from app.services.contracts.store import contract_store
from app.services.contracts.match import contract_matcher

def revalidate_invoice(invoice_id: str):
    """Re-validate an invoice against contracts"""
    db = SessionLocal()
    try:
        # Get invoice
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        if not invoice:
            print(f"❌ Invoice {invoice_id} not found")
            return
        
        print(f"Found Invoice: {invoice.invoice_number}")
        print(f"Vendor: {invoice.vendor_name}")
        print(f"Currency: {invoice.currency}")
        print(f"Date: {invoice.invoice_date}")
        print(f"Current Match Score: {invoice.match_score}")
        print(f"Current Contract ID: {invoice.contract_id}")
        print()
        
        # Find matching contract
        print("Searching for matching contract...")
        contract = contract_store.get_contract_by_vendor(
            db=db,
            vendor_name=invoice.vendor_name,
            currency=invoice.currency,
            invoice_date=invoice.invoice_date
        )
        
        if not contract:
            print("❌ No matching contract found")
            return
        
        print(f"✓ Found matching contract!")
        print(f"  Contract ID: {contract.id}")
        print(f"  Vendor: {contract.vendor_name}")
        print(f"  Currency: {contract.currency}")
        print()
        
        # Prepare data for matching
        invoice_data = {
            "vendor_name": invoice.vendor_name,
            "currency": invoice.currency,
            "total": float(invoice.total) if invoice.total else None,
            "invoice_date": invoice.invoice_date.isoformat() if invoice.invoice_date else None,
            "payment_terms": invoice.payment_terms,
            "line_items": []
        }
        
        # Get line items
        for item in invoice.line_items:
            invoice_data["line_items"].append({
                "description": item.description,
                "quantity": float(item.quantity) if item.quantity else None,
                "unit_price": float(item.unit_price) if item.unit_price else None,
                "amount": float(item.amount) if item.amount else None,
                "tax_rate": float(item.tax_rate) if item.tax_rate else None
            })
        
        contract_data = {
            "vendor_name": contract.vendor_name,
            "currency": contract.currency,
            "start_date": contract.start_date.isoformat() if contract.start_date else None,
            "end_date": contract.end_date.isoformat() if contract.end_date else None,
            "parsed_terms": contract.parsed_terms or {}
        }
        
        # Run matching
        print("Running contract matching...")
        match_result = contract_matcher.match_invoice_to_contract(
            invoice_data=invoice_data,
            contract_data=contract_data,
            use_llm=True
        )
        
        print(f"\n✓ Matching completed!")
        print(f"Match Score: {match_result['match_score']}")
        print(f"Status: {match_result['status']}")
        print(f"Discrepancies: {len(match_result['discrepancies'])}")
        
        if match_result['discrepancies']:
            print("\nDiscrepancy Details:")
            for disc in match_result['discrepancies']:
                print(f"  - {disc.get('field')}: {disc.get('severity')}")
                print(f"    {disc.get('details')}")
        
        # Update invoice
        print("\nUpdating invoice...")
        invoice.contract_id = contract.id
        invoice.match_score = match_result['match_score']
        invoice.discrepancies = match_result['discrepancies']
        invoice.updated_at = datetime.utcnow()
        
        # Update document's contract_match
        document = db.query(InvoiceDocument).filter(
            InvoiceDocument.id == invoice.document_id
        ).first()
        
        if document and document.extracted_json:
            extracted_json = dict(document.extracted_json)
            extracted_json["contract_match"] = {
                "contract_id": str(contract.id),
                "match_score": match_result['match_score'],
                "discrepancies": match_result['discrepancies'],
                "status": match_result['status']
            }
            document.extracted_json = extracted_json
            document.updated_at = datetime.utcnow()
        
        db.commit()
        
        print(f"✓ Invoice updated successfully!")
        print(f"  Contract ID: {invoice.contract_id}")
        print(f"  Match Score: {invoice.match_score}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python revalidate_invoice.py <invoice_id>")
        print("\nExample: python revalidate_invoice.py f4e43ec9-5942-49a9-8759-50ba3fa81b7d")
        sys.exit(1)
    
    invoice_id = sys.argv[1]
    revalidate_invoice(invoice_id)
