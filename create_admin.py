#!/usr/bin/env python3
"""
إنشاء حساب المدير الافتراضي
"""
import os
import sys
from werkzeug.security import generate_password_hash

# إضافة مجلد التطبيق إلى المسار
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from app import create_app, db
from app.models.user import User

def create_admin_user():
    """إنشاء حساب المدير الافتراضي"""
    
    app = create_app()
    
    with app.app_context():
        try:
            # إنشاء الجداول إذا لم تكن موجودة
            db.create_all()
            print("Database tables created")
            
            # التحقق من وجود المدير
            existing_admin = User.query.filter_by(email='admin@school.com').first()
            
            if existing_admin:
                print("Admin account already exists")
                print("Email: admin@school.com")
                print("Password: admin123")
                return True
            
            # إنشاء حساب المدير الجديد
            admin_user = User(
                username='admin',
                email='admin@school.com',
                password_hash=generate_password_hash('admin123'),
                role='admin',
                is_active=True,
                full_name='مدير النظام'
            )
            
            db.session.add(admin_user)
            db.session.commit()
            
            print("Admin account created successfully!")
            print("=" * 40)
            print("Email: admin@school.com")
            print("Password: admin123")
            print("Role: admin")
            print("=" * 40)
            print("You can now login to the application")
            
            return True
            
        except Exception as e:
            print(f"Error creating admin account: {e}")
            db.session.rollback()
            return False

def check_database_connection():
    """فحص الاتصال بقاعدة البيانات"""
    app = create_app()
    
    with app.app_context():
        try:
            # محاولة الاتصال بقاعدة البيانات
            with db.engine.connect() as conn:
                conn.execute(db.text('SELECT 1'))
            print("Database connection successful")
            return True
        except Exception as e:
            print(f"Database connection failed: {e}")
            return False

if __name__ == "__main__":
    print("=== Creating Default Admin Account ===\n")
    
    # فحص الاتصال بقاعدة البيانات
    if not check_database_connection():
        print("\nCheck:")
        print("1. PostgreSQL service is running")
        print("2. DATABASE_URL settings in .env file")
        print("3. Database exists")
        sys.exit(1)
    
    # إنشاء حساب المدير
    if create_admin_user():
        print("\nSetup completed successfully!")
        print("You can now run the app and login with admin account")
    else:
        print("\nFailed to create admin account")
        print("Check error log above")
