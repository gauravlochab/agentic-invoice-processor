"""add contract matching fields

Revision ID: 005
Revises: 004
Create Date: 2025-11-25

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

# revision identifiers
revision = '005'
down_revision = '004'
branch_labels = None
depends_on = None


def upgrade():
    # Add contract matching fields to invoices table
    op.add_column('invoices', sa.Column('contract_id', UUID(as_uuid=True), nullable=True))
    op.add_column('invoices', sa.Column('match_score', sa.Numeric(), nullable=True))
    op.add_column('invoices', sa.Column('discrepancies', JSONB(), nullable=True))
    
    # Add foreign key constraint for contract_id
    op.create_foreign_key(
        'fk_invoices_contract_id',
        'invoices',
        'contracts',
        ['contract_id'],
        ['id']
    )


def downgrade():
    # Drop foreign key constraint
    op.drop_constraint('fk_invoices_contract_id', 'invoices', type_='foreignkey')
    
    # Drop columns
    op.drop_column('invoices', 'discrepancies')
    op.drop_column('invoices', 'match_score')
    op.drop_column('invoices', 'contract_id')
