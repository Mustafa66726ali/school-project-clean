"""merge heads before scale

Revision ID: 5b23e6ee0b70
Revises: 5357ecb36d03, scale_emp_salaries_x1000
Create Date: 2025-09-04 11:06:41.258089

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '5b23e6ee0b70'
down_revision = ('5357ecb36d03', 'scale_emp_salaries_x1000')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
