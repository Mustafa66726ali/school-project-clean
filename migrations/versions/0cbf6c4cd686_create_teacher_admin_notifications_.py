"""create teacher/admin notifications tables

Revision ID: 0cbf6c4cd686
Revises: 825a491270aa
Create Date: 2025-08-21 22:21:47.268085

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0cbf6c4cd686'
down_revision = '825a491270aa'
branch_labels = None
depends_on = None


def upgrade():
    # إنشاء جداول الإشعارات والفهارس بشكل قياسي (متوافق مع PostgreSQL)
    op.create_table(
        'admin_notifications',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('recipient_user_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('body', sa.Text(), nullable=True),
        sa.Column('url', sa.String(length=300), nullable=True),
        sa.Column('is_read', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['recipient_user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_admin_notifications_created_at', 'admin_notifications', ['created_at'])
    op.create_index('ix_admin_notifications_recipient_user_id', 'admin_notifications', ['recipient_user_id'])

    op.create_table(
        'teacher_notifications',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('recipient_user_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('body', sa.Text(), nullable=True),
        sa.Column('url', sa.String(length=300), nullable=True),
        sa.Column('is_read', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['recipient_user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_teacher_notifications_created_at', 'teacher_notifications', ['created_at'])
    op.create_index('ix_teacher_notifications_recipient_user_id', 'teacher_notifications', ['recipient_user_id'])

    # ### end Alembic commands ###


def downgrade():
    # إزالة الفهارس ثم الجداول
    op.drop_index('ix_teacher_notifications_recipient_user_id', table_name='teacher_notifications')
    op.drop_index('ix_teacher_notifications_created_at', table_name='teacher_notifications')
    op.drop_table('teacher_notifications')

    op.drop_index('ix_admin_notifications_recipient_user_id', table_name='admin_notifications')
    op.drop_index('ix_admin_notifications_created_at', table_name='admin_notifications')
    op.drop_table('admin_notifications')
    # ### end Alembic commands ###
