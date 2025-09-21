from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask import current_app
from flask_login import login_required, current_user
from app.models.teacher import Teacher
from app.models.user import User
from app.models.salary_payment import SalaryPayment
from app.models.teacher_bonus import TeacherBonus
from app.models.teacher_advance import TeacherAdvance
from app.models.employee_salary import EmployeeSalary
from app.models.financial import FinancialSummary, Expense
from app import db
from werkzeug.utils import secure_filename
from PIL import Image
import io
import os
import time
from app.models.teacher_notification import TeacherNotification
from app.models.admin_notification import AdminNotification
from datetime import datetime, date
from app.realtime import broadcaster
from app.models.school_settings import SchoolSettings
from datetime import timedelta

teacher_bp = Blueprint('teacher', __name__, url_prefix='/teachers')


@teacher_bp.route('/add_salary_confirmed/<int:teacher_id>', methods=['POST'])
@login_required
def add_salary_confirmed(teacher_id):
    """إضافة مرتب للمدرس مع خصمه من الميزانية"""
    try:
        teacher = Teacher.query.get_or_404(teacher_id)
        data = request.get_json()
        # تحقق من دورة الصرف
        settings = SchoolSettings.get_or_create()
        days = int(settings.payroll_cycle_days) if settings and settings.payroll_cycle_days else None
        if days and settings.payroll_last_distributed_at:
            next_due = settings.payroll_last_distributed_at + timedelta(days=days)
            if datetime.utcnow() < next_due:
                return jsonify({'success': False, 'message': 'لا يمكن صرف المرتب قبل حلول موعد دورة الصرف المحددة'}), 400
        # المبلغ المُرسل يكون بوحدة "ألف" (thousands).
        # نحوله إلى جنيه أولاً ثم نخزنه مضروباً في 1000 داخل قاعدة البيانات.
        salary_thousands = float(data.get('salary_amount', teacher.monthly_salary))  # بالألف
        salary_pounds = salary_thousands * 1000.0  # بالجنيه
        
        # التحقق من الرصيد المتاح
        available_balance = FinancialSummary.get_available_balance()
        
        # نقارن بالجنيه لأن المتاح محسوب بالجنيه
        if available_balance < salary_pounds:
            return jsonify({
                'success': False,
                'message': f'الرصيد المتاح ({available_balance:,.0f} ج.س) غير كافي لصرف المرتب ({salary_pounds:,.0f} ج.س)'
            })
        
        # إضافة المرتب إلى محفظة المدرس (EmployeeSalary)
        from app.models.employee_salary import EmployeeSalary
        # نخزّن في قاعدة البيانات مضروباً في 1000 (precision)، بعد تحويل الألف إلى جنيه
        salary_wallet = EmployeeSalary(
            employee_name=teacher.full_name,
            employee_type='teacher',
            employee_id=teacher_id,
            base_salary=salary_pounds * 1000.0,
            advances_deducted=0,
            net_salary=salary_pounds * 1000.0,
            notes=f'مرتب شهري مضاف للمحفظة للمدرس {teacher.full_name}',
            created_by=current_user.id,
            payment_date=datetime.utcnow()
        )

        # لا نسجل كمصروف لأن بطاقة الرصيد المتاح تخصم المرتبات المضافة من خلال EmployeeSalary
        db.session.add(salary_wallet)
        db.session.commit()
        
        # حساب الرصيد الجديد للمدرس بعد السلفيات
        teacher_available_after_advances = teacher.get_available_added_balance_after_advances()
        # وحساب رصيد الميزانية العام الجديد
        new_balance = FinancialSummary.get_available_balance()
        
        return jsonify({
            'success': True,
            'message': f'تم إضافة المرتب بنجاح وخصم {salary_pounds:,.0f} ج.س من الميزانية',
            'salary_amount': salary_pounds,
            'new_balance': float(new_balance),
            'teacher_available_after_advances': float(teacher_available_after_advances),
            'salary_wallet_id': salary_wallet.id
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'حدث خطأ أثناء إضافة المرتب: {str(e)}'
        })

# إنشاء Blueprint منفصل للـ API
api_bp = Blueprint('api', __name__, url_prefix='/api')

@api_bp.route('/budget/available', methods=['GET'])
@login_required
def api_get_available_budget():
    """API للحصول على الرصيد المتاح في الميزانية"""
    try:
        # حساب الرصيد المتاح = إيرادات الطلاب - (المرتبات + الحوافز + المصروفات)
        available_balance = FinancialSummary.get_available_balance()
        
        return jsonify({
            'success': True,
            'available_balance': float(available_balance)
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'خطأ في حساب الرصيد المتاح: {str(e)}'
        })

# مساعد: إيجاد مستخدم المدرّس المستهدف للإشعار
def _find_teacher_user_id(teacher: Teacher) -> int | None:
    # أولاً بالبريد إن وُجد
    if teacher.email:
        u = User.query.filter_by(email=teacher.email, role='teacher').first()
        if u:
            return u.id
    # ثم باسم المستخدم النمطي
    uname = f"teacher{teacher.teacher_number}"
    u = User.query.filter_by(username=uname, role='teacher').first()
    return u.id if u else None

