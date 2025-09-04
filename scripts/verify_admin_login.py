# -*- coding: utf-8 -*-
"""
Verify admin login by inspecting the database directly.
Prints users and checks password for admin@school.com (or ADMIN_EMAIL env) with admin1234 (or ADMIN_PASSWORD env).
"""
import os
from dotenv import load_dotenv

from app import create_app
from app.models.user import User

load_dotenv()

ADMIN_EMAIL = os.getenv('ADMIN_EMAIL', 'admin@school.com')
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'admin1234')

app = create_app()

with app.app_context():
    users = User.query.all()
    print(f"Users count: {len(users)}")
    for u in users:
        print(f"- id={u.id} email={u.email} username={u.username} role={u.role} active={u.is_active}")
    admin = User.query.filter_by(email=ADMIN_EMAIL).first()
    if not admin:
        print(f"No admin with email {ADMIN_EMAIL} found")
    else:
        ok = admin.check_password(ADMIN_PASSWORD)
        print(f"check_password({ADMIN_EMAIL}, {ADMIN_PASSWORD!r}) => {ok}")
