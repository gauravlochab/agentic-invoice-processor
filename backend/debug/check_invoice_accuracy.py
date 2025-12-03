#!/usr/bin/env python3
"""
Debug script to check invoice accuracy issues.

Usage:
    python debug/check_invoice_accuracy.py <invoice_number>
    python debug/check_invoice_accuracy.py --id <invoice_id>

Examples:
    python debug/check_invoice_accuracy.py INV-002
    python debug/check_invoice_accuracy.py --id 123e4567-e89b-12d3-a456-426614174000
"""
import sys
import os

# Add parent directory to path so we can import app modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.base import SessionLocal
from app.db.models import Invoice, InvoiceDocument


def print_header(text):
    """Print a formatted header."""
    print("\n" + "=" * 60)
    print(f"  {text}")
    print("=" * 60)


def print_check(name, passed, details=""):
    """Print a check result."""
    status = "✅ PASS" if passed else "❌ FAIL"
    print(f"\n{status} - {name}")
    if details:
        print(f"  → {details}")


def check_invoice_accuracy(invoice_number=None, invoice_id=None):
    """
    Check all accuracy validations for a specific invoice.
    
    Args:
        invoice_number: Invoice number to check
        invoice_id: Invoice UUID to check
    """
    db = SessionLocal()
    
    try:
        # Query invoice
        if invoice_id:
            invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        elif invoice_number:
            invoice = db.query(Invoice).filter(Invoice.invoice_number == invoice_number).first()
        else:
            print("❌ Error: Provide either invoice_number or invoice_id")
            return
        
        if not invoice:
            print(f"❌ Invoice not found: {invoice_number or invoice_id}")
            return
        
        # Get document
        document = db.query(InvoiceDocument).filter(
            InvoiceDocument.id == invoice.document_id
        ).first()
        
        # Print invoice info
        print_header(f"Invoice: {invoice.invoice_number}")
        print(f"ID: {invoice.id}")
        print(f"Vendor: {invoice.vendor_name}")
        print(f"Total: ₹{invoice.total}")
        print(f"Status: {invoice.status}")
        print(f"Currency: {invoice.currency}")
        print(f"Date: {invoice.invoice_date}")
        
        # Track all issues
        all_issues = []
        check_count = 0
        pass_count = 0
        
        print_header("ACCURACY CHECKS")
        
        # ===== CHECK 1: OCR Confidence =====
        check_count += 1
        print(f"\n[{check_count}/4] OCR Confidence Check")
        print("-" * 60)
        
        if document and document.extracted_json:
            ocr_confidence = document.extracted_json.get("ocr_confidence")
            if ocr_confidence:
                confidence_pct = float(ocr_confidence) * 100
                print(f"Confidence: {confidence_pct:.1f}%")
                
                if confidence_pct < 70:
                    check_passed = False
                    issue = f"Low OCR confidence ({confidence_pct:.1f}%)"
                    all_issues.append(issue)
                    print_check("OCR Confidence", False, issue)
                elif confidence_pct < 85:
                    check_passed = False
                    issue = f"Moderate OCR confidence ({confidence_pct:.1f}%)"
                    all_issues.append(issue)
                    print_check("OCR Confidence", False, issue)
                else:
                    check_passed = True
                    pass_count += 1
                    print_check("OCR Confidence", True, f"{confidence_pct:.1f}% confidence")
            else:
                print("⚠️  OCR confidence not available in extracted data")
                print_check("OCR Confidence", True, "No confidence data (skipped)")
                pass_count += 1
        else:
            print("⚠️  Document or extracted JSON not found")
            print_check("OCR Confidence", True, "No document data (skipped)")
            pass_count += 1
        
        # ===== CHECK 2: Required Fields =====
        check_count += 1
        print(f"\n[{check_count}/4] Required Fields Check")
        print("-" * 60)
        
        missing_fields = []
        
        print(f"Vendor Name: '{invoice.vendor_name}' ", end="")
        if not invoice.vendor_name or invoice.vendor_name.strip() == "":
            missing_fields.append("vendor_name")
            print("❌ MISSING")
        else:
            print("✅")
        
        print(f"Invoice Number: '{invoice.invoice_number}' ", end="")
        if not invoice.invoice_number or invoice.invoice_number.strip() == "":
            missing_fields.append("invoice_number")
            print("❌ MISSING")
        else:
            print("✅")
        
        print(f"Total: {invoice.total} ", end="")
        if not invoice.total or invoice.total == 0:
            missing_fields.append("total")
            print("❌ MISSING/ZERO")
        else:
            print("✅")
        
        print(f"Invoice Date: {invoice.invoice_date} ", end="")
        if not invoice.invoice_date:
            missing_fields.append("invoice_date")
            print("❌ MISSING")
        else:
            print("✅")
        
        if missing_fields:
            issue = f"Missing required fields: {', '.join(missing_fields)}"
            all_issues.append(issue)
            print_check("Required Fields", False, issue)
        else:
            pass_count += 1
            print_check("Required Fields", True, "All required fields present")
        
        # ===== CHECK 3: Line Items Math =====
        check_count += 1
        print(f"\n[{check_count}/4] Line Items Math Check")
        print("-" * 60)
        
        if invoice.line_items and len(invoice.line_items) > 0:
            print(f"Found {len(invoice.line_items)} line items:")
            
            line_total = 0
            for idx, item in enumerate(invoice.line_items, 1):
                # InvoiceLineItem uses 'amount' not 'line_total'
                item_total = float(item.amount or 0)
                desc = (item.description or "N/A")[:40]
                
                line_total += item_total
                print(f"  {idx}. {desc}... = ₹{item_total:,.2f}")
            
            print(f"\nLine Items Total: ₹{line_total:,.2f}")
            
            # CASE 1: Invoice has subtotal field (typical for invoices with separate tax)
            if invoice.subtotal and float(invoice.subtotal) > 0:
                subtotal = float(invoice.subtotal)
                tolerance = subtotal * 0.01
                difference = abs(line_total - subtotal)
                
                print(f"Invoice Subtotal: ₹{subtotal:,.2f}")
                print(f"Difference: ₹{difference:,.2f}")
                print(f"Tolerance (1%): ₹{tolerance:,.2f}")
                
                # Check 1: Line items should match subtotal
                if difference > tolerance:
                    issue = f"Line items total (₹{line_total:.2f}) doesn't match subtotal (₹{subtotal:.2f})"
                    all_issues.append(issue)
                    print_check("Line Items → Subtotal", False, issue)
                else:
                    pass_count += 1
                    print_check("Line Items → Subtotal", True, f"Line items match subtotal (diff: ₹{difference:,.2f})")
                
                # Check 2: Subtotal + Tax should match Total
                if invoice.tax and invoice.total:
                    tax = float(invoice.tax or 0)
                    total = float(invoice.total)
                    calculated_total = subtotal + tax
                    total_tolerance = total * 0.01
                    total_difference = abs(calculated_total - total)
                    
                    print(f"\nTax: ₹{tax:,.2f}")
                    print(f"Calculated Total (Subtotal + Tax): ₹{calculated_total:,.2f}")
                    print(f"Invoice Total: ₹{total:,.2f}")
                    print(f"Difference: ₹{total_difference:,.2f}")
                    print(f"Tolerance (1%): ₹{total_tolerance:,.2f}")
                    
                    if total_difference > total_tolerance:
                        issue = f"Subtotal + Tax (₹{calculated_total:.2f}) doesn't match total (₹{total:.2f})"
                        all_issues.append(issue)
                        print_check("Subtotal + Tax → Total", False, issue)
                    else:
                        pass_count += 1
                        print_check("Subtotal + Tax → Total", True, f"Math is correct (diff: ₹{total_difference:,.2f})")
                else:
                    print("⚠️  No tax field found")
                    pass_count += 1
                    print_check("Subtotal + Tax → Total", True, "No tax field (skipped)")
            
            # CASE 2: No subtotal field - fallback to old behavior
            else:
                invoice_total = float(invoice.total) if invoice.total else 0
                tolerance = invoice_total * 0.01
                difference = abs(line_total - invoice_total)
                
                print(f"Invoice Total: ₹{invoice_total:,.2f}")
                print(f"Difference: ₹{difference:,.2f}")
                print(f"Tolerance (1%): ₹{tolerance:,.2f}")
                print("⚠️  No subtotal field found - comparing line items directly to total")
                
                if difference > tolerance:
                    issue = f"Line items total (₹{line_total:.2f}) doesn't match invoice total (₹{invoice_total:.2f})"
                    all_issues.append(issue)
                    print_check("Line Items Math", False, issue + " (Note: tax may be separate)")
                else:
                    pass_count += 1
                    print_check("Line Items Math", True, "Totals match within tolerance")
        else:
            print("⚠️  No line items found")
            print_check("Line Items Math", True, "No line items (skipped)")
            pass_count += 1
        
        # ===== CHECK 4: Currency =====
        check_count += 1
        print(f"\n[{check_count}/4] Currency Check")
        print("-" * 60)
        
        print(f"Currency: '{invoice.currency}'")
        
        if not invoice.currency or invoice.currency.strip() == "":
            issue = "Currency not specified"
            all_issues.append(issue)
            print_check("Currency", False, issue)
        else:
            pass_count += 1
            print_check("Currency", True, f"Currency specified: {invoice.currency}")
        
        # ===== SUMMARY =====
        print_header("SUMMARY")
        print(f"\nTotal Checks: {check_count}")
        print(f"Passed: {pass_count}")
        print(f"Failed: {check_count - pass_count}")
        print(f"Issues Found: {len(all_issues)}")
        
        if all_issues:
            print("\n❌ ISSUES DETECTED:")
            for idx, issue in enumerate(all_issues, 1):
                print(f"  {idx}. {issue}")
            
            # Determine severity
            critical_keywords = ["Missing required fields", "Low OCR confidence"]
            has_critical = any(keyword in issue for issue in all_issues for keyword in critical_keywords)
            
            if has_critical:
                print("\n🔴 SEVERITY: CRITICAL")
                print("   Recommendation: Thorough review required")
            else:
                print("\n🟡 SEVERITY: WARNING")
                print("   Recommendation: Verify accuracy before proceeding")
        else:
            print("\n✅ ALL CHECKS PASSED")
            print("   Invoice looks good - ready for approval")
        
        print("\n" + "=" * 60 + "\n")
        
    except Exception as e:
        print(f"\n❌ Error during check: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python debug/check_invoice_accuracy.py <invoice_number>")
        print("  python debug/check_invoice_accuracy.py --id <invoice_id>")
        print("\nExamples:")
        print("  python debug/check_invoice_accuracy.py INV-002")
        print("  python debug/check_invoice_accuracy.py --id 123e4567-e89b-12d3-a456-426614174000")
        sys.exit(1)
    
    if sys.argv[1] == "--id":
        if len(sys.argv) < 3:
            print("❌ Error: Provide invoice ID after --id")
            sys.exit(1)
        check_invoice_accuracy(invoice_id=sys.argv[2])
    else:
        check_invoice_accuracy(invoice_number=sys.argv[1])
