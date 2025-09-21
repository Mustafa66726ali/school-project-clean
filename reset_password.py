#!/usr/bin/env python3
import os
import sys
from werkzeug.security import generate_password_hash

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from app import create_app, db
from app.models.user import User

def reset_admin_password():
    app = create_app()
    
    with app.app_context():
        try:
            # البحث عن المدير الأول
            admin1 = User.query.filter_by(email='admin@school.com').first()
            if admin1:
                admin1.password_hash = generate_password_hash('admin123')
                admin1.is_active = True
                print(f"Reset password for: {admin1.email}")
                print(f"Username: {admin1.username}")
                print(f"New password: admin123")
            
            # البحث عن المدير الثاني
            admin2 = User.query.filter_by(email='mustafa66726@gmail.com').first()
            if admin2:
                admin2.password_hash = generate_password_hash('admin123')
                admin2.is_active = True
                print(f"Reset password for: {admin2.email}")
                print(f"Username: {admin2.username}")
                print(f"New password: admin123")
            
            db.session.commit()
            print("Password reset completed successfully!")
            
        except Exception as e:
            print(f"Error: {e}")
            db.session.rollback()

if __name__ == "__main__":
    reset_admin_password()
