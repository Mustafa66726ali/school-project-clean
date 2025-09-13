"""create test_schedules table

Revision ID: f7a1c2b3d4e5
Revises: f62498a094bd
Create Date: 2025-09-13 16:25:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'f7a1c2b3d4e5'
down_revision = 'f62498a094bd'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        'test_schedules',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('exam_schedule_id', sa.Integer(), nullable=False, index=True),
        sa.Column('subject_id', sa.Integer(), nullable=False, index=True),
        sa.Column('classroom_id', sa.Integer(), nullable=False, index=True),
        sa.Column('teacher_id', sa.Integer(), nullable=False, index=True),
        sa.Column('exam_date', sa.Date(), nullable=False),
        sa.Column('start_time', sa.Time(), nullable=False),
        sa.Column('end_time', sa.Time(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='مجدول'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        sa.ForeignKeyConstraint(['exam_schedule_id'], ['exam_schedules.id'], name='fk_test_schedules_exam_schedule'),
        sa.ForeignKeyConstraint(['subject_id'], ['subjects.id'], name='fk_test_schedules_subject'),
        sa.ForeignKeyConstraint(['classroom_id'], ['classrooms.id'], name='fk_test_schedules_classroom'),
        sa.ForeignKeyConstraint(['teacher_id'], ['teachers.id'], name='fk_test_schedules_teacher'),
    )
    # ملاحظة: يمكن إضافة فهارس لاحقاً بترحيل منفصل إن لزم، لتجنب أخطاء التكرار عبر بيئات مختلفة.


def downgrade():
    op.drop_table('test_schedules')