# القوائم القياسية للاستخدام في النماذج
DEGREES = ['بكالوريوس', 'ماجستير', 'دكتوراه', 'دبلوم']
TEACHING_GRADES = [
    'الأولى', 'الثانية', 'الثالثة', 'الرابعة', 'الخامسة', 'السادسة', 
    'السابعة', 'الثامنة', 'التاسعة', 'العاشرة', 'الحادية عشر', 
    'الثانية عشر', 'الثالثة عشر', 'الرابعة عشر'
]
CONTRACT_TYPES = ['دائم', 'مؤقت', 'جزئي']

@teacher_bp.route('/')
@login_required
def index():
    if current_user.role != 'admin':
        flash('غير مصرح لك بالوصول لهذه الصفحة', 'error')
        return redirect(url_for('auth.login'))
    
    search = request.args.get('search', '')
    degree_filter = request.args.get('degree', '')
    contract_filter = request.args.get('contract', '')
    sel_branch = (request.args.get('branch_id') or '').strip()
    
    query = Teacher.query
    
    if search:
        query = query.filter(
            (Teacher.full_name.contains(search)) | 
            (Teacher.teacher_number.contains(search))
        )
    
    if degree_filter:
        query = query.filter(Teacher.academic_degree == degree_filter)
    
    if contract_filter:
        query = query.filter(Teacher.contract_type == contract_filter)
    if sel_branch:
        try:
            query = query.filter(Teacher.branch_id == int(sel_branch))
        except Exception:
            pass
    
    teachers = query.all()
    
    # فروع للفلترة
    from app.models import Branch
    branches = Branch.query.order_by(Branch.name.asc()).all()
    
    return render_template('teachers/index.html', 
                         teachers=teachers,
                         search=search,
                         degree_filter=degree_filter,
                         contract_filter=contract_filter,
                         branches=branches,
                         selected_branch=sel_branch)

@teacher_bp.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    if current_user.role != 'admin':
        flash('غير مصرح لك بإضافة مدرسين', 'error')
        return redirect(url_for('teacher.index'))
    
    if request.method == 'POST':
        try:
            # قراءة الحقول من النموذج
            teacher_number = request.form.get('teacher_number', '').strip()
            full_name = request.form.get('full_name', '').strip()
            academic_degree = request.form.get('academic_degree', '').strip()
            teaching_grade = request.form.get('teaching_grade', '').strip() or None
            contract_type = request.form.get('contract_type', '').strip()
            monthly_salary_str = request.form.get('monthly_salary', '').strip()
            phone = request.form.get('phone', '').strip() or None
            email = request.form.get('email', '').strip() or None
            address = request.form.get('address', '').strip() or None
            hire_date_str = request.form.get('hire_date', '').strip()
            is_active = True if request.form.get('is_active') else False

            # تحقق من الرقم الوظيفي الفريد
            existing_teacher = Teacher.query.filter_by(teacher_number=teacher_number).first()
            if existing_teacher:
                flash('رقم المدرس موجود مسبقاً', 'error')
                return render_template('teachers/add_edit.html', teacher=None, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)

            # تحقق من البريد الإلكتروني للمدرس إذا تم إدخاله
            if email:
                existing_teacher_email = Teacher.query.filter_by(email=email).first()
                if existing_teacher_email:
                    flash('البريد الإلكتروني للمدرس مستخدم مسبقاً', 'error')
                    return render_template('teachers/add_edit.html', teacher=None, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)

            # تجهيز قيم المرتب وتاريخ التعيين
            monthly_salary = float(monthly_salary_str) if monthly_salary_str else None
            hire_date = datetime.strptime(hire_date_str, '%Y-%m-%d').date() if hire_date_str else None

            # إنشاء سجل المدرس
            teacher = Teacher(
                teacher_number=teacher_number,
                full_name=full_name,
                academic_degree=academic_degree,
                teaching_grade=teaching_grade,
                contract_type=contract_type,
                monthly_salary=monthly_salary,
                phone=phone,
                email=email,
                address=address,
                hire_date=hire_date,
                is_active=is_active
            )

            db.session.add(teacher)
            db.session.flush()  # للحصول على ID المدرس

            # معالجة رفع الصورة إن وُجدت (قبول أي حجم ثم ضغط/تصغير للتخزين)
            file = request.files.get('photo')
            if file and getattr(file, 'filename', '').strip():
                filename = secure_filename(file.filename)
                _, ext = os.path.splitext(filename)
                allowed = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
                ext = ext.lower()
                if ext not in allowed:
                    db.session.rollback()
                    flash('صيغة الصورة غير مسموحة. الصيغ المسموحة: JPG, PNG, GIF, WEBP', 'error')
                    return render_template('teachers/add_edit.html', teacher=None, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)

                upload_dir = os.path.join(current_app.root_path, 'static', 'uploads', 'teachers')
                os.makedirs(upload_dir, exist_ok=True)
                unique = f"t_{teacher.id}_{int(time.time())}"
                # نحفظ كـ WEBP مضغوط دائمًا لتقليل الحجم على القرص
                final_name = f"{unique}.webp"
                abs_path = os.path.join(upload_dir, final_name)
                try:
                    img = Image.open(file.stream)
                    img = img.convert('RGB')
                    # تقليص الأبعاد القصوى إلى 1600 بكسل للمحور الأكبر
                    max_dim = 1600
                    w, h = img.size
                    if max(w, h) > max_dim:
                        scale = max_dim / float(max(w, h))
                        new_size = (int(w * scale), int(h * scale))
                        try:
                            resample = Image.Resampling.LANCZOS
                        except Exception:
                            resample = Image.LANCZOS
                        img = img.resize(new_size, resample)
                    img.save(abs_path, format='WEBP', quality=85, method=6)
                except Exception as e:
                    db.session.rollback()
                    flash('تعذّر معالجة الصورة. يرجى اختيار ملف صورة صالح', 'error')
                    return render_template('teachers/add_edit.html', teacher=None, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)
                # تخزين المسار النسبي داخل static/
                teacher.photo_filename = os.path.join('uploads', 'teachers', final_name).replace('\\', '/')

            # إنشاء حساب مستخدم للمدرس
            username = f"teacher{teacher.teacher_number}"
            user_email = email if email else f"teacher{teacher.teacher_number}@school.edu"
            default_password = f"teacher{teacher.teacher_number}"

            # التحقق من فريدة اسم المستخدم والبريد الإلكتروني للمستخدم
            if User.query.filter_by(username=username).first():
                db.session.rollback()
                flash('اسم المستخدم موجود مسبقاً. يرجى اختيار رقم وظيفي مختلف.', 'error')
                return render_template('teachers/add_edit.html', teacher=None, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)
            if User.query.filter_by(email=user_email).first():
                db.session.rollback()
                flash('البريد الإلكتروني للمستخدم مستخدم مسبقاً', 'error')
                return render_template('teachers/add_edit.html', teacher=None, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)

            user = User(
                username=username,
                email=user_email,
                role='teacher',
                is_active=is_active
            )
            user.set_password(default_password)

            db.session.add(user)
            db.session.commit()

            # Send notification about new teacher
            from app.services.notification_service import NotificationTriggers
            NotificationTriggers.teacher_added(teacher.full_name, current_user.id)

            flash(f"تم إضافة المدرس بنجاح. بيانات الحساب - اسم المستخدم: {username}، البريد الإلكتروني: {user_email}، كلمة المرور: {default_password}", 'success')
            return redirect(url_for('teacher.index'))
        except ValueError:
            db.session.rollback()
            flash('قيمة غير صحيحة في الحقول المدخلة', 'error')
            return render_template('teachers/add_edit.html', teacher=None, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)
        except Exception as e:
            db.session.rollback()
            flash(f'حدث خطأ: {str(e)}', 'error')
            return render_template('teachers/add_edit.html', teacher=None, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)

    return render_template('teachers/add_edit.html', teacher=None, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)

