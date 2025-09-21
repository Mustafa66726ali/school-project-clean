"""
Migration: add branch table and branch_id to classrooms
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'add_branch_table_and_fk'
down_revision = 'worker_finance_20250908'
branch_labels = None
depends_on = None

def upgrade():
    # Create branch table
    op.create_table(
        'branch',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('name', sa.String(length=255), nullable=False, unique=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('address', sa.String(length=255), nullable=True),
        sa.Column('map_location', sa.String(length=512), nullable=True),
        sa.Column('gender_type', sa.String(length=20), nullable=False, server_default='بنين'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    # Add branch_id to classrooms
    with op.batch_alter_table('classrooms') as batch_op:
        batch_op.add_column(sa.Column('branch_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_classrooms_branch', 'branch', ['branch_id'], ['id'], ondelete='SET NULL')


def downgrade():
    with op.batch_alter_table('classrooms') as batch_op:
        batch_op.drop_constraint('fk_classrooms_branch', type_='foreignkey')
        batch_op.drop_column('branch_id')
    op.drop_table('branch')
