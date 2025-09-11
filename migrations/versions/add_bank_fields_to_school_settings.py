"""add bank fields to school_settings

Revision ID: add_bank_fields_20250907
Revises: 
Create Date: 2025-09-06 21:37:30

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'add_bank_fields_20250907'
down_revision = 'add_admin_whatsapp_bot_20250906'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('school_settings') as batch_op:
        batch_op.add_column(sa.Column('bank_account_number', sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column('bank_name', sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column('bank_account_holder', sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column('bank_qr_path', sa.String(length=512), nullable=True))


def downgrade():
    with op.batch_alter_table('school_settings') as batch_op:
        batch_op.drop_column('bank_qr_path')
        batch_op.drop_column('bank_account_holder')
        batch_op.drop_column('bank_name')
        batch_op.drop_column('bank_account_number')
