"""add admin_whatsapp_bot to school_settings

Revision ID: add_admin_whatsapp_bot_20250906
Revises: add_admin_whatsapp_20250906
Create Date: 2025-09-06 18:55:00

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'add_admin_whatsapp_bot_20250906'
down_revision = 'add_admin_whatsapp_20250906'
branch_labels = None
depends_on = None

def upgrade():
    with op.batch_alter_table('school_settings') as batch_op:
        batch_op.add_column(sa.Column('admin_whatsapp_bot', sa.String(length=50), nullable=True))


def downgrade():
    with op.batch_alter_table('school_settings') as batch_op:
        batch_op.drop_column('admin_whatsapp_bot')
