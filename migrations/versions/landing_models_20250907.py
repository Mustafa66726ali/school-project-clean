"""create landing page related tables

Revision ID: landing_models_20250907
Revises: add_bank_fields_20250907
Create Date: 2025-09-07 07:24:00

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'landing_models_20250907'
down_revision = 'add_bank_fields_20250907'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        'landing_page',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('hero_title', sa.String(length=255), nullable=True),
        sa.Column('hero_subtitle', sa.Text(), nullable=True),
        sa.Column('hero_image_path', sa.String(length=512), nullable=True),
        sa.Column('school_logo_path', sa.String(length=512), nullable=True),
        sa.Column('cta_register_text', sa.String(length=120), nullable=True),
        sa.Column('cta_register_link', sa.String(length=512), nullable=True),
        sa.Column('cta_results_text', sa.String(length=120), nullable=True),
        sa.Column('cta_results_link', sa.String(length=512), nullable=True),
        sa.Column('theme_primary_color', sa.String(length=20), nullable=True),
        sa.Column('theme_secondary_color', sa.String(length=20), nullable=True),
        sa.Column('theme_accent_color', sa.String(length=20), nullable=True),
        sa.Column('theme_bg_color', sa.String(length=20), nullable=True),
        sa.Column('show_activities', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('show_timetables', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('show_exam_schedules', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('show_about', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('show_staff', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('about_text', sa.Text(), nullable=True),
        sa.Column('about_image_path', sa.String(length=512), nullable=True),
        sa.Column('about_youtube_url', sa.String(length=512), nullable=True),
        sa.Column('contact_map_embed', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        'landing_activity',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('body_text', sa.Text(), nullable=True),
        sa.Column('image_path', sa.String(length=512), nullable=True),
        sa.Column('youtube_url', sa.String(length=512), nullable=True),
        sa.Column('order_index', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        'landing_staff',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('role_title', sa.String(length=255), nullable=True),
        sa.Column('bio', sa.Text(), nullable=True),
        sa.Column('photo_path', sa.String(length=512), nullable=True),
        sa.Column('order_index', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )


def downgrade():
    op.drop_table('landing_staff')
    op.drop_table('landing_activity')
    op.drop_table('landing_page')
