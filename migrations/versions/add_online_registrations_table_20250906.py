"""create online_registrations table

Revision ID: a1b2onreg20250906
Revises: scale_emp_salaries_x1000
Create Date: 2025-09-06 12:40:00

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'a1b2onreg20250906'
down_revision = 'scale_emp_salaries_x1000'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        'online_registrations',
        sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
        sa.Column('registration_number', sa.String(length=50), unique=True, nullable=True),
        sa.Column('student_name', sa.String(length=120), nullable=False),
        sa.Column('class_level', sa.String(length=80), nullable=True),
        sa.Column('status', sa.String(length=16), nullable=False, server_default='new'),
        sa.Column('guardian_name', sa.String(length=120), nullable=True),
        sa.Column('phone', sa.String(length=30), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
    )


def downgrade():
    op.drop_table('online_registrations')
