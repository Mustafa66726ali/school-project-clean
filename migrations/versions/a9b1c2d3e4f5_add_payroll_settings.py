"""
Add payroll settings fields to school_settings

Revision ID: a9b1c2d3e4f5
Revises: worker_finance_20250908
Create Date: 2025-09-08 21:36:00
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'a9b1c2d3e4f5'
down_revision = 'worker_finance_20250908'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('school_settings', sa.Column('payroll_cycle_days', sa.Integer(), nullable=True))
    op.add_column('school_settings', sa.Column('payroll_last_distributed_at', sa.DateTime(), nullable=True))


def downgrade():
    with op.batch_alter_table('school_settings') as batch_op:
        batch_op.drop_column('payroll_last_distributed_at')
        batch_op.drop_column('payroll_cycle_days')
