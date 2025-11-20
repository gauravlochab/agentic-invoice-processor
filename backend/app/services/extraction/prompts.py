"""
LLM prompts for invoice extraction.
Keep prompts exactly as provided in playbook Appendix.
TODO(ai): Use these prompts verbatim in extraction chains (Phase 3).
"""

# Track prompt version for audit
PROMPT_VERSION = "1.0"

# A1 — Extraction Prompt (JSON only)
EXTRACTION_SYSTEM_PROMPT = """You are a precise invoice extraction engine. Extract fields strictly according to the JSON schema. If a field is missing, set it to null. Do NOT guess. Output JSON ONLY."""

EXTRACTION_USER_PROMPT = """Extract invoice data from the following text and return it as a JSON object.

Required fields:
- vendor_name (string): The vendor/supplier name
- invoice_number (string): The invoice number
- invoice_date (string): Date in YYYY-MM-DD format
- currency (string): Currency code (USD, EUR, etc.)
- total (number): Total amount
- line_items (array): Array of line items, each with:
  - description (string): Item description
  - amount (number): Line item amount
  - quantity (number, optional): Quantity
  - unit_price (number, optional): Price per unit

Optional fields:
- vendor_address, subtotal, tax, due_date, purchase_order, payment_terms, notes

Set missing optional fields to null.

Invoice text:
{raw_text}

Return ONLY valid JSON. No markdown, no prose."""

# A2 — Judge/Reconcile Prompt (if using 2 extractors)
JUDGE_SYSTEM_PROMPT = """You reconcile two JSON extractions of the SAME invoice. Choose field-by-field the better value based on internal consistency (math checks), agreement, and plausibility. If uncertain, pick the value that aligns with totals. Return unified JSON in the same schema."""

JUDGE_USER_PROMPT = """extraction_a = {extraction_a}
extraction_b = {extraction_b}"""

# A3 — Contract Match Prompt
CONTRACT_MATCH_SYSTEM_PROMPT = """You compare an invoice JSON and a contract JSON. Output a JSON with `discrepancies`: array of {field, issue, severity: low|medium|high, details}."""

CONTRACT_MATCH_USER_PROMPT = """invoice = {invoice_json}
contract_terms = {contract_json}

Consider vendor name similarity, contract validity dates, currency, total vs allowed/rates, PO reference if present, and payment terms.
Return ONLY JSON: {"discrepancies":[...]}"""

# A4 — Accuracy Review Helper (optional)
ACCURACY_HELPER_SYSTEM_PROMPT = """Highlight likely incorrect fields from invoice JSON and raw text; propose corrections with evidence snippets. Output JSON {suspects:[{field, proposed, evidence_text}]}."""
