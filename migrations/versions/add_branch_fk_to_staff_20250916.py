"""
Add nullable branch_id to teachers and workers
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'add_branch_fk_to_staff_20250916'
down_revision = '39676e739382'
branch_labels = None
depends_on = None

def upgrade():
    with op.batch_alter_table('teachers') as batch_op:
        batch_op.add_column(sa.Column('branch_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_teachers_branch', 'branch', ['branch_id'], ['id'], ondelete='SET NULL')
    with op.batch_alter_table('workers') as batch_op:
        batch_op.add_column(sa.Column('branch_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_workers_branch', 'branch', ['branch_id'], ['id'], ondelete='SET NULL')

def downgrade():
    with op.batch_alter_table('workers') as batch_op:
        batch_op.drop_constraint('fk_workers_branch', type_='foreignkey')
        batch_op.drop_column('branch_id')
    with op.batch_alter_table('teachers') as batch_op:
        batch_op.drop_constraint('fk_teachers_branch', type_='foreignkey')
        batch_op.drop_column('branch_id')
