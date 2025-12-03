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
- vendor_name (string): The SERVICE PROVIDER/SELLER name (who is providing services/goods and issuing the invoice)
  CRITICAL: This is the person/company PROVIDING services, NOT the customer being billed
  Look for: Top of invoice header, "FROM:", "INVOICE FROM:", individual names at top, contractor names
  For consultant/freelancer invoices: Extract the individual's or firm's name (e.g., "Gaurav", "ABC Consulting")
  Do NOT extract the "SOLD TO" or "BILL TO" company - that is the CUSTOMER, not the vendor
- invoice_number (string): The invoice number
- invoice_date (string): Date in YYYY-MM-DD format
- currency (string): Currency code (USD, EUR, INR, etc.)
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

CRITICAL EXTRACTION RULES:
1. vendor_name = The person/company PROVIDING services (at the TOP or "FROM" section)
2. For consultant/freelancer invoices, the individual consultant IS the vendor
3. Do NOT confuse with "SOLD TO" or "BILL TO" - that is the CUSTOMER receiving services
4. Example structure:
   - TOP: "Gaurav" (consultant) ← This is the VENDOR
   - "SOLD TO: ABC Company" ← This is the CUSTOMER
5. Convert dates to YYYY-MM-DD format (e.g., "01-12-25" → "2025-12-01")
6. For dates like "DD-MM-YY", assume 20YY for year (e.g., "01-12-25" → "2025-12-01")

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

CONTRACT_PARSE_USER_PROMPT = """Extract contract terms from the following contract text and return it as a FLAT JSON object (no nested sections).

Return a flat JSON with these fields at the top level:
- vendor_name (string): The SERVICE PROVIDER/CONTRACTOR name (who will provide services)
  CRITICAL: Extract the person/company PROVIDING services (CONTRACTOR), NOT the client receiving them
  Example: If contract shows "Client: RJT Compusolutions" and "Contractor: Gaurav", extract "Gaurav"
  For consultant contracts: Extract the individual consultant's name (e.g., "Gaurav", "John Doe")
  Do NOT extract the "Client" or "Company receiving services" - that is the CUSTOMER, not the vendor
- start_date (string): Contract effective/start date in YYYY-MM-DD format
  Look for: "Effective Date", "Start Date", "Agreement Date", signature dates
  Convert to YYYY-MM-DD (e.g., "19 August 2024" → "2024-08-19")
- end_date (string): Contract expiration/end date in YYYY-MM-DD format
  If contract says "Not specified", "Indefinite", "Until terminated", set to null
  Otherwise convert to YYYY-MM-DD
- currency (string): Currency code (USD, EUR, GBP, INR, etc.)
  Look in payment rate section, invoice cycle details, or financial terms
- contract_number (string, optional): Contract reference or agreement number
  Look for: "REF", "Agreement #", "Contract ID" in header
- contract_value (number, optional): Total contract value if specified

Financial Terms (Required):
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
- billing_frequency (string): One of "monthly", "quarterly", "annual", "as-needed"

Service Coverage (Required):
- covered_services (array of strings): List of services covered by the contract
- scope_of_work (string, optional): High-level description of work scope
- deliverables (array of strings, optional): Specific deliverables required

Volume & Limits (Optional):
- volume_discounts (array): Volume discount tiers with:
  - threshold_amount (number): Amount threshold for discount
  - discount_percent (number): Discount percentage at this tier
- max_monthly_amount (number): Maximum monthly billing cap
- max_annual_amount (number): Maximum annual billing cap

Contract Management (Optional):
- auto_renewal (boolean): Whether contract auto-renews (default: false)
- renewal_terms (string): Details about renewal process
- notice_period_days (integer): Notice period required for termination
- termination_clauses (string): Conditions for early termination
- penalties (string): Penalty clauses for contract breach
- sla_terms (string): Service Level Agreement commitments
- special_terms (string): Any other special conditions or notes

Contract text:
{raw_text}

Important extraction rules:
1. ALWAYS extract vendor_name, start_date, end_date, and currency from the contract header/signature pages
2. For dates, convert to YYYY-MM-DD format (e.g., "January 1, 2024" → "2024-01-01")
3. Extract ALL service rates mentioned, including one-time fees, recurring charges, and hourly rates
4. Parse payment terms carefully (e.g., "Net 30" → net_days: 30, "2/10 Net 30" → discount_percent: 2, discount_days: 10, net_days: 30)
5. List all services explicitly mentioned in scope or schedule sections
6. Identify billing frequency from text (look for "monthly invoice", "quarterly billing", etc.)
7. Extract volume discounts from tiered pricing tables
8. Look for caps or limits on total amounts (monthly, annual, or per-service)
9. Check signature pages and appendices for auto-renewal and termination clauses
10. Extract SLA commitments if present (response times, uptime guarantees, etc.)
11. Identify any penalty or liquidated damages clauses
12. Capture contract number from header or footer

CRITICAL FORMAT REQUIREMENTS:
- Return a SINGLE FLAT JSON object
- ALL fields must be at the TOP LEVEL (not nested in subsections)
- DO NOT create sections like "core_contract_metadata", "financial_terms", "service_coverage", etc.
- vendor_name, start_date, currency, service_rates, payment_terms, etc. should all be direct properties of the main JSON object
- If you see labels like "Core Contract Metadata" or "Financial Terms" in this prompt, those are just organizational headers for YOU to read - do NOT use them as JSON keys

Return ONLY valid JSON. No markdown, no prose, no explanatory text."""
