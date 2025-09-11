"""add level_type to online_registrations

Revision ID: add_onreg_level_type_20250906
Revises: add_onreg_images_20250906
Create Date: 2025-09-06 17:54:00

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'add_onreg_level_type_20250906'
down_revision = 'add_onreg_images_20250906'
branch_labels = None
depends_on = None

def upgrade():
    with op.batch_alter_table('online_registrations') as batch_op:
        batch_op.add_column(sa.Column('level_type', sa.String(length=20), nullable=True))


def downgrade():
    with op.batch_alter_table('online_registrations') as batch_op:
        batch_op.drop_column('level_type')
