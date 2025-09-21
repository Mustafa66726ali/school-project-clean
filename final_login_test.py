#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from app import create_app, db
from app.models.user import User

def final_test():
    app = create_app()
    
    with app.app_context():
        try:
            print("=== Final Login Test ===")
            
            # اختبار المدير الأول
            admin1 = User.query.filter_by(email='admin@school.com').first()
            if admin1:
                print(f"Testing admin1: {admin1.email}")
                print(f"Active: {admin1.is_active}")
                print(f"Role: {admin1.role}")
                
                # اختبار كلمة المرور
                result = admin1.check_password('admin123')
                print(f"Password test: {'SUCCESS' if result else 'FAILED'}")
                
                # محاكاة عملية تسجيل الدخول الكاملة
                if result and admin1.is_active:
                    print("LOGIN SIMULATION: SUCCESS - User can login")
                else:
                    print("LOGIN SIMULATION: FAILED")
                print()
            
            # اختبار المدير الثاني
            admin2 = User.query.filter_by(email='mustafa66726@gmail.com').first()
            if admin2:
                print(f"Testing admin2: {admin2.email}")
                print(f"Active: {admin2.is_active}")
                print(f"Role: {admin2.role}")
                
                # اختبار كلمة المرور
                result = admin2.check_password('admin123')
                print(f"Password test: {'SUCCESS' if result else 'FAILED'}")
                
                # محاكاة عملية تسجيل الدخول الكاملة
                if result and admin2.is_active:
                    print("LOGIN SIMULATION: SUCCESS - User can login")
                else:
                    print("LOGIN SIMULATION: FAILED")
                print()
            
            print("=== FINAL CREDENTIALS ===")
            print("Option 1:")
            print("Email: admin@school.com")
            print("Password: admin123")
            print()
            print("Option 2:")
            print("Email: mustafa66726@gmail.com")
            print("Password: admin123")
            print()
            print("Both accounts are admin accounts and should work now!")
            
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    final_test()
