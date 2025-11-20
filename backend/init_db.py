"""
Initialize database with all tables using SQLAlchemy models.
Run: DATABASE_URL="postgresql://postgres:postgres@localhost:5433/invoice_agent" python init_db.py
"""
import os
import sys

# Set DATABASE_URL before importing app
os.environ["DATABASE_URL"] = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5433/invoice_agent")
os.environ["OPENAI_API_KEY"] = os.getenv("OPENAI_API_KEY", "sk-dummy-for-init")

from app.db.base import Base, engine
from app.db.models import (
    User, InvoiceDocument, Invoice, InvoiceLineItem,
    Contract, InvoiceReview, InvoiceStatusLog, Export
)

print(f"Initializing database: {os.environ['DATABASE_URL']}\n")

try:
    # Drop all tables (fresh start)
    print("Dropping existing tables...")
    Base.metadata.drop_all(bind=engine)
    print("✓ Dropped existing tables\n")
    
    # Create all tables
    print("Creating all tables from SQLAlchemy models...")
    Base.metadata.create_all(bind=engine)
    print("✓ Created all tables\n")
    
    # Verify tables
    from sqlalchemy import inspect
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    
    expected_tables = [
        'users', 'invoice_documents', 'invoices', 'invoice_line_items',
        'contracts', 'invoice_reviews', 'invoice_status_log', 'exports'
    ]
    
    print(f"✅ {len(tables)}/8 tables created:")
    for table in expected_tables:
        if table in tables:
            print(f"  ✓ {table}")
        else:
            print(f"  ✗ {table} MISSING")
    
    print("\n✅ Database initialization complete!")
    print("\nNext steps:")
    print("1. Run: DATABASE_URL='postgresql://postgres:postgres@localhost:5433/invoice_agent' python create_test_user.py")
    print("2. Start API: DATABASE_URL='postgresql://postgres:postgres@localhost:5433/invoice_agent' uvicorn app.main:app --reload")
    
except Exception as e:
    print(f"❌ Error: {e}")
    sys.exit(1)
