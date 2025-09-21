from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from app.models import User
from app import db

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    # إذا كان المستخدم مسجل دخول بالفعل، وجهه إلى لوحة التحكم
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('admin.dashboard'))
        elif current_user.role == 'teacher':
            return redirect(url_for('teacher_portal.dashboard'))
        else:
            return redirect(url_for('main.home'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        print(f"[DEBUG] Login attempt: email={email}")
        
        user = User.query.filter_by(email=email).first()
        
        if user:
            print(f"[DEBUG] User found: {user.username}, active={user.is_active}, role={user.role}")
            password_valid = user.check_password(password)
            print(f"[DEBUG] Password valid: {password_valid}")
            
            if password_valid and user.is_active:
                # استخدام Flask-Login لتسجيل الدخول
                login_user(user, remember=True)
                print(f"[DEBUG] Login successful for {user.email}")
                flash('تم تسجيل الدخول بنجاح', 'success')
                
                # التوجيه حسب نوع المستخدم
                if user.role == 'admin':
                    return redirect(url_for('admin.dashboard'))
                elif user.role == 'teacher':
                    return redirect(url_for('teacher_portal.dashboard'))
                else:
                    return redirect(url_for('main.home'))
            else:
                print(f"[DEBUG] Login failed: password_valid={password_valid}, active={user.is_active}")
                flash('البريد الإلكتروني أو كلمة المرور غير صحيحة أو الحساب غير نشط', 'danger')
        else:
            print(f"[DEBUG] User not found for email: {email}")
            flash('البريد الإلكتروني أو كلمة المرور غير صحيحة أو الحساب غير نشط', 'danger')
    
    return render_template('login.html')

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('تم تسجيل الخروج بنجاح', 'info')
    return redirect(url_for('auth.login'))
