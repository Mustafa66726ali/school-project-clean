"""
add min/max marks to exam_schedules

Revision ID: f2e3d4c5b6a7
Revises: 1258e4f0335a
Create Date: 2025-09-10 05:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'f2e3d4c5b6a7'
down_revision = '1258e4f0335a'
branch_labels = None
depends_on = None

def upgrade():
    with op.batch_alter_table('exam_schedules') as batch_op:
        batch_op.add_column(sa.Column('min_mark', sa.Numeric(5, 2), nullable=True))
        batch_op.add_column(sa.Column('max_mark', sa.Numeric(5, 2), nullable=True))


def downgrade():
    with op.batch_alter_table('exam_schedules') as batch_op:
        batch_op.drop_column('max_mark')
        batch_op.drop_column('min_mark')
