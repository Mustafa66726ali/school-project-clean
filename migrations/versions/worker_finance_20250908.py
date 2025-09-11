"""add worker finance and budget tables

Revision ID: worker_finance_20250908
Revises: fd1a7ae78e47
Create Date: 2025-09-08 18:05:00

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'worker_finance_20250908'
down_revision = 'fd1a7ae78e47'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('school_settings', sa.Column('payroll_cycle_days', sa.Integer(), nullable=True))
    op.add_column('school_settings', sa.Column('payroll_last_distributed_at', sa.DateTime(), nullable=True))

    op.create_table(
        'school_budget',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('available_amount', sa.Numeric(12,2), nullable=False, server_default='0'),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
    )

    op.create_table(
        'budget_ledger',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('ref_type', sa.String(50), nullable=False),
        sa.Column('ref_id', sa.Integer(), nullable=True),
        sa.Column('amount', sa.Numeric(12,2), nullable=False),
        sa.Column('note', sa.String(255), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
    )

    op.create_table(
        'worker_advances',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('worker_id', sa.Integer(), sa.ForeignKey('workers.id', ondelete='CASCADE'), nullable=False),
        sa.Column('amount', sa.Numeric(12,2), nullable=False),
        sa.Column('given_at', sa.DateTime(), nullable=False),
        sa.Column('settled', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('note', sa.String(255), nullable=True),
    )

    op.create_table(
        'worker_bonuses',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('worker_id', sa.Integer(), sa.ForeignKey('workers.id', ondelete='CASCADE'), nullable=False),
        sa.Column('amount', sa.Numeric(12,2), nullable=False),
        sa.Column('reason', sa.String(255), nullable=True),
        sa.Column('given_at', sa.DateTime(), nullable=False),
    )

    op.create_table(
        'worker_salary_payments',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('worker_id', sa.Integer(), sa.ForeignKey('workers.id', ondelete='CASCADE'), nullable=False),
        sa.Column('base_salary', sa.Numeric(12,2), nullable=False),
        sa.Column('advances_deducted', sa.Numeric(12,2), nullable=False, server_default='0'),
        sa.Column('bonuses_added', sa.Numeric(12,2), nullable=False, server_default='0'),
        sa.Column('net_paid', sa.Numeric(12,2), nullable=False),
        sa.Column('paid_at', sa.DateTime(), nullable=False),
        sa.Column('note', sa.String(255), nullable=True),
    )


def downgrade():
    op.drop_table('worker_salary_payments')
    op.drop_table('worker_bonuses')
    op.drop_table('worker_advances')
    op.drop_table('budget_ledger')
    op.drop_table('school_budget')
