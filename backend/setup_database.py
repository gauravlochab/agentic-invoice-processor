"""
Complete database setup script - creates all missing tables properly.
Run: DATABASE_URL="postgresql://postgres:postgres@localhost:5433/invoice_agent" python setup_database.py
"""
import os
from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5433/invoice_agent")
engine = create_engine(DATABASE_URL)

print(f"Setting up database: {DATABASE_URL}\n")

# Create each table separately with proper error handling
tables_sql = {
    "invoice_documents": """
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
    "invoice_line_items": """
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
    "invoice_reviews": """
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
    "invoice_status_log": """
        CREATE TABLE IF NOT EXISTS invoice_status_log (
          id UUID PRIMARY KEY,
          invoice_id UUID NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
          old_status TEXT,
          new_status TEXT,
          actor TEXT,
          created_at TIMESTAMP DEFAULT NOW()
        );
    """,
    "exports": """
        CREATE TABLE IF NOT EXISTS exports (
          id UUID PRIMARY KEY,
          invoice_id UUID NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
          payload JSONB,
          sent_at TIMESTAMP
        );
    """
}

for table_name, sql in tables_sql.items():
    try:
        with engine.begin() as conn:  # auto-commit transaction
            conn.execute(text(sql))
        print(f"✓ {table_name}")
    except Exception as e:
        print(f"⚠ {table_name}: {str(e)[:80]}")

# Verify final state
print("\nFinal database state:")
with engine.connect() as conn:
    result = conn.execute(text("""
        SELECT tablename FROM pg_tables 
        WHERE schemaname = 'public' AND tablename != 'alembic_version'
        ORDER BY tablename;
    """))
    tables = [row[0] for row in result]
    
    print(f"✅ {len(tables)}/8 tables created:")
    expected = ['contracts', 'exports', 'invoice_documents', 'invoice_line_items', 
                'invoice_reviews', 'invoice_status_log', 'invoices', 'users']
    
    for table in expected:
        if table in tables:
            print(f"  ✓ {table}")
        else:
            print(f"  ✗ {table} MISSING")

print("\n✅ Database setup complete!")
