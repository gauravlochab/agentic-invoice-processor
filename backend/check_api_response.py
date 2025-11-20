#!/usr/bin/env python3
"""
Quick script to check what the API is returning for invoices
"""
import requests
import json

try:
    print("🔍 Checking API response from http://localhost:8000/api/v1/invoices\n")
    
    response = requests.get('http://localhost:8000/api/v1/invoices')
    
    if response.status_code == 200:
        data = response.json()
        print(f"✅ API returned {len(data)} invoices\n")
        
        if len(data) > 0:
            print("📄 First invoice data:")
            print(json.dumps(data[0], indent=2, default=str))
            print("\n" + "="*60 + "\n")
            
            # Check what fields are present
            print("🔑 Fields present in first invoice:")
            for key, value in data[0].items():
                value_str = str(value)[:50] if value else "None"
                print(f"  - {key}: {value_str}")
            
            print("\n" + "="*60 + "\n")
            
            # Summary of all invoices
            print("📊 Summary of all invoices:")
            for i, inv in enumerate(data[:5], 1):  # Show first 5
                vendor = inv.get('vendor_name', 'Unknown')
                total = inv.get('total', 'N/A')
                date = inv.get('invoice_date', 'N/A')
                status = inv.get('status', 'Unknown')
                print(f"  {i}. Vendor: {vendor}, Amount: {total}, Date: {date}, Status: {status}")
        else:
            print("⚠️  No invoices found in database")
    else:
        print(f"❌ Error: Status {response.status_code}")
        print(response.text)
        
except Exception as e:
    print(f"❌ Error: {e}")
    print("\n💡 Make sure the backend server is running on port 8000")
