"""
SQLAlchemy ORM models.
TODO(ai): Implement all tables as per DDL in playbook (Phase 0).
"""
from sqlalchemy import Column, String, Text, DateTime, Numeric, Date, ForeignKey, CheckConstraint, Integer
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid

from app.db.base import Base


class User(Base):
    """
    Users table.
    TODO(ai): Add Alembic migration for this model (Phase 0).
    """
    __tablename__ = "users"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(Text, unique=True, nullable=False)
    name = Column(Text)
    hashed_password = Column(Text)
    role = Column(Text, CheckConstraint("role IN ('accuracy','compliance','senior','admin')"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class InvoiceDocument(Base):
    """
    Raw invoice documents table.
    TODO(ai): Add Alembic migration for this model (Phase 0).
    """
    __tablename__ = "invoice_documents"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source = Column(Text, nullable=False)  # gmail|outlook|gdrive|s3|upload
    file_key = Column(Text, nullable=False)
    content_type = Column(Text)
    sha256 = Column(Text, unique=True, nullable=False)
    status = Column(Text, nullable=False)  # RECEIVED|OCR_DONE|EXTRACTED|VALIDATED|...
    ocr_confidence = Column(Numeric)
    extracted_json = Column(JSONB)
    error = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Invoice(Base):
    """
    Canonical invoice table.
    TODO(ai): Add Alembic migration for this model (Phase 0).
    """
    __tablename__ = "invoices"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("invoice_documents.id", ondelete="CASCADE"))
    vendor_name = Column(Text)
    vendor_id = Column(UUID(as_uuid=True))
    invoice_number = Column(Text)
    invoice_date = Column(Date)
    currency = Column(Text)
    subtotal = Column(Numeric)
    tax = Column(Numeric)
    total = Column(Numeric)
    due_date = Column(Date)
    purchase_order = Column(Text)
    payment_terms = Column(Text)
    purpose_summary = Column(String(50))  # AI-generated 3-4 word summary of invoice purpose
    status = Column(Text, nullable=False)  # EXTRACTED|PENDING_ACCURACY|PENDING_COMPLIANCE|APPROVED|REJECTED|PENDING_SENIOR_REVIEW
    assigned_user = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    # Contract matching fields
    contract_id = Column(UUID(as_uuid=True), ForeignKey("contracts.id"))
    match_score = Column(Numeric)
    discrepancies = Column(JSONB)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    line_items = relationship("InvoiceLineItem", back_populates="invoice", cascade="all, delete-orphan")


class InvoiceLineItem(Base):
    """
    Invoice line items table.
    TODO(ai): Add Alembic migration for this model (Phase 0).
    """
    __tablename__ = "invoice_line_items"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id = Column(UUID(as_uuid=True), ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False)
    description = Column(Text)
    quantity = Column(Numeric)
    unit_price = Column(Numeric)
    amount = Column(Numeric)
    tax_rate = Column(Numeric)
    
    # Relationships
    invoice = relationship("Invoice", back_populates="line_items")


class Contract(Base):
    """
    Contracts table.
    TODO(ai): Add Alembic migration for this model (Phase 0).
    """
    __tablename__ = "contracts"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    vendor_name = Column(Text)
    vendor_id = Column(UUID(as_uuid=True))
    start_date = Column(Date)
    end_date = Column(Date)
    currency = Column(Text)
    file_key = Column(Text)
    parsed_terms = Column(JSONB)
    extraction_confidence = Column(Numeric, default=0.0)
    last_reviewed_date = Column(DateTime)
    review_status = Column(Text, default='extracted')  # 'extracted', 'reviewed', 'approved'
    created_at = Column(DateTime, default=datetime.utcnow)


class InvoiceReview(Base):
    """
    Invoice reviews and corrections table.
    TODO(ai): Add Alembic migration for this model (Phase 0).
    """
    __tablename__ = "invoice_reviews"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id = Column(UUID(as_uuid=True), ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False)
    reviewer_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    stage = Column(Text, CheckConstraint("stage IN ('accuracy','compliance','senior')"))
    action = Column(Text, CheckConstraint("action IN ('approve','reject','escalate','correct')"))
    comment = Column(Text)
    before_json = Column(JSONB)
    after_json = Column(JSONB)
    created_at = Column(DateTime, default=datetime.utcnow)


class InvoiceStatusLog(Base):
    """
    Invoice status change audit log.
    TODO(ai): Add Alembic migration for this model (Phase 0).
    """
    __tablename__ = "invoice_status_log"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id = Column(UUID(as_uuid=True), ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False)
    old_status = Column(Text)
    new_status = Column(Text)
    actor = Column(Text)  # system|user:<id>
    created_at = Column(DateTime, default=datetime.utcnow)


class Export(Base):
    """
    Approved invoice exports table.
    TODO(ai): Add Alembic migration for this model (Phase 0).
    """
    __tablename__ = "exports"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id = Column(UUID(as_uuid=True), ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False)
    payload = Column(JSONB)
    sent_at = Column(DateTime)


class ChatSession(Base):
    """
    Chat sessions table for persistent conversation management.
    """
    __tablename__ = "chat_sessions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(Text, nullable=False, default="New Conversation")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    messages = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan")
    user = relationship("User")


class ChatMessage(Base):
    """
    Chat messages table for storing conversation history.
    """
    __tablename__ = "chat_messages"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(UUID(as_uuid=True), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False)
    role = Column(Text, CheckConstraint("role IN ('user', 'assistant')"), nullable=False)
    content = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    message_metadata = Column(JSONB)
    
    # Relationships
    session = relationship("ChatSession", back_populates="messages")


class EmailIngestionLog(Base):
    """
    Track processed emails for audit and deduplication.
    Records email metadata and processing status for each email ingested.
    """
    __tablename__ = "email_ingestion_logs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    message_id = Column(Text, unique=True, nullable=False)  # Provider's unique message ID
    provider = Column(Text, CheckConstraint("provider IN ('gmail', 'outlook')"), nullable=False)
    sender = Column(Text)
    subject = Column(Text)
    received_date = Column(DateTime)
    attachment_count = Column(Integer, default=0)
    processed_count = Column(Integer, default=0)
    status = Column(
        Text, 
        CheckConstraint("status IN ('pending', 'processing', 'completed', 'failed', 'skipped')"),
        nullable=False,
        default='pending'
    )
    error_message = Column(Text)
    document_ids = Column(JSONB)  # Array of created document UUIDs
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
