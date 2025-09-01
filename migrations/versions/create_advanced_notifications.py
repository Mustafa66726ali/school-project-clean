"""Create advanced notification system tables

Revision ID: create_advanced_notifications
Revises: 
Create Date: 2025-08-25 12:56:00.000000

"""
from alembic import op
import sqlalchemy as sa
from datetime import datetime

# revision identifiers, used by Alembic.
revision = 'create_advanced_notifications'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    # Create notification_types table
    op.create_table('notification_types',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('name_ar', sa.String(100), nullable=False),
        sa.Column('description', sa.Text()),
        sa.Column('priority', sa.String(20), nullable=False, default='medium'),  # high, medium, low
        sa.Column('color', sa.String(7), nullable=False, default='#007bff'),  # hex color
        sa.Column('icon', sa.String(50), nullable=False, default='fas fa-bell'),
        sa.Column('is_active', sa.Boolean(), nullable=False, default=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, default=datetime.utcnow),
        sa.PrimaryKeyConstraint('id'),
        sa.Index('ix_notification_types_name', 'name'),
        sa.Index('ix_notification_types_priority', 'priority')
    )

    # Create unified notifications table
    op.create_table('notifications',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('type_id', sa.Integer(), nullable=False),
        sa.Column('sender_id', sa.Integer(), nullable=True),  # who created the notification
        sa.Column('recipient_id', sa.Integer(), nullable=False),  # who should receive it
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('body', sa.Text()),
        sa.Column('url', sa.String(300)),  # action URL
        sa.Column('data', sa.JSON()),  # additional data as JSON
        sa.Column('priority', sa.String(20), nullable=False, default='medium'),
        sa.Column('is_read', sa.Boolean(), nullable=False, default=False),
        sa.Column('is_archived', sa.Boolean(), nullable=False, default=False),
        sa.Column('created_at', sa.DateTime(), nullable=False, default=datetime.utcnow),
        sa.Column('read_at', sa.DateTime()),
        sa.Column('scheduled_at', sa.DateTime()),  # for scheduled notifications
        sa.Column('expires_at', sa.DateTime()),  # when notification expires
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['type_id'], ['notification_types.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['sender_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['recipient_id'], ['users.id'], ondelete='CASCADE'),
        sa.Index('ix_notifications_recipient', 'recipient_id'),
        sa.Index('ix_notifications_type', 'type_id'),
        sa.Index('ix_notifications_created_at', 'created_at'),
        sa.Index('ix_notifications_is_read', 'is_read'),
        sa.Index('ix_notifications_priority', 'priority')
    )

    # Create notification_settings table for user preferences
    op.create_table('notification_settings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('type_id', sa.Integer(), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False, default=True),
        sa.Column('email_enabled', sa.Boolean(), nullable=False, default=False),
        sa.Column('sms_enabled', sa.Boolean(), nullable=False, default=False),
        sa.Column('sound_enabled', sa.Boolean(), nullable=False, default=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, default=datetime.utcnow),
        sa.Column('updated_at', sa.DateTime(), nullable=False, default=datetime.utcnow),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['type_id'], ['notification_types.id'], ondelete='CASCADE'),
        sa.UniqueConstraint('user_id', 'type_id', name='unique_user_type_setting'),
        sa.Index('ix_notification_settings_user', 'user_id')
    )

    # Insert default notification types
    notification_types_table = sa.table('notification_types',
        sa.column('name', sa.String),
        sa.column('name_ar', sa.String),
        sa.column('description', sa.Text),
        sa.column('priority', sa.String),
        sa.column('color', sa.String),
        sa.column('icon', sa.String)
    )

    op.bulk_insert(notification_types_table, [
        # Admin notifications - High Priority
        {'name': 'new_student', 'name_ar': 'طالب جديد', 'description': 'New student registered', 'priority': 'high', 'color': '#dc3545', 'icon': 'fas fa-user-plus'},
        {'name': 'new_teacher', 'name_ar': 'معلم جديد', 'description': 'New teacher added', 'priority': 'high', 'color': '#dc3545', 'icon': 'fas fa-chalkboard-teacher'},
        {'name': 'urgent_message', 'name_ar': 'رسالة عاجلة', 'description': 'Urgent message from teacher', 'priority': 'high', 'color': '#dc3545', 'icon': 'fas fa-exclamation-triangle'},
        {'name': 'system_error', 'name_ar': 'خطأ في النظام', 'description': 'System error occurred', 'priority': 'high', 'color': '#dc3545', 'icon': 'fas fa-bug'},
        {'name': 'teacher_absent', 'name_ar': 'غياب معلم', 'description': 'Teacher absent without notice', 'priority': 'high', 'color': '#dc3545', 'icon': 'fas fa-user-times'},
        
        # Admin notifications - Medium Priority
        {'name': 'new_grades', 'name_ar': 'درجات جديدة', 'description': 'New grades uploaded', 'priority': 'medium', 'color': '#ffc107', 'icon': 'fas fa-chart-line'},
        {'name': 'attendance_report', 'name_ar': 'تقرير حضور', 'description': 'Daily attendance report ready', 'priority': 'medium', 'color': '#ffc107', 'icon': 'fas fa-clipboard-list'},
        {'name': 'leave_request', 'name_ar': 'طلب إجازة', 'description': 'Teacher leave request', 'priority': 'medium', 'color': '#ffc107', 'icon': 'fas fa-calendar-times'},
        {'name': 'timetable_update', 'name_ar': 'تحديث جدول', 'description': 'Timetable updated', 'priority': 'medium', 'color': '#ffc107', 'icon': 'fas fa-calendar-alt'},
        {'name': 'new_expense', 'name_ar': 'مصروف جديد', 'description': 'New expense added', 'priority': 'medium', 'color': '#ffc107', 'icon': 'fas fa-money-bill-wave'},
        
        # Admin notifications - Low Priority
        {'name': 'weekly_report', 'name_ar': 'تقرير أسبوعي', 'description': 'Weekly attendance report', 'priority': 'low', 'color': '#28a745', 'icon': 'fas fa-chart-bar'},
        {'name': 'monthly_report', 'name_ar': 'تقرير شهري', 'description': 'Monthly financial report', 'priority': 'low', 'color': '#28a745', 'icon': 'fas fa-file-invoice-dollar'},
        {'name': 'backup_created', 'name_ar': 'نسخة احتياطية', 'description': 'Backup created successfully', 'priority': 'low', 'color': '#28a745', 'icon': 'fas fa-database'},
        {'name': 'system_update', 'name_ar': 'تحديث النظام', 'description': 'System update available', 'priority': 'low', 'color': '#28a745', 'icon': 'fas fa-sync-alt'},
        
        # Teacher notifications - High Priority
        {'name': 'admin_reply', 'name_ar': 'رد المدير', 'description': 'Admin replied to your message', 'priority': 'high', 'color': '#dc3545', 'icon': 'fas fa-reply'},
        {'name': 'schedule_change', 'name_ar': 'تغيير الجدول', 'description': 'Your schedule has changed', 'priority': 'high', 'color': '#dc3545', 'icon': 'fas fa-calendar-check'},
        {'name': 'urgent_notice', 'name_ar': 'إشعار عاجل', 'description': 'Urgent administrative notice', 'priority': 'high', 'color': '#dc3545', 'icon': 'fas fa-bullhorn'},
        {'name': 'meeting_reminder', 'name_ar': 'تذكير اجتماع', 'description': 'Meeting reminder', 'priority': 'high', 'color': '#dc3545', 'icon': 'fas fa-users'},
        
        # Teacher notifications - Medium Priority
        {'name': 'attendance_reminder', 'name_ar': 'تذكير حضور', 'description': 'Reminder to record attendance', 'priority': 'medium', 'color': '#ffc107', 'icon': 'fas fa-clock'},
        {'name': 'grades_reminder', 'name_ar': 'تذكير درجات', 'description': 'Reminder to upload grades', 'priority': 'medium', 'color': '#ffc107', 'icon': 'fas fa-graduation-cap'},
        {'name': 'new_salary', 'name_ar': 'راتب جديد', 'description': 'New salary added', 'priority': 'medium', 'color': '#ffc107', 'icon': 'fas fa-money-check-alt'},
        {'name': 'new_bonus', 'name_ar': 'مكافأة جديدة', 'description': 'New bonus added', 'priority': 'medium', 'color': '#ffc107', 'icon': 'fas fa-gift'},
        
        # Teacher notifications - Low Priority
        {'name': 'monthly_attendance', 'name_ar': 'حضور شهري', 'description': 'Monthly attendance report', 'priority': 'low', 'color': '#28a745', 'icon': 'fas fa-calendar-check'},
        {'name': 'profile_update', 'name_ar': 'تحديث الملف', 'description': 'Profile updated successfully', 'priority': 'low', 'color': '#28a745', 'icon': 'fas fa-user-edit'}
    ])

def downgrade():
    op.drop_table('notification_settings')
    op.drop_table('notifications')
    op.drop_table('notification_types')
