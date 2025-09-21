#!/usr/bin/env python3
"""
اختبار تسجيل الدخول مباشرة
"""
import os
import sys
from werkzeug.security import check_password_hash, generate_password_hash

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from app import create_app, db
from app.models.user import User

def test_login():
    app = create_app()
    
    with app.app_context():
        try:
            print("=== Testing Login System ===\n")
            
            # اختبار المدير الأول
            admin1 = User.query.filter_by(email='admin@school.com').first()
            if admin1:
                print(f"Admin 1 found:")
                print(f"  Email: {admin1.email}")
                print(f"  Username: {admin1.username}")
                print(f"  Active: {admin1.is_active}")
                print(f"  Role: {admin1.role}")
                print(f"  Password Hash: {admin1.password_hash[:50]}...")
                
                # اختبار كلمات مرور مختلفة
                test_passwords = ['admin123', 'admin', '123456', 'password']
                for pwd in test_passwords:
                    result = admin1.check_password(pwd)
                    print(f"  Testing '{pwd}': {'✅ SUCCESS' if result else '❌ FAILED'}")
                
                print()
            
            # اختبار المدير الثاني
            admin2 = User.query.filter_by(email='mustafa66726@gmail.com').first()
            if admin2:
                print(f"Admin 2 found:")
                print(f"  Email: {admin2.email}")
                print(f"  Username: {admin2.username}")
                print(f"  Active: {admin2.is_active}")
                print(f"  Role: {admin2.role}")
                print(f"  Password Hash: {admin2.password_hash[:50]}...")
                
                # اختبار كلمات مرور مختلفة
                test_passwords = ['admin123', 'admin', '123456', 'password']
                for pwd in test_passwords:
                    result = admin2.check_password(pwd)
                    print(f"  Testing '{pwd}': {'✅ SUCCESS' if result else '❌ FAILED'}")
                
                print()
            
            # إنشاء hash جديد للمقارنة
            new_hash = generate_password_hash('admin123')
            print(f"New hash for 'admin123': {new_hash[:50]}...")
            print(f"Testing new hash: {'✅ SUCCESS' if check_password_hash(new_hash, 'admin123') else '❌ FAILED'}")
            
        except Exception as e:
            print(f"Error: {e}")

def force_reset_password():
    """إجبار إعادة تعيين كلمة المرور بطريقة مختلفة"""
    app = create_app()
    
    with app.app_context():
        try:
            print("\n=== Force Password Reset ===")
            
            # إعادة تعيين كلمة مرور المدير الأول
            admin1 = User.query.filter_by(email='admin@school.com').first()
            if admin1:
                # استخدام الدالة set_password بدلاً من تعيين password_hash مباشرة
                admin1.set_password('admin123')
                admin1.is_active = True
                print(f"Reset password for {admin1.email} using set_password method")
            
            # إعادة تعيين كلمة مرور المدير الثاني
            admin2 = User.query.filter_by(email='mustafa66726@gmail.com').first()
            if admin2:
                admin2.set_password('admin123')
                admin2.is_active = True
                print(f"Reset password for {admin2.email} using set_password method")
            
            db.session.commit()
            print("✅ Password reset completed!")
            
            # اختبار فوري
            if admin1:
                result = admin1.check_password('admin123')
                print(f"Testing admin1 login: {'✅ SUCCESS' if result else '❌ FAILED'}")
            
            if admin2:
                result = admin2.check_password('admin123')
                print(f"Testing admin2 login: {'✅ SUCCESS' if result else '❌ FAILED'}")
                
        except Exception as e:
            print(f"Error in force reset: {e}")
            db.session.rollback()

if __name__ == "__main__":
    test_login()
    force_reset_password()
