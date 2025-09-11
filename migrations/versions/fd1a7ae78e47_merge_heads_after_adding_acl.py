"""merge heads after adding ACL

Revision ID: fd1a7ae78e47
Revises: acl_20250907, landing_extend_sections_20250907
Create Date: 2025-09-07 21:41:08.832384

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'fd1a7ae78e47'
down_revision = ('acl_20250907', 'landing_extend_sections_20250907')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
