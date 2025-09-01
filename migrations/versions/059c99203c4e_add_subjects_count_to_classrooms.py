"""add subjects_count to classrooms

Revision ID: 059c99203c4e
Revises: 980a52bbfcfb
Create Date: 2025-07-18 09:16:51.716857

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '059c99203c4e'
down_revision = '980a52bbfcfb'
branch_labels = None
depends_on = None

def upgrade():
    with op.batch_alter_table('classrooms', schema=None) as batch_op:
        batch_op.add_column(sa.Column('subjects_count', sa.Integer(), nullable=False, server_default='0'))

def downgrade():
    with op.batch_alter_table('classrooms', schema=None) as batch_op:
        batch_op.drop_column('subjects_count')