@teacher_bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    if current_user.role != 'admin':
        flash('غير مصرح لك بتعديل بيانات المدرسين', 'error')
        return redirect(url_for('teacher.index'))
    
    teacher = Teacher.query.get_or_404(id)
    
    if request.method == 'POST':
        try:
            # التحقق من عدم وجود رقم مدرس مكرر (باستثناء المدرس الحالي)
            existing_teacher = Teacher.query.filter(
                Teacher.teacher_number == request.form['teacher_number'],
                Teacher.id != id
            ).first()
            if existing_teacher:
                flash('رقم المدرس موجود مسبقاً', 'error')
                return render_template('teachers/add_edit.html', teacher=teacher, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)

            # تحقق من البريد الإلكتروني للمدرس عند التعديل
            new_email = (request.form.get('email', '') or '').strip() or None
            if new_email:
                existing_teacher_email = Teacher.query.filter(
                    Teacher.email == new_email,
                    Teacher.id != id
                ).first()
                if existing_teacher_email:
                    flash('البريد الإلكتروني للمدرس مستخدم مسبقاً', 'error')
                    return render_template('teachers/add_edit.html', teacher=teacher, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)

            old_number = teacher.teacher_number

            teacher.teacher_number = request.form['teacher_number']
            teacher.full_name = request.form['full_name']
            teacher.academic_degree = request.form['academic_degree']
            teacher.teaching_grade = request.form.get('teaching_grade', '').strip() or None
            teacher.contract_type = request.form['contract_type']

            monthly_salary_str = request.form.get('monthly_salary', '').strip()
            teacher.monthly_salary = float(monthly_salary_str) if monthly_salary_str else None

            teacher.phone = (request.form.get('phone', '') or '').strip() or None
            teacher.email = new_email
            teacher.address = (request.form.get('address', '') or '').strip() or None

            hire_date_str = request.form.get('hire_date', '').strip()
            teacher.hire_date = datetime.strptime(hire_date_str, '%Y-%m-%d').date() if hire_date_str else None

            teacher.is_active = True if request.form.get('is_active') else False

            # إزالة الصورة إذا طلب المستخدم
            if request.form.get('remove_photo'):
                try:
                    if teacher.photo_filename:
                        old_abs = os.path.join(current_app.root_path, 'static', teacher.photo_filename)
                        if os.path.isfile(old_abs):
                            os.remove(old_abs)
                    teacher.photo_filename = None
                except Exception:
                    # لا نمنع استمرار العملية بسبب خطأ حذف ملف
                    pass

            # استبدال/إضافة صورة جديدة إن وُجدت (ضغط/تصغير للتخزين)
            file = request.files.get('photo')
            if file and getattr(file, 'filename', '').strip():
                filename = secure_filename(file.filename)
                _, ext = os.path.splitext(filename)
                allowed = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
                ext = ext.lower()
                if ext not in allowed:
                    db.session.rollback()
                    flash('صيغة الصورة غير مسموحة. الصيغ المسموحة: JPG, PNG, GIF, WEBP', 'error')
                    return render_template('teachers/add_edit.html', teacher=teacher, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)

                # حذف القديمة إن وُجدت
                try:
                    if teacher.photo_filename:
                        old_abs = os.path.join(current_app.root_path, 'static', teacher.photo_filename)
                        if os.path.isfile(old_abs):
                            os.remove(old_abs)
                except Exception:
                    pass

                upload_dir = os.path.join(current_app.root_path, 'static', 'uploads', 'teachers')
                os.makedirs(upload_dir, exist_ok=True)
                unique = f"t_{teacher.id}_{int(time.time())}"
                final_name = f"{unique}.webp"
                abs_path = os.path.join(upload_dir, final_name)
                try:
                    img = Image.open(file.stream)
                    img = img.convert('RGB')
                    max_dim = 1600
                    w, h = img.size
                    if max(w, h) > max_dim:
                        scale = max_dim / float(max(w, h))
                        new_size = (int(w * scale), int(h * scale))
                        try:
                            resample = Image.Resampling.LANCZOS
                        except Exception:
                            resample = Image.LANCZOS
                        img = img.resize(new_size, resample)
                    img.save(abs_path, format='WEBP', quality=85, method=6)
                except Exception:
                    db.session.rollback()
                    flash('تعذّر معالجة الصورة. يرجى اختيار ملف صورة صالح', 'error')
                    return render_template('teachers/add_edit.html', teacher=teacher, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)
                teacher.photo_filename = os.path.join('uploads', 'teachers', final_name).replace('\\', '/')

            # تحديث/إنشاء بيانات المستخدم المرتبط
            username_old = f"teacher{old_number}"
            username_new = f"teacher{teacher.teacher_number}"
            user = User.query.filter_by(username=username_old).first()
            if not user:
                user = User.query.filter_by(username=username_new).first()

            if user:
                # التحقق من فريدة اسم المستخدم عند تغييره
                if username_new != user.username and User.query.filter(User.username == username_new, User.id != user.id).first():
                    db.session.rollback()
                    flash('اسم المستخدم الجديد مستخدم مسبقاً لمستخدم آخر', 'error')
                    return render_template('teachers/add_edit.html', teacher=teacher, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)

                user.username = username_new

                # ضبط البريد الإلكتروني للمستخدم
                desired_email = new_email if new_email else f"teacher{teacher.teacher_number}@school.edu"
                if User.query.filter(User.email == desired_email, User.id != user.id).first():
                    db.session.rollback()
                    flash('البريد الإلكتروني للمستخدم مستخدم مسبقاً', 'error')
                    return render_template('teachers/add_edit.html', teacher=teacher, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)
                user.email = desired_email
                user.is_active = teacher.is_active
            else:
                # إنشاء مستخدم جديد إذا لم يكن موجوداً
                desired_email = new_email if new_email else f"teacher{teacher.teacher_number}@school.edu"
                if User.query.filter_by(username=username_new).first():
                    db.session.rollback()
                    flash('اسم المستخدم المرتبط بهذا المدرس مستخدم مسبقاً', 'error')
                    return render_template('teachers/add_edit.html', teacher=teacher, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)
                if User.query.filter_by(email=desired_email).first():
                    db.session.rollback()
                    flash('البريد الإلكتروني للمستخدم مستخدم مسبقاً', 'error')
                    return render_template('teachers/add_edit.html', teacher=teacher, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)
                user = User(
                    username=username_new,
                    email=desired_email,
                    role='teacher',
                    is_active=teacher.is_active
                )
                user.set_password(f"teacher{teacher.teacher_number}")
                db.session.add(user)

            db.session.commit()
            flash('تم تحديث بيانات المدرس بنجاح', 'success')
            return redirect(url_for('teacher.index'))

        except Exception as e:
            db.session.rollback()
            flash(f'حدث خطأ: {str(e)}', 'error')

    return render_template('teachers/add_edit.html', teacher=teacher, degrees=DEGREES, teaching_grades=TEACHING_GRADES, contract_types=CONTRACT_TYPES)

