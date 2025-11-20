"""
Workflow actions for persist/notify/assign.
TODO(ai): Implement workflow action helpers (Phase 3-8).
"""
from typing import Dict
import uuid

# TODO(ai): Import DB models and session
# TODO(ai): Import notification service


def persist_invoice(document_id: str, extracted_data: Dict) -> uuid.UUID:
    """
    Persist extracted invoice to database.
    TODO(ai): Save invoice and line items to DB (Phase 3).
    """
    # TODO(ai): Create invoice record
    # TODO(ai): Create line item records
    # TODO(ai): Update document status
    # TODO(ai): Create status log entry
    raise NotImplementedError("Persist not implemented")


def assign_to_queue(invoice_id: uuid.UUID, stage: str):
    """
    Assign invoice to review queue.
    TODO(ai): Update invoice status for queue assignment (Phase 5-6).
    """
    # TODO(ai): Update invoice status (PENDING_ACCURACY, PENDING_COMPLIANCE, etc.)
    # TODO(ai): Clear assigned_user
    # TODO(ai): Log status change
    raise NotImplementedError("Queue assignment not implemented")


def notify_reviewers(invoice_id: uuid.UUID, stage: str):
    """
    Notify reviewers about new invoice.
    TODO(ai): Send notifications via email/Slack (Phase 8).
    """
    # TODO(ai): Get reviewers for stage
    # TODO(ai): Send notification
    pass


def export_approved_invoice(invoice_id: uuid.UUID):
    """
    Export approved invoice to exports table.
    TODO(ai): Create export record (Phase 8).
    """
    # TODO(ai): Fetch invoice with all details
    # TODO(ai): Build export payload
    # TODO(ai): Create export record
    # TODO(ai): Send to ERP (stub)
    raise NotImplementedError("Export not implemented")
