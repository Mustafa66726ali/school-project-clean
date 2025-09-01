"""create subjects and association tables

Revision ID: ab12cd34ef56
Revises: e86d2f7988b1
Create Date: 2025-08-22 09:15:00

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'ab12cd34ef56'
down_revision = 'e86d2f7988b1'
branch_labels = None
depends_on = None

def upgrade():
    # create subjects table
    op.create_table(
        'subjects',
        sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
    )

    # association: teacher_subjects (many-to-many between teachers and subjects)
    op.create_table(
        'teacher_subjects',
        sa.Column('teacher_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['teacher_id'], ['teachers.id'], name='fk_teacher_subjects_teacher_id'),
        sa.ForeignKeyConstraint(['subject_id'], ['subjects.id'], name='fk_teacher_subjects_subject_id'),
        sa.PrimaryKeyConstraint('teacher_id', 'subject_id')
    )

    # association: classroom_subjects (many-to-many between classrooms and subjects)
    op.create_table(
        'classroom_subjects',
        sa.Column('classroom_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['classroom_id'], ['classrooms.id'], name='fk_classroom_subjects_classroom_id'),
        sa.ForeignKeyConstraint(['subject_id'], ['subjects.id'], name='fk_classroom_subjects_subject_id'),
        sa.PrimaryKeyConstraint('classroom_id', 'subject_id')
    )


def downgrade():
    op.drop_table('classroom_subjects')
    op.drop_table('teacher_subjects')
    op.drop_table('subjects')