@teacher_bp.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    if current_user.role != 'admin':
        flash('غير مصرح لك بحذف المدرسين', 'error')
        return redirect(url_for('teacher.index'))
    
    teacher = Teacher.query.get_or_404(id)
    
    try:
        # حذف المستخدم المرتبط (حسب اسم المستخدم النمطي)
        user = User.query.filter_by(username=f"teacher{teacher.teacher_number}").first()
        if user:
            db.session.delete(user)

        db.session.delete(teacher)
        db.session.commit()
        flash('تم حذف المدرس بنجاح', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'حدث خطأ: {str(e)}', 'error')
    
    return redirect(url_for('teacher.index'))

@teacher_bp.route('/view/<int:id>')
@login_required
def view(id):
    if current_user.role != 'admin':
        flash('غير مصرح لك بعرض تفاصيل المدرسين', 'error')
        return redirect(url_for('teacher.index'))
    
    teacher = Teacher.query.get_or_404(id)
    # جلب جميع المواد التي يدرسها المدرس
    subjects = teacher.subjects  # many-to-many
    # لكل مادة، جلب الفصول المرتبطة بها
    subject_classrooms = {subject.id: subject.classrooms for subject in subjects}

    # حساب الأرصدة المطلوبة وتمريرها للقالب لتجنب الاعتماد على نداءات Jinja لأساليب قد لا تُحمَّل في بعض الحالات
    try:
        total_added = float(teacher.get_total_added_salary() or 0.0)
        total_bonuses = float(teacher.get_total_bonuses() or 0.0)
        total_paid = float(teacher.get_total_paid() or 0.0)
        remaining_advances = float(teacher.get_remaining_advances() or 0.0)
        # الرصيد المتاح قبل السلف = (المرتبات المضافة + الحوافز) - المصروف فعليًا
        available_balance = max(0.0, (total_added + total_bonuses) - total_paid)
        # الرصيد المتاح بعد السلف = الرصيد قبل السلف - السلفيات غير المسددة
        available_after_advances = max(0.0, available_balance - remaining_advances)
    except Exception:
        # في حال أي خطأ غير متوقع، نضمن تمرير قيم صفرية آمنة للقالب
        total_added = 0.0
        total_bonuses = 0.0
        total_paid = 0.0
        remaining_advances = 0.0
        available_balance = 0.0
        available_after_advances = 0.0

    # بيانات مالية إضافية لمطابقة صفحة العامل
    try:
        from sqlalchemy import func
        from app.models.teacher_advance import TeacherAdvance
        from app.models.financial import FinancialSummary
        advances = TeacherAdvance.query.filter_by(teacher_id=teacher.id).order_by(TeacherAdvance.created_at.desc()).all()
        last_advance = advances[0] if advances else None
        budget_available = float(FinancialSummary.get_available_balance() or 0.0)
    except Exception:
        advances = []
        last_advance = None
        budget_available = 0.0

    def fmt_thousands(n: float) -> str:
        v = float(n or 0) / 1000.0
        s = f"{int(v)}" if abs(v - int(v)) < 1e-9 else f"{v:.1f}"
        return f"{s} ألف"
    def fmt_pounds(n: float) -> str:
        try:
            val = int(round(float(n or 0)))
        except Exception:
            val = 0
        return f"{val:,} جنيه"

    # الرصيد المتاح للمدرس = إجمالي المرتبات المضافة (EmployeeSalary) - متبقي السلفيات - الرواتب المصروفة فعليًا
    try:
        from app.models.employee_salary import EmployeeSalary
        from sqlalchemy import func
        added_raw = db.session.query(func.coalesce(func.sum(EmployeeSalary.net_salary), 0)).filter(
            EmployeeSalary.employee_type == 'teacher', EmployeeSalary.employee_id == teacher.id
        ).scalar() or 0.0
        added_gbp = float(added_raw) / 1000.0  # مخزن ×1000
    except Exception:
        added_gbp = 0.0
    # مجموع ما صُرف فعليًا من رواتب المدرس (SalaryPayment.amount بالجنيه)
    from app.models.salary_payment import SalaryPayment
    total_paid_teacher = db.session.query(func.coalesce(func.sum(SalaryPayment.amount), 0)).filter(
        SalaryPayment.teacher_id == teacher.id
    ).scalar() or 0.0
    teacher_available = max(0.0, added_gbp - float(remaining_advances or 0.0) - float(total_paid_teacher or 0.0))

    return render_template(
        'teachers/view_standalone.html',
        teacher=teacher,
        subjects=subjects,
        subject_classrooms=subject_classrooms,
        # إجماليات منطق المدرس الحالي
        available_balance=available_balance,
        available_after_advances=available_after_advances,
        total_bonuses=total_bonuses,
        remaining_advances=remaining_advances,
        total_added_salaries=total_added,
        total_paid_expenses=total_paid,
        # سياق جديد للعرض المستقل
        advances=advances,
        last_advance=last_advance,
        budget_available=budget_available,
        budget_available_fmt=fmt_thousands(budget_available),
        total_added_fmt=fmt_thousands(added_gbp),
        total_bonuses_fmt=fmt_thousands(total_bonuses),
        remaining_advances_fmt=fmt_thousands(remaining_advances),
        teacher_available_fmt=fmt_thousands(teacher_available),
        teacher_available_pounds_fmt=fmt_pounds(teacher_available),
    )

