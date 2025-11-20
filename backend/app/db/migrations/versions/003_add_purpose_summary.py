"""Add purpose_summary field for AI-generated summaries

Revision ID: 003
Revises: 002
Create Date: 2024-11-19

This migration adds a purpose_summary column to store AI-generated
concise summaries (3-4 words) of invoice purposes using GPT-4o-mini.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '003'
down_revision = '002'
branch_labels = None
depends_on = None


def upgrade():
    """Add purpose_summary column to invoices table"""
    op.add_column(
        'invoices',
        sa.Column('purpose_summary', sa.String(50), nullable=True)
    )
    
    # Create index for faster filtering by purpose_summary if needed
    op.create_index(
        'ix_invoices_purpose_summary',
        'invoices',
        ['purpose_summary'],
        unique=False
    )


def downgrade():
    """Remove purpose_summary column"""
    op.drop_index('ix_invoices_purpose_summary', table_name='invoices')
    op.drop_column('invoices', 'purpose_summary')
