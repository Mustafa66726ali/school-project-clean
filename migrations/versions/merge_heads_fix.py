"""merge multiple heads

Revision ID: merge_heads_fix
Revises: a2c3d4e5f6, f1a2b3c4d5e6, create_advanced_notifications
Create Date: 2025-09-01 11:56:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'merge_heads_fix'
down_revision = ('a2c3d4e5f6', 'f1a2b3c4d5e6', 'create_advanced_notifications')
branch_labels = None
depends_on = None


def upgrade():
    # This is a merge migration, no schema changes
    pass


def downgrade():
    # This is a merge migration, no schema changes
    pass
