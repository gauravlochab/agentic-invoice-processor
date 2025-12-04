"""Add email ingestion log table

Revision ID: 007
Revises: 006
Create Date: 2024-01-15 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '007'
down_revision = '006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create email_ingestion_logs table
    op.create_table(
        'email_ingestion_logs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('message_id', sa.Text(), nullable=False, unique=True),
        sa.Column('provider', sa.Text(), nullable=False),
        sa.Column('sender', sa.Text()),
        sa.Column('subject', sa.Text()),
        sa.Column('received_date', sa.DateTime()),
        sa.Column('attachment_count', sa.Integer(), default=0),
        sa.Column('processed_count', sa.Integer(), default=0),
        sa.Column('status', sa.Text(), nullable=False, default='pending'),
        sa.Column('error_message', sa.Text()),
        sa.Column('document_ids', postgresql.JSONB()),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now(), onupdate=sa.func.now()),
        # Check constraints
        sa.CheckConstraint("provider IN ('gmail', 'outlook')", name='email_ingestion_logs_provider_check'),
        sa.CheckConstraint("status IN ('pending', 'processing', 'completed', 'failed', 'skipped')", name='email_ingestion_logs_status_check'),
    )
    
    # Create index on message_id for fast lookups
    op.create_index('ix_email_ingestion_logs_message_id', 'email_ingestion_logs', ['message_id'])
    
    # Create index on provider and status for filtering
    op.create_index('ix_email_ingestion_logs_provider_status', 'email_ingestion_logs', ['provider', 'status'])
    
    # Create index on created_at for time-based queries
    op.create_index('ix_email_ingestion_logs_created_at', 'email_ingestion_logs', ['created_at'])


def downgrade() -> None:
    # Drop indexes
    op.drop_index('ix_email_ingestion_logs_created_at', table_name='email_ingestion_logs')
    op.drop_index('ix_email_ingestion_logs_provider_status', table_name='email_ingestion_logs')
    op.drop_index('ix_email_ingestion_logs_message_id', table_name='email_ingestion_logs')
    
    # Drop table
    op.drop_table('email_ingestion_logs')
