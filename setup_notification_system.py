#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, db
from app.models.notification_type import NotificationType
from app.models.notification_setting import NotificationSetting
from app.models.user import User

def setup_notification_system():
    app = create_app()
    
    with app.app_context():
        print("Setting up advanced notification system...")
        
        # Create notification types if they don't exist
        notification_types_data = [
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
        ]
        
        created_types = 0
        for type_data in notification_types_data:
            existing = NotificationType.query.filter_by(name=type_data['name']).first()
            if not existing:
                notification_type = NotificationType(**type_data)
                db.session.add(notification_type)
                created_types += 1
        
        db.session.commit()
        print(f"Created {created_types} notification types")
        
        # Create default settings for all users
        users = User.query.all()
        settings_created = 0
        
        for user in users:
            existing_settings = NotificationSetting.query.filter_by(user_id=user.id).count()
            if existing_settings == 0:
                NotificationSetting.create_default_settings(user.id)
                settings_created += 1
        
        print(f"Created default settings for {settings_created} users")
        
        # Show statistics
        total_types = NotificationType.query.count()
        total_users = User.query.count()
        total_settings = NotificationSetting.query.count()
        
        print(f"\nSystem Statistics:")
        print(f"- Notification Types: {total_types}")
        print(f"- Users: {total_users}")
        print(f"- Notification Settings: {total_settings}")
        print(f"\nAdvanced notification system setup completed successfully!")

if __name__ == '__main__':
    setup_notification_system()
