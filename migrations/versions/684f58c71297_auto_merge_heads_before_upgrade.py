"""Auto-merge heads before upgrade

Revision ID: 684f58c71297
Revises: a9b1c2d3e4f5, f2e3d4c5b6a7
Create Date: 2025-09-10 08:11:53.698291

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '684f58c71297'
down_revision = ('a9b1c2d3e4f5', 'f2e3d4c5b6a7')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