@teacher_bp.route('/pay_salary/<int:id>', methods=['POST'])
@login_required
def pay_salary(id):
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'غير مصرح لك بصرف المرتبات'}), 403
    
    teacher = Teacher.query.get_or_404(id)
    
    try:
        amount = float(request.json.get('amount', 0))
        notes = request.json.get('notes', '')
        
        if amount <= 0:
            return jsonify({'success': False, 'message': 'يجب أن يكون المبلغ أكبر من صفر'})
        
        # التحقق من الرصيد المتاح بناءً على المرتبات المُضافة مطروحًا منها المصروفات والسلفيات المتبقية
        available_balance = teacher.get_available_added_balance_after_advances()
        if amount > available_balance:
            return jsonify({'success': False, 'message': f'المبلغ أكبر من الرصيد المتاح ({available_balance:,.0f} ألف ج.س)'})
        
        # خصم السلفيات تلقائياً من المبلغ المدفوع
        deductions = teacher.auto_deduct_advances(amount)
        
        # إنشاء سجل الدفع
        payment_notes = notes
        if deductions:
            deduction_details = []
            for deduction in deductions:
                deduction_details.append(f"خصم {deduction['deduction_amount']:,.0f} من السلفة رقم {deduction['advance_id']}")
            if payment_notes:
                payment_notes += " | " + " | ".join(deduction_details)
            else:
                payment_notes = " | ".join(deduction_details)
        
        payment = SalaryPayment(
            teacher_id=teacher.id,
            amount=amount,
            notes=payment_notes,
            created_by=current_user.id
        )
        
        db.session.add(payment)
        db.session.commit()
        # إشعار المدرّس
        try:
            uid = _find_teacher_user_id(teacher)
            if uid:
                notif = TeacherNotification(
                    recipient_user_id=uid,
                    title=f"تم صرف مرتب بقيمة {amount:,.0f} ألف ج.س",
                    body=payment_notes or None,
                    url=url_for('teacher_portal.salaries')
                )
                db.session.add(notif)
                db.session.commit()
                # بث فوري للمدرّس
                try:
                    broadcaster.publish(uid, {"kind": "teacher_notification", "title": notif.title})
                except Exception:
                    pass
        except Exception:
            db.session.rollback()
        # إشعار الأدمن
        try:
            admin_notif = AdminNotification(
                recipient_user_id=current_user.id,
                title=f"تم صرف مرتب للمدرس {teacher.full_name} بقيمة {amount:,.0f} ألف ج.س",
                body=payment_notes or None,
                url=url_for('teacher.view', id=teacher.id)
            )
            db.session.add(admin_notif)
            db.session.commit()
            # بث فوري للأدمن الحالي
            try:
                broadcaster.publish(current_user.id, {"kind": "admin_notification", "title": admin_notif.title})
            except Exception:
                pass
        except Exception:
            db.session.rollback()
        
        # حساب الرصيد الجديد وفق نفس المنطق
        new_balance = teacher.get_available_added_balance_after_advances()
        
        return jsonify({
            'success': True,
            'message': f'تم صرف {amount:,.0f} ألف ج.س بنجاح',
            'new_balance': float(new_balance),
            'payment_date': payment.payment_date.strftime('%Y-%m-%d %H:%M')
        })
        
    except ValueError:
        return jsonify({'success': False, 'message': 'مبلغ غير صحيح'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'حدث خطأ: {str(e)}'})

