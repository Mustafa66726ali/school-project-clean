from functools import wraps
from flask import redirect, url_for, flash
from flask_login import current_user, login_required


def teacher_required(view_func):
    @wraps(view_func)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or getattr(current_user, 'role', None) != 'teacher':
            flash('غير مصرح لك بالوصول إلى لوحة المدرس', 'danger')
            return redirect(url_for('auth.login'))
        return view_func(*args, **kwargs)
    return wrapper
