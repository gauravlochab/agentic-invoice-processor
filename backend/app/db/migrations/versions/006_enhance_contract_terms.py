"""enhance contract terms

Revision ID: 006
Revises: 005
Create Date: 2025-11-26

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


# revision identifiers, used by Alembic.
revision = '006'
down_revision = '005'
branch_labels = None
depends_on = None


def upgrade():
    # Add extraction_confidence column
    op.add_column('contracts',
        sa.Column('extraction_confidence', sa.Float, nullable=True, server_default='0.0')
    )
    
    # Add last_reviewed_date column
    op.add_column('contracts',
        sa.Column('last_reviewed_date', sa.DateTime(timezone=True), nullable=True)
    )
    
    # Add review_status column
    op.add_column('contracts',
        sa.Column('review_status', sa.String, nullable=True, server_default='extracted')
    )
    
    # Update existing contracts with default values
    op.execute("""
        UPDATE contracts 
        SET extraction_confidence = 0.0,
            review_status = 'extracted'
        WHERE extraction_confidence IS NULL
    """)


def downgrade():
    # Remove added columns
    op.drop_column('contracts', 'review_status')
    op.drop_column('contracts', 'last_reviewed_date')
    op.drop_column('contracts', 'extraction_confidence')
