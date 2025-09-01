from flask import Blueprint, render_template, redirect, url_for
from flask_login import current_user

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def home():
    # إذا كان المستخدم مسجل دخول، وجهه حسب دوره
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('admin.dashboard'))
        elif current_user.role == 'teacher':
            return redirect(url_for('teacher_portal.dashboard'))
        else:
            return render_template('home.html')
    else:
        # إذا لم يكن مسجل دخول، وجهه لصفحة تسجيل الدخول
        return redirect(url_for('auth.login'))
