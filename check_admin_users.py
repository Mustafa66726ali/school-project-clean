#!/usr/bin/env python3
"""
البحث عن جميع المستخدمين المدراء في قاعدة البيانات
"""
import os
import sys
from werkzeug.security import check_password_hash

# إضافة مجلد التطبيق إلى المسار
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from app import create_app, db
from app.models.user import User

def check_admin_users():
    """البحث عن جميع المستخدمين المدراء"""
    
    app = create_app()
    
    with app.app_context():
        try:
            print("=== Searching for Admin Users ===\n")
            
            # البحث عن جميع المستخدمين
            all_users = User.query.all()
            print(f"Total users in database: {len(all_users)}")
            
            if not all_users:
                print("No users found in database!")
                return False
            
            # عرض جميع المستخدمين
            print("\n=== All Users ===")
            for i, user in enumerate(all_users, 1):
                print(f"{i}. ID: {user.id}")
                print(f"   Username: {user.username}")
                print(f"   Email: {user.email}")
                print(f"   Role: {user.role}")
                print(f"   Active: {user.is_active}")
                print(f"   Full Name: {getattr(user, 'full_name', 'N/A')}")
                print("-" * 30)
            
            # البحث عن المدراء فقط
            admin_users = User.query.filter_by(role='admin').all()
            print(f"\n=== Admin Users ({len(admin_users)}) ===")
            
            if not admin_users:
                print("No admin users found!")
                return False
            
            for i, admin in enumerate(admin_users, 1):
                print(f"{i}. Admin User:")
                print(f"   ID: {admin.id}")
                print(f"   Username: {admin.username}")
                print(f"   Email: {admin.email}")
                print(f"   Active: {admin.is_active}")
                print(f"   Full Name: {getattr(admin, 'full_name', 'N/A')}")
                
                # اختبار كلمات المرور الشائعة
                common_passwords = ['admin123', 'admin', 'password', '123456', 'admin@123']
                print(f"   Testing common passwords:")
                
                for pwd in common_passwords:
                    try:
                        if check_password_hash(admin.password_hash, pwd):
                            print(f"   ✅ Password '{pwd}' works!")
                        else:
                            print(f"   ❌ Password '{pwd}' failed")
                    except Exception as e:
                        print(f"   ⚠️ Error testing '{pwd}': {e}")
                
                print("-" * 40)
            
            return True
            
        except Exception as e:
            print(f"Error checking users: {e}")
            return False

def reset_admin_password():
    """إعادة تعيين كلمة مرور المدير"""
    
    app = create_app()
    
    with app.app_context():
        try:
            # البحث عن أول مدير
            admin = User.query.filter_by(role='admin').first()
            
            if not admin:
                print("No admin user found to reset password!")
                return False
            
            # إعادة تعيين كلمة المرور
            from werkzeug.security import generate_password_hash
            new_password = 'admin123'
            admin.password_hash = generate_password_hash(new_password)
            admin.is_active = True  # تأكد من تفعيل الحساب
            
            db.session.commit()
            
            print(f"✅ Password reset successfully!")
            print(f"Email: {admin.email}")
            print(f"New Password: {new_password}")
            print(f"Account Active: {admin.is_active}")
            
            return True
            
        except Exception as e:
            print(f"Error resetting password: {e}")
            db.session.rollback()
            return False

if __name__ == "__main__":
    print("=== Admin User Checker ===\n")
    
    if check_admin_users():
        print("\n" + "="*50)
        choice = input("\nDo you want to reset admin password? (y/n): ").lower().strip()
        
        if choice == 'y':
            print("\nResetting admin password...")
            if reset_admin_password():
                print("\n🎉 Password reset completed!")
                print("You can now login with:")
                print("Email: admin@school.com")
                print("Password: admin123")
            else:
                print("\n❌ Failed to reset password")
    else:
        print("\n❌ Failed to check admin users")
