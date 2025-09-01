"""merge heads to unify branches

Revision ID: m20250822
Revises: 0cbf6c4cd686, 41c67f2b791e
Create Date: 2025-08-22 09:20:00

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'm20250822'
down_revision = ('0cbf6c4cd686', '41c67f2b791e')
branch_labels = None
depends_on = None

def upgrade():
    pass

def downgrade():
    pass
