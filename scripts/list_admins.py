# -*- coding: utf-8 -*-
from app import create_app
from app.models.user import User

app = create_app()

if __name__ == '__main__':
    with app.app_context():
        admins = User.query.filter_by(role='admin').all()
        if not admins:
            print('No admin users found')
        else:
            for u in admins:
                print(f"id={u.id} | username={u.username} | email={u.email} | active={u.is_active}")
