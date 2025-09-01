#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
إنشاء مستخدم تجريبي لاختبار النظام
"""

from app import create_app, db
from app.models.user import User
from werkzeug.security import generate_password_hash

def create_test_user():
    app = create_app()
    with app.app_context():
        # التحقق من وجود مستخدم admin
        admin_user = User.query.filter_by(username='admin').first()
        
        if not admin_user:
            # إنشاء مستخدم admin جديد
            admin_user = User(
                username='admin',
                email='admin@school.com',
                password_hash=generate_password_hash('admin123'),
                role='admin',
                is_active=True
            )
            db.session.add(admin_user)
            db.session.commit()
            print("Created admin user: admin/admin123")
        else:
            print("Admin user already exists")
        
        # إنشاء مستخدم مدرس إذا لم يكن موجوداً
        teacher_user = User.query.filter_by(username='teacher').first()
        if not teacher_user:
            teacher_user = User(
                username='teacher',
                email='teacher@school.com',
                password_hash=generate_password_hash('teacher123'),
                role='teacher',
                is_active=True
            )
            db.session.add(teacher_user)
            db.session.commit()
            print("Created teacher user: teacher/teacher123")
        else:
            print("Teacher user already exists")

if __name__ == '__main__':
    try:
        create_test_user()
    except Exception as e:
        print(f"Error: {e}")
