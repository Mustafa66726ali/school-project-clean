#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, db
from app.models.admin_notification import AdminNotification
from app.models.user import User
from datetime import datetime, timedelta

def create_test_notifications():
    app = create_app()
    
    with app.app_context():
        admin_user = User.query.filter_by(role='admin').first()
        if not admin_user:
            print("Admin user not found")
            return
        
        print(f"Found admin: {admin_user.username}")
        
        # إنشاء إشعارات تجريبية
        test_notifications = [
            {
                'title': 'طالب جديد تم تسجيله',
                'body': 'تم تسجيل طالب جديد باسم أحمد محمد في الصف الثالث الابتدائي',
                'url': '/admin/students',
                'created_at': datetime.utcnow() - timedelta(minutes=5)
            },
            {
                'title': 'تقرير الحضور اليومي',
                'body': 'تقرير حضور اليوم جاهز للمراجعة. نسبة الحضور: 95%',
                'url': '/admin/attendance',
                'created_at': datetime.utcnow() - timedelta(hours=2)
            },
            {
                'title': 'رسالة جديدة من معلم',
                'body': 'المعلم أحمد علي أرسل رسالة جديدة تتطلب الرد',
                'url': '/admin/messages',
                'created_at': datetime.utcnow() - timedelta(hours=4)
            },
            {
                'title': 'نتائج الامتحانات متاحة',
                'body': 'تم رفع نتائج امتحان الرياضيات للصف الخامس',
                'url': '/admin/results',
                'created_at': datetime.utcnow() - timedelta(days=1)
            },
            {
                'title': 'تحديث في النظام',
                'body': 'تم تحديث نظام إدارة المدرسة بميزات جديدة',
                'url': '#',
                'created_at': datetime.utcnow() - timedelta(days=2)
            }
        ]
        
        # حذف الإشعارات القديمة للاختبار
        AdminNotification.query.filter_by(recipient_user_id=admin_user.id).delete()
        
        # إضافة الإشعارات الجديدة
        for notif_data in test_notifications:
            notification = AdminNotification(
                recipient_user_id=admin_user.id,
                title=notif_data['title'],
                body=notif_data['body'],
                url=notif_data['url'],
                is_read=False,
                created_at=notif_data['created_at']
            )
            db.session.add(notification)
        
        # تحديد أول إشعارين كمقروءين
        db.session.commit()
        notifications = AdminNotification.query.filter_by(recipient_user_id=admin_user.id).limit(2).all()
        for notif in notifications:
            notif.is_read = True
        
        db.session.commit()
        
        total_count = AdminNotification.query.filter_by(recipient_user_id=admin_user.id).count()
        unread_count = AdminNotification.query.filter_by(recipient_user_id=admin_user.id, is_read=False).count()
        
        print(f"Created {total_count} notifications for admin")
        print(f"Unread notifications count: {unread_count}")
        print("Test notifications created successfully!")

if __name__ == '__main__':
    create_test_notifications()
