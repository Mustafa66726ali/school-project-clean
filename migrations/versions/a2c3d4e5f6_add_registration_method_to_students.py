"""add registration_method to students

Revision ID: a2c3d4e5f6
Revises: m20250822
Create Date: 2025-09-01 00:00:00

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'a2c3d4e5f6'
down_revision = 'm20250822'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('students') as batch_op:
        batch_op.add_column(sa.Column('registration_method', sa.String(length=20), nullable=False, server_default='in_person'))
    # Add check constraint after column exists (some backends need separate step)
    with op.batch_alter_table('students') as batch_op:
        batch_op.create_check_constraint(
            constraint_name='ck_students_registration_method',
            condition="registration_method IN ('in_person','online','phone','other')"
        )
    # Backfill existing rows to ensure no NULLs (especially on SQLite where defaults don't retro-apply)
    op.execute("UPDATE students SET registration_method = 'in_person' WHERE registration_method IS NULL OR registration_method = ''")


def downgrade():
    # Dropping the column will remove the check constraint in batch mode for SQLite; for others, drop explicitly first
    with op.batch_alter_table('students') as batch_op:
        try:
            batch_op.drop_constraint('ck_students_registration_method', type_='check')
        except Exception:
            # Constraint may not exist or backend may drop with column; ignore
            pass
        batch_op.drop_column('registration_method')
