"""merge heads for photo_filename

Revision ID: 5357ecb36d03
Revises: a58fff18b2e2, d3f1a2b4c6d7
Create Date: 2025-09-03 10:26:14.486797

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '5357ecb36d03'
down_revision = ('a58fff18b2e2', 'd3f1a2b4c6d7')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
