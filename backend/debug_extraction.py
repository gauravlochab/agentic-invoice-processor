#!/usr/bin/env python3
"""
Debug script to see what GPT-4 is actually returning for extraction.
"""
import os
import sys

# Set environment variables
os.environ['DATABASE_URL'] = 'postgresql://postgres:postgres@localhost:5433/invoice_agent'
os.environ['OPENAI_API_KEY'] = 'REDACTED_OPENAI_KEY'

sys.path.insert(0, '/Users/gauravlochab/Agentic_Invoice_system/backend')

from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from app.services.extraction.prompts import EXTRACTION_SYSTEM_PROMPT, EXTRACTION_USER_PROMPT

# Sample invoice text
sample_text = """
INVOICE

Bill To:                         From:
Acme Corp                        Tech Solutions Inc
123 Main St                      456 Tech Blvd
New York, NY 10001              San Francisco, CA 94102

Invoice #: INV-2024-001
Date: 2024-01-15
Due Date: 2024-02-15

Item                    Qty    Unit Price    Amount
Web Development         40     $150.00       $6,000.00
Consulting              20     $200.00       $4,000.00

                        Subtotal:  $10,000.00
                        Tax (8%):  $   800.00
                        TOTAL:     $10,800.00

Payment Terms: Net 30
"""

print("=" * 70)
print("🔍 DEBUG: Testing GPT-4 Extraction")
print("=" * 70)

# Initialize LLM
llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

# Create prompt
prompt = ChatPromptTemplate.from_messages([
    ("system", EXTRACTION_SYSTEM_PROMPT),
    ("user", EXTRACTION_USER_PROMPT)
])

# Build and send request
messages = prompt.format_messages(raw_text=sample_text)
print("\n📤 Sending to GPT-4...")
response = llm.invoke(messages)
response_text = response.content.strip()

print("\n📥 RAW GPT-4 RESPONSE:")
print("-" * 70)
print(response_text)
print("-" * 70)

# Try to parse it
print("\n🔧 Attempting to parse...")
import json
import re

# Method 1: Direct parse
print("\n1️⃣ Direct JSON parse:")
try:
    parsed = json.loads(response_text)
    print(f"   ✅ SUCCESS: {type(parsed)}")
    print(f"   Keys: {list(parsed.keys())}")
except json.JSONDecodeError as e:
    print(f"   ❌ FAILED: {e}")

# Method 2: Extract from markdown
print("\n2️⃣ Markdown code block extraction:")
json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', response_text, re.DOTALL)
if json_match:
    try:
        parsed = json.loads(json_match.group(1))
        print(f"   ✅ SUCCESS: {type(parsed)}")
        print(f"   Keys: {list(parsed.keys())}")
    except json.JSONDecodeError as e:
        print(f"   ❌ FAILED: {e}")
else:
    print("   ⚠️  No markdown block found")

# Method 3: Find JSON objects
print("\n3️⃣ Finding all JSON objects:")
json_objects = re.findall(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', response_text, re.DOTALL)
print(f"   Found {len(json_objects)} JSON-like objects")
for i, obj_str in enumerate(json_objects[:3], 1):  # Show first 3
    print(f"\n   Object {i} (first 200 chars):")
    print(f"   {obj_str[:200]}...")
    try:
        parsed = json.loads(obj_str)
        print(f"   ✅ Parseable! Type: {type(parsed)}")
        if isinstance(parsed, dict):
            print(f"   Keys: {list(parsed.keys())[:10]}")
    except json.JSONDecodeError as e:
        print(f"   ❌ Not parseable: {str(e)[:50]}")

print("\n" + "=" * 70)
print("✨ Debug complete!")
print("=" * 70)