@teacher_bp.route('/add_salary/<int:id>', methods=['POST'])
@login_required
def add_salary(id):
    """إنشاء سجل مرتب (EmployeeSalary) يدويًا من واجهة المدير"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'غير مصرح لك بإضافة المرتبات'}), 403

    teacher = Teacher.query.get_or_404(id)

    try:
        data = request.get_json(force=True) or {}
        # المبلغ بوحدة "ألف". نحوله للجنيه ثم نخزّنه مضروباً في 1000 داخل قاعدة البيانات.
        amount_thousands = float(data.get('amount', 0) or 0)
        amount_pounds = amount_thousands * 1000.0
        description = (data.get('description') or '').strip()

        if amount_thousands <= 0:
            return jsonify({'success': False, 'message': 'يجب أن يكون المبلغ أكبر من صفر'})

        salary = EmployeeSalary(
            employee_name=teacher.full_name,
            employee_type='teacher',
            employee_id=teacher.id,
            base_salary=amount_pounds * 1000.0,
            advances_deducted=0,
            net_salary=amount_pounds * 1000.0,
            notes=description,
            created_by=current_user.id,
            payment_date=datetime.utcnow()
        )

        db.session.add(salary)
        db.session.commit()

        # إشعار المدرّس بإضافة مرتب جديد
        try:
            uid = _find_teacher_user_id(teacher)
            if uid:
                month_label = salary.payment_date.strftime('%Y-%m') if salary.payment_date else ''
                notif = TeacherNotification(
                    recipient_user_id=uid,
                    title=f"تم إضافة مرتب جديد بقيمة {amount_thousands:,.0f} ألف ج.س",
                    body=(description or '') + (f" | شهر {month_label}" if month_label else ''),
                    url=url_for('teacher_portal.salaries')
                )
                db.session.add(notif)
                db.session.commit()
                try:
                    broadcaster.publish(uid, {"kind": "teacher_notification", "title": notif.title})
                except Exception:
                    pass
        except Exception:
            db.session.rollback()

        # إشعار الأدمن بإضافة مرتب
        try:
            admin_notif = AdminNotification(
                recipient_user_id=current_user.id,
                title=f"تم إنشاء سجل مرتب (يدوي) للمدرس {teacher.full_name} بقيمة {amount_thousands:,.0f} ألف ج.س",
                body=description or None,
                url=url_for('teacher.view', id=teacher.id)
            )
            db.session.add(admin_notif)
            db.session.commit()
            try:
                broadcaster.publish(current_user.id, {"kind": "admin_notification", "title": admin_notif.title})
            except Exception:
                pass
        except Exception:
            db.session.rollback()

        return jsonify({'success': True, 'message': 'تم إضافة المرتب بنجاح', 'salary': salary.to_dict()})

    except ValueError:
        return jsonify({'success': False, 'message': 'مبلغ غير صحيح'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'حدث خطأ: {str(e)}'})

@teacher_bp.route('/add_bonus/<int:id>', methods=['POST'])
@login_required
def add_bonus(id):
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'غير مصرح لك بإضافة الحوافز'}), 403
    
    teacher = Teacher.query.get_or_404(id)
    
    try:
        payload = request.get_json(force=True, silent=True) or {}
        amount = float(payload.get('amount', 0) or 0)
        reason = (payload.get('reason') or '').strip()
        notes = (payload.get('notes') or '').strip()
        
        if amount <= 0:
            return jsonify({'success': False, 'message': 'يجب أن يكون مبلغ الحافز أكبر من صفر'})
        
        if not reason.strip():
            return jsonify({'success': False, 'message': 'يجب إدخال سبب الحافز'})
        
        # إنشاء سجل الحافز
        bonus = TeacherBonus(
            teacher_id=teacher.id,
            amount=amount,
            reason=reason,
            notes=notes,
            created_by=current_user.id
        )
        
        db.session.add(bonus)
        db.session.commit()
        # إشعار المدرّس بالحافز
        try:
            uid = _find_teacher_user_id(teacher)
            if uid:
                notif = TeacherNotification(
                    recipient_user_id=uid,
                    title=f"تم إضافة حافز بقيمة {amount:,.0f} ألف ج.س",
                    body=reason if reason else notes or None,
                    url=url_for('teacher_portal.accounting')
                )
                db.session.add(notif)
                db.session.commit()
                try:
                    broadcaster.publish(uid, {"kind": "teacher_notification", "title": notif.title})
                except Exception:
                    pass
        except Exception:
            db.session.rollback()
        # إشعار الأدمن بالحافز
        try:
            admin_notif = AdminNotification(
                recipient_user_id=current_user.id,
                title=f"تم إضافة حافز للمدرس {teacher.full_name} بقيمة {amount:,.0f} ألف ج.س",
                body=(reason or notes) or None,
                url=url_for('teacher.view', id=teacher.id)
            )
            db.session.add(admin_notif)
            db.session.commit()
            try:
                broadcaster.publish(current_user.id, {"kind": "admin_notification", "title": admin_notif.title})
            except Exception:
                pass
        except Exception:
            db.session.rollback()
        
        # حساب الأرصدة الجديدة وفق المعادلة النهائية:
        # (المرتبات المضافة + الحوافز) - المصروفات - السلفيات المتبقية
        available_after_advances = float(teacher.get_available_added_balance_with_bonuses_after_advances() or 0)
        total_bonuses = float(teacher.get_total_bonuses() or 0)
        remaining_advances = float(teacher.get_remaining_advances() or 0)
        total_added = float(teacher.get_total_added_salary() or 0)
        total_paid = float(teacher.get_total_paid() or 0)

        return jsonify({
            'success': True,
            'message': f'تم إضافة حافز {amount:,.0f} ألف ج.س بنجاح',
            'available_after_advances': float(available_after_advances),
            'total_bonuses': float(total_bonuses or 0),
            'remaining_advances': float(remaining_advances or 0),
            'total_added_salaries': float(total_added or 0),
            'total_paid_expenses': float(total_paid or 0),
            'bonus': {
                'id': bonus.id,
                'amount': float(bonus.amount or 0),
                'reason': bonus.reason,
                'notes': bonus.notes,
                'date': bonus.bonus_date.strftime('%Y-%m-%d %H:%M') if bonus.bonus_date else None
            }
        })
        
    except ValueError:
        return jsonify({'success': False, 'message': 'مبلغ غير صحيح'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'حدث خطأ: {str(e)}'})

@teacher_bp.route('/give_advance/<int:id>', methods=['POST'])
@login_required
def give_advance(id):
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'غير مصرح لك بإعطاء السلفيات'}), 403
    
    teacher = Teacher.query.get_or_404(id)
    
    try:
        # اجعل القراءة من JSON أكثر متانة تحسباً لاختلاف ترويسة المحتوى
        payload = request.get_json(force=True, silent=True) or {}
        # توقع أن المبلغ بوحدة "ألف ج.س" كما في الواجهة
        amount = float(payload.get('amount', 0) or 0)
        notes = (payload.get('notes') or '').strip()
        
        if amount <= 0:
            return jsonify({'success': False, 'message': 'يجب أن يكون مبلغ السلفة أكبر من صفر'})
        
        # التحقق من إمكانية أخذ السلفة
        can_take, message = teacher.can_take_advance(amount)
        if not can_take:
            return jsonify({'success': False, 'message': message})
        
        # إنشاء سجل السلفة
        advance = TeacherAdvance(
            teacher_id=teacher.id,
            amount=amount,
            remaining_amount=amount,  # في البداية المبلغ المتبقي = المبلغ الكامل
            notes=notes,
            created_by=current_user.id
        )
        
        db.session.add(advance)
        db.session.commit()
        # إشعار المدرّس بالسلفة
        try:
            uid = _find_teacher_user_id(teacher)
            if uid:
                notif = TeacherNotification(
                    recipient_user_id=uid,
                    title=f"تم منحك سلفة بقيمة {amount:,.0f} ألف ج.س",
                    body=notes or None,
                    url=url_for('teacher_portal.accounting')
                )
                db.session.add(notif)
                db.session.commit()
                try:
                    broadcaster.publish(uid, {"kind": "teacher_notification", "title": notif.title})
                except Exception:
                    pass
        except Exception:
            db.session.rollback()
        # إشعار الأدمن بالسلفة
        try:
            admin_notif = AdminNotification(
                recipient_user_id=current_user.id,
                title=f"تم منح سلفة للمدرس {teacher.full_name} بقيمة {amount:,.0f} ألف ج.س",
                body=notes or None,
                url=url_for('teacher.view', id=teacher.id)
            )
            db.session.add(admin_notif)
            db.session.commit()
            try:
                broadcaster.publish(current_user.id, {"kind": "admin_notification", "title": admin_notif.title})
            except Exception:
                pass
        except Exception:
            db.session.rollback()
        
        # حساب الأرصدة الجديدة وفق منطق المرتبات المُضافة
        new_balance = float(teacher.get_available_added_balance_after_advances() or 0)
        total_advances = float(teacher.get_total_advances() or 0)
        remaining_advances = float(teacher.get_remaining_advances() or 0)
        
        return jsonify({
            'success': True,
            'message': f'تم إعطاء سلفة {amount:,.0f} ألف ج.س بنجاح',
            'new_balance': new_balance,
            'total_advances': total_advances,
            'remaining_advances': remaining_advances,
            'advance_date': advance.advance_date.strftime('%Y-%m-%d %H:%M')
        })
        
    except ValueError:
        return jsonify({'success': False, 'message': 'مبلغ غير صحيح'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'حدث خطأ: {str(e)}'})

@teacher_bp.route('/repay_advance/<int:advance_id>', methods=['POST'])
@login_required
def repay_advance(advance_id):
    """سداد سلفة (كلياً أو جزئياً)"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'غير مصرح لك بسداد السلفيات'}), 403
    
    advance = TeacherAdvance.query.get_or_404(advance_id)
    teacher = advance.teacher
    
    try:
        from decimal import Decimal
        amount = Decimal(str(request.json.get('amount', 0)))
        notes = request.json.get('notes', '')
        
        if amount <= 0:
            return jsonify({'success': False, 'message': 'يجب أن يكون مبلغ السداد أكبر من صفر'})
        
        if amount > advance.remaining_amount:
            return jsonify({'success': False, 'message': f'مبلغ السداد أكبر من المتبقي ({advance.remaining_amount:,.0f} ألف ج.س)'})
        
        # خصم المبلغ من السلفة
        advance.remaining_amount -= amount
        
        # إذا تم سداد السلفة بالكامل
        if advance.remaining_amount <= 0:
            advance.is_fully_deducted = True
            advance.remaining_amount = 0
        
        # تحديث ملاحظات السلفة بشكل منظم
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M")
        status_text = "مسددة بالكامل" if advance.remaining_amount <= 0 else "سداد جزئي"
        
        # تنسيق ملاحظة السداد بشكل منظم
        repayment_note = f"""┌──────────────────────────────────────────────────┐
│ 💰 عملية سداد سلفة                                    │
├──────────────────────────────────────────────────┤
│ التاريخ: {current_time}                     │
│ مبلغ السداد: {amount:,.0f} ألف ج.س                      │
│ الحالة: {status_text}                              │"""
        
        if notes:
            repayment_note += f"\n│ ملاحظات: {notes}                                  │"
        
        repayment_note += "\n└──────────────────────────────────────────────────┘"
        
        if advance.notes:
            advance.notes += f'\n\n{repayment_note}'
        else:
            advance.notes = repayment_note
        
        db.session.commit()
        
        # حساب الأرصدة الجديدة
        new_balance = teacher.get_available_balance_with_bonuses()
        remaining_advances = teacher.get_remaining_advances()
        # إشعار الأدمن بالسداد
        try:
            admin_notif = AdminNotification(
                recipient_user_id=current_user.id,
                title=f"تم سداد سلفة للمدرس {teacher.full_name} بمبلغ {float(amount):,.0f} ألف ج.س",
                body=notes or None,
                url=url_for('teacher.view', id=teacher.id)
            )
            db.session.add(admin_notif)
            db.session.commit()
            try:
                broadcaster.publish(current_user.id, {"kind": "admin_notification", "title": admin_notif.title})
            except Exception:
                pass
        except Exception:
            db.session.rollback()
        
        return jsonify({
            'success': True,
            'message': f'تم سداد {float(amount):,.0f} ألف ج.س من السلفة بنجاح',
            'new_balance': float(new_balance),
            'remaining_advances': float(remaining_advances),
            'advance_remaining': float(advance.remaining_amount),
            'is_fully_paid': advance.is_fully_deducted,
            'repayment_date': datetime.now().strftime('%Y-%m-%d %H:%M')
        })
        
    except ValueError:
        return jsonify({'success': False, 'message': 'مبلغ غير صحيح'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'حدث خطأ: {str(e)}'})

@teacher_bp.route('/<int:id>/advances')
@login_required
def teacher_advances_list(id):
    """قائمة سلفيات المدرس للمودال (admin-side)"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'غير مصرح لك بعرض السلفيات'}), 403
    
    teacher = Teacher.query.get_or_404(id)
    
    # جلب جميع السلفيات مرتبة بالأحدث أولاً
    advances = TeacherAdvance.query.filter_by(teacher_id=teacher.id)\
        .order_by(TeacherAdvance.created_at.desc()).all()
    
    return render_template('teachers/advances_modal.html', 
                         teacher=teacher, 
                         advances=advances)
