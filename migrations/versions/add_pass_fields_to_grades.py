"""
add pass/evaluation fields to grades

Revision ID: g1h2i3j4k5l6
Revises: 684f58c71297
Create Date: 2025-09-10 05:21:00.000000
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'g1h2i3j4k5l6'
down_revision = '684f58c71297'
branch_labels = None
depends_on = None

def upgrade():
    with op.batch_alter_table('grades') as batch_op:
        batch_op.add_column(sa.Column('min_required', sa.Float(), nullable=True))
        batch_op.add_column(sa.Column('pass_status', sa.String(length=10), nullable=True))
        batch_op.add_column(sa.Column('evaluation', sa.String(length=20), nullable=True))


def downgrade():
    with op.batch_alter_table('grades') as batch_op:
        batch_op.drop_column('evaluation')
        batch_op.drop_column('pass_status')
        batch_op.drop_column('min_required')
