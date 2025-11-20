"""
Pydantic models for request/response validation.
TODO(ai): Implement all Pydantic schemas for API (Phase 0-6).
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date
from decimal import Decimal
import uuid


# User schemas
class UserBase(BaseModel):
    email: str
    name: Optional[str] = None
    role: str  # accuracy|compliance|senior|admin


class UserCreate(UserBase):
    password: str


class UserOut(UserBase):
    id: uuid.UUID
    created_at: datetime
    
    class Config:
        from_attributes = True


# Invoice Document schemas
class InvoiceDocumentOut(BaseModel):
    id: uuid.UUID
    source: str
    file_key: str
    content_type: Optional[str]
    status: str
    ocr_confidence: Optional[Decimal]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# Line Item schemas
class LineItemBase(BaseModel):
    description: str
    quantity: Optional[Decimal] = None
    unit_price: Optional[Decimal] = None
    amount: Decimal
    tax_rate: Optional[Decimal] = None


class LineItemOut(LineItemBase):
    id: uuid.UUID
    
    class Config:
        from_attributes = True


# Invoice schemas
class InvoiceBase(BaseModel):
    vendor_name: Optional[str] = None
    invoice_number: Optional[str] = None
    invoice_date: Optional[date] = None
    currency: Optional[str] = None
    subtotal: Optional[Decimal] = None
    tax: Optional[Decimal] = None
    total: Optional[Decimal] = None
    due_date: Optional[date] = None
    purchase_order: Optional[str] = None
    payment_terms: Optional[str] = None


class InvoiceOut(InvoiceBase):
    id: uuid.UUID
    document_id: uuid.UUID
    status: str
    assigned_user: Optional[uuid.UUID] = None
    line_items: List[LineItemOut] = []
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# Review schemas
class InvoiceReviewIn(BaseModel):
    comment: Optional[str] = None
    corrections: Optional[dict] = None


class InvoiceReviewOut(BaseModel):
    id: uuid.UUID
    invoice_id: uuid.UUID
    reviewer_id: uuid.UUID
    stage: str
    action: str
    comment: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True


# Contract schemas
class ContractBase(BaseModel):
    vendor_name: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    currency: Optional[str] = None


class ContractOut(ContractBase):
    id: uuid.UUID
    file_key: Optional[str]
    parsed_terms: Optional[dict]
    created_at: datetime
    
    class Config:
        from_attributes = True


# Queue schemas
class QueueNextResponse(BaseModel):
    invoice_id: uuid.UUID


class AssignRequest(BaseModel):
    invoice_id: uuid.UUID


# Upload response
class UploadResponse(BaseModel):
    document_id: uuid.UUID
    message: str = "File uploaded successfully"


# Chat session schemas
class ChatSessionCreate(BaseModel):
    title: Optional[str] = "New Conversation"


class ChatSessionUpdate(BaseModel):
    title: str


class ChatSessionOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: Optional[int] = 0
    last_message_preview: Optional[str] = None

    class Config:
        from_attributes = True


class ChatSessionsResponse(BaseModel):
    sessions: List[ChatSessionOut]
    total: int


# Chat message schemas
class ChatMessageCreate(BaseModel):
    session_id: uuid.UUID
    message: str


class ChatMessageOut(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID
    role: str
    content: str
    timestamp: datetime
    metadata: Optional[dict] = None

    class Config:
        from_attributes = True


class ChatMessagesResponse(BaseModel):
    messages: List[ChatMessageOut]
    session: ChatSessionOut
