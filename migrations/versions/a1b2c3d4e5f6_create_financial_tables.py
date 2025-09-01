"""create financial tables: expenses, revenues, student_fees

Revision ID: a1b2c3d4e5f6
Revises: 299fb4bec932
Create Date: 2025-08-22 09:28:00

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'a1b2c3d4e5f6'
down_revision = '299fb4bec932'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        'student_fees',
        sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
        sa.Column('student_id', sa.Integer(), nullable=False),
        sa.Column('amount', sa.Float(), nullable=False, server_default='0'),
        sa.Column('fee_type', sa.String(length=100), nullable=False, server_default='رسوم دراسية'),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('is_paid', sa.Boolean(), nullable=True, server_default=sa.text('false')),
        sa.Column('payment_date', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['student_id'], ['students.id'], name='fk_student_fees_student_id'),
    )

    op.create_table(
        'revenues',
        sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
        sa.Column('source', sa.String(length=100), nullable=False, server_default='إيراد عام'),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('amount', sa.Float(), nullable=False, server_default='0'),
        sa.Column('date', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
    )

    op.create_table(
        'expenses',
        sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('category', sa.String(length=100), nullable=False),
        sa.Column('subcategory', sa.String(length=100), nullable=True),
        sa.Column('amount', sa.Float(), nullable=False, server_default='0'),
        sa.Column('recipient_name', sa.String(length=200), nullable=False),
        sa.Column('reason', sa.String(length=500), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('recipient_type', sa.String(length=50), nullable=True),
        sa.Column('recipient_id', sa.Integer(), nullable=True),
        sa.Column('expense_date', sa.DateTime(), nullable=True),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], name='fk_expenses_created_by'),
    )


def downgrade():
    op.drop_table('expenses')
    op.drop_table('revenues')
    op.drop_table('student_fees')
