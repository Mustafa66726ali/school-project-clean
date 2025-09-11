"""add timetable and exam links to landing_page

Revision ID: landing_links_20250907
Revises: landing_models_20250907
Create Date: 2025-09-07 07:35:00

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'landing_links_20250907'
down_revision = 'landing_models_20250907'
branch_labels = None
depends_on = None

def upgrade():
    with op.batch_alter_table('landing_page') as batch_op:
        batch_op.add_column(sa.Column('timetable_basic_link', sa.String(length=512), nullable=True))
        batch_op.add_column(sa.Column('timetable_middle_link', sa.String(length=512), nullable=True))
        batch_op.add_column(sa.Column('timetable_high_link', sa.String(length=512), nullable=True))
        batch_op.add_column(sa.Column('exam_basic_link', sa.String(length=512), nullable=True))
        batch_op.add_column(sa.Column('exam_middle_link', sa.String(length=512), nullable=True))
        batch_op.add_column(sa.Column('exam_high_link', sa.String(length=512), nullable=True))


def downgrade():
    with op.batch_alter_table('landing_page') as batch_op:
        batch_op.drop_column('exam_high_link')
        batch_op.drop_column('exam_middle_link')
        batch_op.drop_column('exam_basic_link')
        batch_op.drop_column('timetable_high_link')
        batch_op.drop_column('timetable_middle_link')
        batch_op.drop_column('timetable_basic_link')
