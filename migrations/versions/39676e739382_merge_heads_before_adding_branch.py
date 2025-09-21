"""merge heads before adding branch

Revision ID: 39676e739382
Revises: add_branch_table_and_fk, f7a1c2b3d4e5
Create Date: 2025-09-16 10:14:41.768407

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '39676e739382'
down_revision = ('add_branch_table_and_fk', 'f7a1c2b3d4e5')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
