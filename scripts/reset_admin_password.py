# -*- coding: utf-8 -*-
"""
Utility: Reset or create the admin user with a known password.
- Email defaults to ADMIN_EMAIL or admin@school.com
- Password defaults to ADMIN_PASSWORD or admin1234

Usage:
    python -u scripts/reset_admin_password.py

This will:
- If the admin user exists, update its password and activate it
- If it doesn't exist, create it
"""
import os
from dotenv import load_dotenv

from app import create_app, db
from app.models.user import User

load_dotenv()

ADMIN_EMAIL = os.getenv('ADMIN_EMAIL', 'admin@school.com')
ADMIN_USERNAME = os.getenv('ADMIN_USERNAME', 'admin')
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'admin1234')

app = create_app()


def main():
    with app.app_context():
        user = User.query.filter_by(email=ADMIN_EMAIL).first()
        if user:
            user.set_password(ADMIN_PASSWORD)
            user.is_active = True
            if getattr(user, 'role', None) != 'admin':
                user.role = 'admin'
            db.session.commit()
            print(f"✓ Updated existing admin password for {ADMIN_EMAIL}")
        else:
            user = User(
                username=ADMIN_USERNAME,
                email=ADMIN_EMAIL,
                role='admin',
                is_active=True,
            )
            user.set_password(ADMIN_PASSWORD)
            db.session.add(user)
            db.session.commit()
            print(f"✓ Created admin user {ADMIN_EMAIL}")


if __name__ == '__main__':
    main()
