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
            # باقي الأدوار (طالب/ولي أمر..إلخ) — افتح صفحة الهبوط العامة
            return redirect(url_for('admin.landing_public'))
    else:
        # غير مسجل: اعرض صفحة الهبوط العامة بدلاً من صفحة تسجيل الدخول مباشرةً
        return redirect(url_for('admin.landing_public'))
