"""rename escalated to pending senior review

Revision ID: 004_rename_escalated
Revises: 003_add_purpose_summary
Create Date: 2025-01-15 01:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '004'
down_revision = '003'
branch_labels = None
depends_on = None


def upgrade():
    """Rename ESCALATED status to PENDING_SENIOR_REVIEW across all tables."""
    # Update invoices table
    op.execute("""
        UPDATE invoices 
        SET status = 'PENDING_SENIOR_REVIEW' 
        WHERE status = 'ESCALATED'
    """)
    
    # Update invoice_status_log table - old_status column
    op.execute("""
        UPDATE invoice_status_log 
        SET old_status = 'PENDING_SENIOR_REVIEW' 
        WHERE old_status = 'ESCALATED'
    """)
    
    # Update invoice_status_log table - new_status column
    op.execute("""
        UPDATE invoice_status_log 
        SET new_status = 'PENDING_SENIOR_REVIEW' 
        WHERE new_status = 'ESCALATED'
    """)


def downgrade():
    """Revert PENDING_SENIOR_REVIEW back to ESCALATED."""
    # Revert invoices table
    op.execute("""
        UPDATE invoices 
        SET status = 'ESCALATED' 
        WHERE status = 'PENDING_SENIOR_REVIEW'
    """)
    
    # Revert invoice_status_log table - old_status column
    op.execute("""
        UPDATE invoice_status_log 
        SET old_status = 'ESCALATED' 
        WHERE old_status = 'PENDING_SENIOR_REVIEW'
    """)
    
    # Revert invoice_status_log table - new_status column
    op.execute("""
        UPDATE invoice_status_log 
        SET new_status = 'ESCALATED' 
        WHERE new_status = 'PENDING_SENIOR_REVIEW'
    """)
