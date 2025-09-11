"""extend landing with services, levels, exam cards, and toggles

Revision ID: landing_extend_sections_20250907
Revises: landing_gallery_20250907
Create Date: 2025-09-07 08:05:00

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'landing_extend_sections_20250907'
down_revision = 'landing_gallery_20250907'
branch_labels = None
depends_on = None

def upgrade():
    with op.batch_alter_table('landing_page') as batch_op:
        batch_op.add_column(sa.Column('show_services', sa.Boolean(), nullable=False, server_default=sa.text('true')))
        batch_op.add_column(sa.Column('show_levels', sa.Boolean(), nullable=False, server_default=sa.text('true')))

    with op.batch_alter_table('landing_activity') as batch_op:
        batch_op.add_column(sa.Column('category', sa.String(length=50), nullable=True))

    op.create_table(
        'landing_service',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('body_text', sa.Text(), nullable=True),
        sa.Column('icon_class', sa.String(length=100), nullable=True),
        sa.Column('image_path', sa.String(length=512), nullable=True),
        sa.Column('link_url', sa.String(length=512), nullable=True),
        sa.Column('order_index', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        'landing_level',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('body_text', sa.Text(), nullable=True),
        sa.Column('image_path', sa.String(length=512), nullable=True),
        sa.Column('link_url', sa.String(length=512), nullable=True),
        sa.Column('order_index', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        'landing_exam_card',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('image_path', sa.String(length=512), nullable=True),
        sa.Column('stage', sa.String(length=50), nullable=True),
        sa.Column('link_url', sa.String(length=512), nullable=True),
        sa.Column('card_type', sa.String(length=30), nullable=False, server_default='exam'),
        sa.Column('order_index', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )


def downgrade():
    op.drop_table('landing_exam_card')
    op.drop_table('landing_level')
    op.drop_table('landing_service')
    with op.batch_alter_table('landing_activity') as batch_op:
        batch_op.drop_column('category')
    with op.batch_alter_table('landing_page') as batch_op:
        batch_op.drop_column('show_levels')
        batch_op.drop_column('show_services')
