"""add image paths to online_registrations

Revision ID: add_onreg_images_20250906
Revises: fddc95d78442
Create Date: 2025-09-06 17:26:00

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'add_onreg_images_20250906'
down_revision = 'fddc95d78442'
branch_labels = None
depends_on = None

def upgrade():
    with op.batch_alter_table('online_registrations') as batch_op:
        batch_op.add_column(sa.Column('student_photo_path', sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column('report_card_path', sa.String(length=255), nullable=True))


def downgrade():
    with op.batch_alter_table('online_registrations') as batch_op:
        batch_op.drop_column('report_card_path')
        batch_op.drop_column('student_photo_path')
