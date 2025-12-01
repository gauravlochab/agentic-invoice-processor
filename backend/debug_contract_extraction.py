#!/usr/bin/env python3
"""
Debug contract extraction to see what's going wrong.
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Load environment variables from ops/.env
from dotenv import load_dotenv
env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ops', '.env')
load_dotenv(dotenv_path=env_path)
print(f"Loading .env from: {env_path}")
print(f"OPENAI_API_KEY loaded: {'Yes' if os.getenv('OPENAI_API_KEY') else 'No'}")
print()

from app.services.contracts.parser import contract_parser
from app.services.ocr.ocr import ocr_service
import json


def debug_contract_extraction(contract_path: str):
    """Debug contract extraction step by step."""
    
    print("=" * 80)
    print("CONTRACT EXTRACTION DEBUG")
    print("=" * 80)
    
    # Read the PDF
    with open(contract_path, 'rb') as f:
        pdf_bytes = f.read()
    
    print(f"\n📄 PDF Size: {len(pdf_bytes)} bytes")
    
    # Step 1: OCR/Text Extraction
    print("\n" + "=" * 80)
    print("STEP 1: TEXT EXTRACTION")
    print("=" * 80)
    
    try:
        ocr_result = ocr_service.extract_text(pdf_bytes, "application/pdf")
        print(f"\nMethod: {ocr_result['method']}")
        print(f"OCR Confidence: {ocr_result['ocr_confidence']}")
        print(f"Text Length: {len(ocr_result['raw_text'])} characters")
        print(f"\nFirst 500 characters:")
        print("-" * 80)
        print(ocr_result['raw_text'][:500])
        print("-" * 80)
    except Exception as e:
        print(f"\n❌ TEXT EXTRACTION FAILED: {e}")
        return
    
    # Step 2: LLM Raw Response
    print("\n" + "=" * 80)
    print("STEP 2: LLM RAW RESPONSE")
    print("=" * 80)
    
    try:
        from langchain_core.messages import SystemMessage, HumanMessage
        from app.services.extraction.prompts import CONTRACT_PARSE_SYSTEM_PROMPT, CONTRACT_PARSE_USER_PROMPT
        
        system_message = SystemMessage(content=CONTRACT_PARSE_SYSTEM_PROMPT)
        user_message = HumanMessage(content=CONTRACT_PARSE_USER_PROMPT.format(raw_text=ocr_result['raw_text']))
        
        print("\nCalling LLM...")
        response = contract_parser.llm.invoke([system_message, user_message])
        response_text = response.content.strip()
        
        print(f"\nLLM Response (first 1000 chars):")
        print("-" * 80)
        print(response_text[:1000])
        print("-" * 80)
        
        # Try to parse JSON
        try:
            parsed_json = contract_parser._extract_json_from_response(response_text)
            print("\n✓ JSON parsed successfully")
            print("\nExtracted fields:")
            for key in parsed_json.keys():
                value = parsed_json[key]
                if isinstance(value, (list, dict)):
                    print(f"  - {key}: {type(value).__name__} with {len(value) if isinstance(value, (list, dict)) else 0} items")
                else:
                    print(f"  - {key}: {value}")
        except Exception as json_error:
            print(f"\n❌ JSON Parsing Failed: {json_error}")
            print(f"\nFull response:\n{response_text}")
        
    except Exception as e:
        print(f"\n❌ LLM Call Failed: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Step 3: Full Parsing with Validation
    print("\n" + "=" * 80)
    print("STEP 3: FULL PARSING WITH VALIDATION")
    print("=" * 80)
    
    try:
        parse_result = contract_parser.parse_contract(pdf_bytes, "application/pdf")
        
        print(f"\nExtraction Confidence: {parse_result['confidence']}")
        print(f"\nFinal Parsed Terms:")
        print(json.dumps(parse_result['parsed_terms'], indent=2))
        
    except Exception as e:
        print(f"\n❌ FULL PARSING FAILED: {e}")
        import traceback
        traceback.print_exc()
        return
    
    print("\n" + "=" * 80)
    print("✅ EXTRACTION COMPLETED")
    print("=" * 80)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python debug_contract_extraction.py <path_to_contract_pdf>")
        sys.exit(1)
    
    debug_contract_extraction(sys.argv[1])
