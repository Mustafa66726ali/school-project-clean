"""merge heads before online_registration

Revision ID: fddc95d78442
Revises: 5b23e6ee0b70, a1b2onreg20250906
Create Date: 2025-09-06 12:55:18.866083

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'fddc95d78442'
down_revision = ('5b23e6ee0b70', 'a1b2onreg20250906')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
