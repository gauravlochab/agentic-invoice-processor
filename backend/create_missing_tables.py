"""
Script to create missing database tables.
Run this with: DATABASE_URL="postgresql://postgres:postgres@localhost:5433/invoice_agent" python create_missing_tables.py
"""
import os
from sqlalchemy import create_engine, text

# Use environment variable or default
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5433/invoice_agent")

engine = create_engine(DATABASE_URL)

# SQL to create missing tables
sql_commands = [
    """
    CREATE TABLE IF NOT EXISTS invoice_documents (
      id UUID PRIMARY KEY,
      source TEXT NOT NULL,
      file_key TEXT NOT NULL,
      content_type TEXT,
      sha256 TEXT UNIQUE NOT NULL,
      status TEXT NOT NULL,
      ocr_confidence NUMERIC,
      extracted_json JSONB,
      error TEXT,
      created_at TIMESTAMP DEFAULT NOW(),
      updated_at TIMESTAMP DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS invoice_line_items (
      id UUID PRIMARY KEY,
      invoice_id UUID NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
      description TEXT,
      quantity NUMERIC,
      unit_price NUMERIC,
      amount NUMERIC,
      tax_rate NUMERIC
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS invoice_reviews (
      id UUID PRIMARY KEY,
      invoice_id UUID NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
      reviewer_id UUID REFERENCES users(id),
      stage TEXT CHECK (stage IN ('accuracy','compliance','senior')),
      action TEXT CHECK (action IN ('approve','reject','escalate','correct')),
      comment TEXT,
      before_json JSONB,
      after_json JSONB,
      created_at TIMESTAMP DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS invoice_status_log (
      id UUID PRIMARY KEY,
      invoice_id UUID NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
      old_status TEXT,
      new_status TEXT,
      actor TEXT,
      created_at TIMESTAMP DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS exports (
      id UUID PRIMARY KEY,
      invoice_id UUID NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
      payload JSONB,
      sent_at TIMESTAMP
    );
    """
]

print(f"Connecting to: {DATABASE_URL}")

with engine.connect() as conn:
    for i, sql in enumerate(sql_commands, 1):
        try:
            conn.execute(text(sql))
            conn.commit()
            print(f"✓ Created table {i}/5")
        except Exception as e:
            print(f"⚠ Table {i} might already exist or error: {str(e)[:100]}")

# Verify all tables
with engine.connect() as conn:
    result = conn.execute(text("""
        SELECT tablename FROM pg_tables 
        WHERE schemaname = 'public' 
        ORDER BY tablename;
    """))
    tables = [row[0] for row in result]
    
    print(f"\n✅ Total tables in database: {len(tables)}")
    for table in tables:
        print(f"  - {table}")

print("\n✓ Database setup complete!")
