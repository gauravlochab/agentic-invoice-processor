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

# A5 — Contract Term Extraction Prompt
CONTRACT_PARSE_SYSTEM_PROMPT = """You are a precise contract term extraction engine. Extract structured contract terms from contract text strictly according to the JSON schema. If a field is missing or unclear, set it to null or use appropriate defaults. Do NOT guess critical financial details. Output JSON ONLY."""

CONTRACT_PARSE_USER_PROMPT = """Extract contract terms from the following contract text and return it as a JSON object.

Required fields:
- service_rates (array): Array of service rates with:
  - service_name (string): Name of the service
  - rate (number): Rate amount
  - unit (string): Unit of measurement (e.g., "hour", "unit", "project", "month")
  - description (string, optional): Additional details about the service
- payment_terms (object):
  - net_days (integer): Payment due in X days (e.g., Net 30 = 30)
  - discount_percent (number, optional): Early payment discount percentage
  - discount_days (integer, optional): Days for early payment discount
  - late_fee_percent (number, optional): Late fee percentage
- covered_services (array of strings): List of services covered by the contract
- billing_frequency (string): One of "monthly", "quarterly", "annual", "as-needed"

Optional fields:
- volume_discounts (array): Volume discount tiers with:
  - threshold_amount (number): Amount threshold for discount
  - discount_percent (number): Discount percentage at this tier
- max_monthly_amount (number): Maximum monthly billing cap
- max_annual_amount (number): Maximum annual billing cap
- special_terms (string): Any special conditions or notes
- auto_renewal (boolean): Whether contract auto-renews (default: false)
- notice_period_days (integer): Notice period required for termination

Contract text:
{raw_text}

Important extraction rules:
1. For service rates, extract all mentioned services and their pricing
2. Parse payment terms carefully (e.g., "Net 30" → net_days: 30, "2/10 Net 30" → discount_percent: 2, discount_days: 10, net_days: 30)
3. List all services explicitly mentioned as covered
4. Identify billing frequency from text (look for "monthly invoice", "quarterly billing", etc.)
5. Extract volume discounts if tiered pricing is mentioned
6. Look for caps or limits on total amounts
7. Check for auto-renewal and termination notice clauses

Return ONLY valid JSON. No markdown, no prose."""
