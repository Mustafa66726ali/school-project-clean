"""add landing gallery table and toggles on landing_page

Revision ID: landing_gallery_20250907
Revises: landing_links_20250907
Create Date: 2025-09-07 07:38:30

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'landing_gallery_20250907'
down_revision = 'landing_links_20250907'
branch_labels = None
depends_on = None

def upgrade():
    with op.batch_alter_table('landing_page') as batch_op:
        batch_op.add_column(sa.Column('show_quick_ctas', sa.Boolean(), nullable=False, server_default=sa.text('true')))
        batch_op.add_column(sa.Column('show_gallery', sa.Boolean(), nullable=False, server_default=sa.text('false')))
        batch_op.add_column(sa.Column('show_bank_footer', sa.Boolean(), nullable=False, server_default=sa.text('false')))
    op.create_table(
        'landing_gallery',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('title', sa.String(length=255), nullable=True),
        sa.Column('image_path', sa.String(length=512), nullable=True),
        sa.Column('youtube_url', sa.String(length=512), nullable=True),
        sa.Column('order_index', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )


def downgrade():
    op.drop_table('landing_gallery')
    with op.batch_alter_table('landing_page') as batch_op:
        batch_op.drop_column('show_bank_footer')
        batch_op.drop_column('show_gallery')
        batch_op.drop_column('show_quick_ctas')
