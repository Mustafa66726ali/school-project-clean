"""add student photo column

Revision ID: 7f1b2c3d4e5f
Revises: 059c99203c4e
Create Date: 2025-09-01 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '7f1b2c3d4e5f'
down_revision = '059c99203c4e'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('students', sa.Column('photo', sa.String(length=255), nullable=True))


def downgrade():
    op.drop_column('students', 'photo')
