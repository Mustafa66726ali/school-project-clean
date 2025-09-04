"""add photo_filename to teachers and workers

Revision ID: d3f1a2b4c6d7
Revises: 1aa2cdec52c9
Create Date: 2025-09-03 10:14:45.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'd3f1a2b4c6d7'
down_revision = '1aa2cdec52c9'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('teachers', schema=None) as batch_op:
        batch_op.add_column(sa.Column('photo_filename', sa.String(length=255), nullable=True))

    with op.batch_alter_table('workers', schema=None) as batch_op:
        batch_op.add_column(sa.Column('photo_filename', sa.String(length=255), nullable=True))


def downgrade():
    with op.batch_alter_table('workers', schema=None) as batch_op:
        batch_op.drop_column('photo_filename')

    with op.batch_alter_table('teachers', schema=None) as batch_op:
        batch_op.drop_column('photo_filename')
