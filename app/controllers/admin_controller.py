from flask import (
    Blueprint, render_template, request, redirect, url_for, flash,
    send_file, jsonify, current_app, Response
)
from flask_login import login_required, current_user
from app.models import (
    Student, LandingPage, LandingActivity, LandingStaff, LandingGallery
)
from functools import wraps
from werkzeug.utils import secure_filename
import os
import io
from PIL import Image
from itsdangerous import URLSafeTimedSerializer
import segno
from app.models.school_settings import SchoolSettings
from app.models.teacher import Teacher
from app.models.worker import Worker
from app.models.employee_salary import EmployeeSalary
from app.models.worker_finance import SchoolBudget, BudgetLedger
from datetime import datetime, timedelta

admin_bp = Blueprint('admin', __name__)

from app.models import Subject, Classroom
from app.models import Branch
from app.models.landing import LandingPage, LandingActivity, LandingStaff, LandingGallery
from app import db

# تم حذف الدالة المكررة - ستبقى الدالة الأصلية في نهاية الملف

import requests
from flask import jsonify
from datetime import datetime
from app.models.admin_notification import AdminNotification
from app.models.attendance import Attendance
from app.services.promotion_service import PromotionService
from app.services.whatsapp_bot_service import (
    build_class_availability_message,
    parse_level_and_grade_from_text,
    send_whatsapp_reply,
)

# ============== Scientific tools (SymPy) imports ==============
from sympy import (
    symbols, Eq, simplify, solveset, S, Poly, solve, sqrt,
    factor, expand, diff, integrate, limit, N
)
from sympy.parsing.sympy_parser import (
    parse_expr,
    standard_transformations,
    convert_xor,
    implicit_multiplication_application,
)
from sympy.printing.latex import latex as sympy_latex


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('يجب تسجيل الدخول كمدير للوصول لهذه الصفحة', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

# ===================== صفحة الإعدادات (دورة صرف المرتبات) =====================
@admin_bp.route('/admin/settings', methods=['GET'], endpoint='settings')
@admin_required
def settings_page():
    settings = SchoolSettings.get_or_create()
    return render_template('admin/settings.html', settings=settings)

@admin_bp.route('/admin/settings/payroll', methods=['POST'], endpoint='settings_payroll')
@admin_required
def settings_payroll_update():
    s = SchoolSettings.get_or_create()
    try:
        days = int(request.form.get('payroll_cycle_days') or 0)
        s.payroll_cycle_days = days if days > 0 else None
        # لا نغيّر last_distributed هنا
        db.session.commit()
        flash('تم تحديث إعداد دورة صرف المرتبات بنجاح', 'success')
    except Exception as e:
        db.session.rollback()
        flash('خطأ عند تحديث الإعداد: ' + str(e), 'danger')
    return redirect(url_for('admin.settings'))

@admin_bp.route('/admin/settings/distribute_salaries', methods=['POST'], endpoint='distribute_salaries')
@admin_required
def distribute_salaries():
    s = SchoolSettings.get_or_create()
    now = datetime.utcnow()
    # تحقق من الدورة
    if s.payroll_cycle_days and s.payroll_last_distributed_at:
        next_due = s.payroll_last_distributed_at + timedelta(days=int(s.payroll_cycle_days))
        if now < next_due:
            flash('لا يمكن التوزيع قبل حلول موعد الدورة التالية', 'warning')
            return redirect(url_for('admin.settings'))
    # حساب الإجمالي والتحقق من الميزانية
    teachers = Teacher.query.filter_by(is_active=True).all()
    workers = Worker.query.filter_by(is_active=True).all()
    total_pounds = 0.0
    # نجمع مرتبات بالألف -> نحول للجنيه
    for t in teachers:
        if t.monthly_salary and float(t.monthly_salary) > 0:
            total_pounds += float(t.monthly_salary) * 1000.0
    for w in workers:
        if w.monthly_salary and float(w.monthly_salary) > 0:
            total_pounds += float(w.monthly_salary) * 1000.0

    budget = SchoolBudget.get_single()
    force_negative = (request.form.get('force_negative') in ('on', '1', 'true', 'True'))
    if float(budget.available_amount or 0) < total_pounds and not force_negative:
        shortfall = total_pounds - float(budget.available_amount or 0)
        flash(f'الرصيد المتاح لا يكفي لتوزيع جميع المرتبات. العجز: {shortfall:,.0f} جنيه. يمكنك السماح بالتوزيع رغم العجز بتفعيل خيار السماح بالسالب.', 'warning')
        return redirect(url_for('admin.settings'))

    # تنفيذ: إنشاء سجلات EmployeeSalary للجميع وخصم المجموع من الميزانية
    created_count = 0
    try:
        for t in teachers:
            if t.monthly_salary and float(t.monthly_salary) > 0:
                amount_thousands = float(t.monthly_salary)
                pounds = amount_thousands * 1000.0
                es = EmployeeSalary(
                    employee_name=t.full_name,
                    employee_type='teacher',
                    employee_id=t.id,
                    base_salary=pounds * 1000.0,
                    advances_deducted=0,
                    net_salary=pounds * 1000.0,
                    notes='توزيع مرتب دوري',
                    created_by=current_user.id,
                    payment_date=now
                )
                db.session.add(es)
                created_count += 1
        for w in workers:
            if w.monthly_salary and float(w.monthly_salary) > 0:
                amount_thousands = float(w.monthly_salary)
                pounds = amount_thousands * 1000.0
                es = EmployeeSalary(
                    employee_name=w.full_name,
                    employee_type='worker',
                    employee_id=w.id,
                    base_salary=pounds * 1000.0,
                    advances_deducted=0,
                    net_salary=pounds * 1000.0,
                    notes='توزيع مرتب دوري',
                    created_by=current_user.id,
                    payment_date=now
                )
                db.session.add(es)
                created_count += 1
        db.session.flush()
        # خصم الإجمالي مرة واحدة من الميزانية وتوثيقه (يسمح بالسالب إذا كان force_negative)
        budget.available_amount = (budget.available_amount or 0) - total_pounds
        db.session.add(BudgetLedger(ref_type='salary_distribution', ref_id=None, amount=-total_pounds, note=f'Payroll distribution {now:%Y-%m-%d}'))
        # تحديث آخر توزيع
        s.payroll_last_distributed_at = now
        db.session.commit()
        msg = f'تم توزيع المرتبات لعدد {created_count} من الموظفين، وتم خصم الإجمالي من الميزانية.'
        if force_negative and float(budget.available_amount) < 0:
            msg += f' تنبيه: الميزانية أصبحت سالبة ({float(budget.available_amount):,.0f} جنيه).'
        flash(msg, 'success')
    except Exception as e:
        db.session.rollback()
        flash('فشل توزيع المرتبات: ' + str(e), 'danger')
    return redirect(url_for('admin.settings'))

# ===================== بطاقة الطالب: QR للتحقق =====================
@admin_bp.route('/admin/student/<int:student_id>/qr.svg', endpoint='student_qr')
@admin_required
def student_qr(student_id):
    """توليد QR بصيغة SVG يحتوي رابط تحقق موقّع صالح لمدة سنة."""
    # إنشاء توكن موقّع بالسر داخل SECRET_KEY
    secret = current_app.config.get('SECRET_KEY', 'dev-secret')
    s = URLSafeTimedSerializer(secret, salt='student-verify')
    token = s.dumps({'sid': int(student_id)})
    # رابط التحقق العام (خارجي) ليقرأه تطبيق الكاميرا
    verify_url = url_for('verify.student', token=token, _external=True)
    # توليد QR بصيغة SVG بجودة مناسبة للطباعة
    qr = segno.make(verify_url, error='q')  # مستوى تصحيح مرتفع نسبيًا
    import io
    buf = io.BytesIO()
    # scale=4 يعطي كثافة جيدة؛ يمكن ضبطه لاحقًا حسب الطباعة
    qr.save(buf, kind='svg', scale=4, border=1)
    svg_bytes = buf.getvalue()
    return Response(svg_bytes, mimetype='image/svg+xml')

# ===================== قالب ظهر بطاقة الطالب (بدون بيانات شخصية) =====================
@admin_bp.route('/admin/student/<int:student_id>/card/back', endpoint='student_card_back')
@admin_required
def student_card_back(student_id):
    """عرض ظهر البطاقة بخلفية ثابتة فقط للطباعة."""
    return render_template('admin/student_card_back.html')

# ===================== بطاقة الطالب: معاينة وطباعة وجهين =====================
@admin_bp.route('/admin/student/<int:student_id>/card/duplex', endpoint='student_card_duplex')
@admin_required
def student_card_duplex(student_id):
    """عرض الواجهة والظهر معاً للمعاينة والطباعة المزدوجة."""
    from app.models import Student
    student = Student.query.get(student_id)
    if not student:
        flash('الطالب غير موجود', 'danger')
        return redirect(url_for('admin.students'))
    return render_template('admin/student_card_duplex.html', student=student)

# ===================== بطاقة المدرس: QR للتحقق =====================
@admin_bp.route('/admin/teacher/<int:teacher_id>/qr.svg', endpoint='teacher_qr')
@admin_required
def teacher_qr(teacher_id):
    """توليد QR بصيغة SVG يشير إلى صفحة بطاقة المدرس (رابط فريد لكل مدرس)."""
    from app.models.teacher import Teacher
    t = Teacher.query.get_or_404(teacher_id)
    # استخدم رابط بطاقة المدرس كهدف للـ QR لضمان وجود المسار
    target_url = url_for('admin.teacher_card', teacher_id=t.id, _external=True)
    qr = segno.make(target_url, error='q')
    buf = io.BytesIO()
    qr.save(buf, kind='svg', scale=4, border=1)
    svg_bytes = buf.getvalue()
    return Response(svg_bytes, mimetype='image/svg+xml')

# ===================== بطاقة المدرس: معاينة وجه واحد (تلقائياً تشمل الوجهين في الصفحة) =====================
@admin_bp.route('/admin/teacher/<int:teacher_id>/card', endpoint='teacher_card')
@admin_required
def teacher_card(teacher_id):
    from app.models.teacher import Teacher
    teacher = Teacher.query.get(teacher_id)
    if not teacher:
        flash('المدرّس غير موجود', 'danger')
        return redirect(url_for('teacher.index'))
    settings = SchoolSettings.get_cached()
    # جلب أحدث الجداول الدراسية لعرضها كبطاقات في صفحة الهبوط
    from app.models.timetable import Timetable
    recent_timetables = db.session.query(Timetable).order_by(Timetable.created_at.desc()).limit(12).all()
    import time as _time
    cache_bust = int(_time.time())
    import time as _time
    cache_bust = int(_time.time())
    import time as _time
    cache_bust = int(_time.time())
    return render_template('admin/teacher_card.html', teacher=teacher, school_settings=settings)

# ===================== بطاقة المدرس: معاينة وطباعة وجهين =====================
@admin_bp.route('/admin/teacher/<int:teacher_id>/card/duplex', endpoint='teacher_card_duplex')
@admin_required
def teacher_card_duplex(teacher_id):
    from app.models.teacher import Teacher
    teacher = Teacher.query.get(teacher_id)
    if not teacher:
        flash('المدرّس غير موجود', 'danger')
        return redirect(url_for('teacher.index'))
    settings = SchoolSettings.get_cached()
    return render_template('admin/teacher_card_duplex.html', teacher=teacher, school_settings=settings)

# ===================== بطاقة المدرس: ظهر البطاقة (إعادة استخدام ظهر الطالب) =====================
@admin_bp.route('/admin/teacher/<int:teacher_id>/card/back', endpoint='teacher_card_back')
@admin_required
def teacher_card_back(teacher_id):
    return render_template('admin/student_card_back.html')

# ===================== صورة المدرّس للبطاقة =====================
@admin_bp.route('/admin/teacher/<int:teacher_id>/photo', endpoint='teacher_photo')
@admin_required
def teacher_photo(teacher_id):
    from app.models.teacher import Teacher
    t = Teacher.query.get_or_404(teacher_id)
    # في النظام الحالي نخزن المسار داخل static/ في الحقل photo_filename
    rel = getattr(t, 'photo_filename', None)
    if rel:
        return redirect(url_for('static', filename=rel))
    # افتراضي
    return redirect(url_for('static', filename='placeholder-student.svg'))

# ===================== ترحيل/تقديم/إرجاع الطالب =====================
@admin_bp.route('/admin/student/<int:student_id>/relocate_options', methods=['GET'])
@admin_required
def student_relocate_options(student_id: int):
    """يعيد قائمة الفصول الممكنة لإرجاع أو تقديم الطالب بالنسبة لفصله الحالي."""
    from app.models import Classroom, Student
    stu = Student.query.get_or_404(student_id)
    cur = Classroom.query.get(stu.classroom_id)
    if not cur:
        return jsonify({'ok': False, 'error': 'فصل الطالب غير موجود'}), 404

    # اجلب الفصول مرتبة حسب النوع ثم الدرجة
    classes = Classroom.query.order_by(Classroom.type.asc(), Classroom.grade.asc()).all()
    # صنّف حسب النوع
    by_type = {}
    for c in classes:
        by_type.setdefault(c.type, []).append(c)

    # ابني تسلسل شامل عبر الأنواع بحسب الترتيب الحالي في قاعدة البيانات
    ordered_all = []
    for t in sorted(by_type.keys()):
        ordered_all.extend(by_type[t])

    # اعثر على موضع الفصل الحالي ضمن التسلسل الشامل
    idx = next((i for i, c in enumerate(ordered_all) if c.id == cur.id), None)
    move_back = []
    move_forward = []
    if idx is not None:
        # الرجوع: جميع الفصول السابقة ضمن نفس النوع فقط
        same_type = [c for c in ordered_all if c.type == cur.type]
        st_idx = next((i for i, c in enumerate(same_type) if c.id == cur.id), None)
        if st_idx is not None:
            for c in same_type[:st_idx][::-1]:  # من الأقرب للأبعد اختياريًا
                move_back.append({'id': c.id, 'name': c.name, 'type': c.type, 'grade': c.grade})
        # التقديم: جميع الفصول التالية بما فيها الانتقال للمستوى التالي
        for c in ordered_all[idx+1:]:
            move_forward.append({'id': c.id, 'name': c.name, 'type': c.type, 'grade': c.grade})

    return jsonify({'ok': True, 'current': {'id': cur.id, 'name': cur.name, 'type': cur.type, 'grade': cur.grade}, 'move_back': move_back, 'move_forward': move_forward})


@admin_bp.route('/admin/student/<int:student_id>/relocate', methods=['POST'])
@admin_required
def student_relocate(student_id: int):
    """نقل الطالب إلى فصل محدد (تقديم/إرجاع) مع ضبط الرسوم وعدّادات الفصول."""
    from app.models import Classroom, Student
    from app import db
    action = (request.form.get('action') or '').strip()  # 'promote' أو 'demote'
    target_id = request.form.get('target_classroom_id')
    try:
        target_id = int(target_id)
    except Exception:
        return jsonify({'ok': False, 'error': 'هدف غير صالح'}), 400

    stu = Student.query.get_or_404(student_id)
    src_cls = Classroom.query.get(stu.classroom_id)
    dst_cls = Classroom.query.get(target_id)
    if not dst_cls:
        return jsonify({'ok': False, 'error': 'الفصل المستهدف غير موجود'}), 404
    if src_cls and dst_cls and src_cls.id == dst_cls.id:
        return jsonify({'ok': False, 'error': 'الطالب موجود بالفعل في هذا الفصل'}), 400

    # تحقق من السماحية بناءً على الخيارات
    with current_app.test_request_context():
        pass
    # أعد نفس منطق الخيارات بسرعة
    classes = Classroom.query.order_by(Classroom.type.asc(), Classroom.grade.asc()).all()
    by_type = {}
    for c in classes:
        by_type.setdefault(c.type, []).append(c)
    ordered_all = []
    for t in sorted(by_type.keys()):
        ordered_all.extend(by_type[t])
    idx = next((i for i, c in enumerate(ordered_all) if src_cls and c.id == src_cls.id), None)
    allowed = set()
    if idx is not None:
        same_type = [c for c in ordered_all if c.type == (src_cls.type if src_cls else '')]
        st_idx = next((i for i, c in enumerate(same_type) if src_cls and c.id == src_cls.id), None)
        if action == 'demote' and st_idx is not None:
            for c in same_type[:st_idx]:
                allowed.add(c.id)
        if action == 'promote':
            for c in ordered_all[idx+1:]:
                allowed.add(c.id)
    if allowed and target_id not in allowed:
        return jsonify({'ok': False, 'error': 'الفصل المستهدف غير مسموح وفق الإجراء المختار'}), 400

    try:
        old_id = stu.classroom_id
        stu.classroom_id = dst_cls.id
        # تحديث رسوم الطالب وفق الفصل الجديد
        new_fee = int(dst_cls.fee or 0)
        stu.class_fee = new_fee
        if bool(stu.fees_paid):
            # يظل مسدداً: حدث المبلغ والنسبة والباقي وفق الرسوم الجديدة
            stu.fees_amount = float(new_fee)
            stu.remaining_fee = 0.0
            stu.paid_percent = 100.0
        else:
            paid = float(stu.fees_amount or 0.0)
            stu.remaining_fee = max(0.0, float(new_fee) - paid)
            stu.paid_percent = (0.0 if new_fee <= 0 else min(100.0, (paid / float(new_fee)) * 100.0))

        # تحديث عدّادات الفصول
        if old_id:
            old_cls = Classroom.query.get(old_id)
            if old_cls:
                old_cls.student_count = max(0, int((old_cls.student_count or 0) - 1))
        dst_cls.student_count = int((dst_cls.student_count or 0) + 1)
        if (dst_cls.max_students or 0) < (dst_cls.student_count or 0):
            dst_cls.max_students = dst_cls.student_count

        db.session.commit()
        flash('تم نقل الطالب بنجاح إلى الفصل الجديد وتحديث الرسوم.', 'success')
        return jsonify({'ok': True, 'student_id': stu.id, 'new_classroom_id': dst_cls.id})
    except Exception as e:
        db.session.rollback()
        return jsonify({'ok': False, 'error': str(e)}), 500

@admin_bp.route('/admin/api/messages/<int:message_id>/delete', methods=['POST'])
@admin_required
def api_delete_message_admin(message_id):
    """حذف رسالة في محادثة الإدارة إن كان المرسل هو المستخدم الحالي (المدير).

    ملاحظات:
    - لا نسمح للمدير بحذف رسائل الطرف الآخر (المدرّس) لأمان السجل.
    - الحذف دائم.
    """
    from app.models.message import Message
    m = Message.query.get_or_404(message_id)
    # لا يُسمح إلا بحذف الرسائل التي أرسلها هذا المدير
    if m.sender_user_id != current_user.id:
        return jsonify({'ok': False, 'error': 'غير مسموح بحذف هذه الرسالة'}), 403
    try:
        db.session.delete(m)
        db.session.commit()
        return jsonify({'ok': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'ok': False, 'error': str(e)}), 500

@admin_bp.route('/admin/api/messages/<int:message_id>/like', methods=['POST'])
@admin_required
def api_like_message_admin(message_id):
    """إرسال إعجاب (👍) كردّ فوري من المدير على رسالة في المحادثة.

    المنطق:
    - إذا كانت الرسالة من المدرّس إلى الإدارة (to_role='admin'): نرسل 👍 إلى ذلك المدرّس (to_role='teacher' + recipient_user_id=teacher_user_id).
    - إذا كانت الرسالة من المدير إلى المدرّس: أيضًا نرسل 👍 إلى نفس المدرّس (مستلم الرسالة الأصلية).
    """
    from app.models.message import Message
    m = Message.query.get_or_404(message_id)
    # تحديد هوية المدرّس (المستقبل)
    teacher_user_id = None
    if m.to_role == 'admin':
        # المرسل مدرس، وبالتالي المعرف هو sender_user_id
        teacher_user_id = m.sender_user_id
    elif m.to_role == 'teacher':
        # رسالة من المدير إلى المدرس، المعرف في recipient_user_id
        teacher_user_id = m.recipient_user_id
    if not teacher_user_id:
        return jsonify({'ok': False, 'error': 'تعذّر تحديد الطرف المستقبل'}), 400
    try:
        # إنشاء رسالة إعجاب من المدير إلى المدرس
        like_msg = Message(
            sender_user_id=current_user.id,
            recipient_user_id=teacher_user_id,
            to_role='teacher',
            subject='👍',
            body='👍',
            is_read=False
        )
        db.session.add(like_msg)
        db.session.commit()
        return jsonify({'ok': True, 'message_id': like_msg.id})
    except Exception as e:
        db.session.rollback()
        return jsonify({'ok': False, 'error': str(e)}), 500

@admin_bp.route('/admin/timetable/add', methods=['GET', 'POST'])
@admin_required
def timetable_add():
    from app.models import Subject, Classroom, Timetable
    from app import db
    subjects = Subject.query.all()
    classes = Classroom.query.all()
    if request.method == 'POST':
        # استقبل البيانات من النموذج
        classroom_id = request.form.get('classroom')
        # تحقق من اختيار الفصل
        if not classroom_id:
            flash('يرجى اختيار الفصل أولاً قبل تعيين المواد للحصص', 'danger')
            # إعادة عرض الصفحة بنفس البيانات
            # جهّز خريطة مواد كل فصل لإرسالها للواجهة
            class_subjects_map = {}
            for c in classes:
                try:
                    subs = getattr(c, 'subjects', []) or []
                except Exception:
                    subs = []
                class_subjects_map[str(c.id)] = [
                    {'id': str(s.id), 'name': s.name}
                    for s in subs
                ]
            return render_template('admin/timetable_add.html', subjects=subjects, classes=classes, class_subjects_map=class_subjects_map)
        schedule = {}
        for key in request.form:
            if key.startswith('schedule['):
                # schedule[اليوم][الحصة]
                day_period = key[len('schedule['):-1]
                day, period = day_period.split('][')
                value = request.form[key]
                import json
                try:
                    value_obj = json.loads(value) if value else {}
                except Exception:
                    value_obj = {}
                schedule.setdefault(day, {})[period] = value_obj
        period_times = {}
        for key in request.form:
            if key.startswith('period_times['):
                period = key[len('period_times['):-1]
                value = request.form[key]
                import json
                try:
                    value_obj = json.loads(value) if value else {}
                except Exception:
                    value_obj = {}
                period_times[period] = value_obj
        # تحقق خادمي: كل subject_id مخصصة ضمن الحصص يجب أن تنتمي للفصل المختار
        try:
            selected_class = Classroom.query.get(int(classroom_id)) if classroom_id else None
        except Exception:
            selected_class = None
        if not selected_class:
            flash('الفصل المحدد غير موجود', 'danger')
            # إعادة عرض الصفحة
            class_subjects_map = {}
            for c in classes:
                subs = getattr(c, 'subjects', []) or []
                class_subjects_map[str(c.id)] = [
                    {'id': str(s.id), 'name': s.name}
                    for s in subs
                ]
            return render_template('admin/timetable_add.html', subjects=subjects, classes=classes, class_subjects_map=class_subjects_map)

        # بناء مجموعة معرفات المواد المسموح بها لهذا الفصل
        allowed_subject_ids = set(str(s.id) for s in (selected_class.subjects or []))
        # امشِ عبر الجدول للتحقق من كل subject_id
        invalid_subjects = []
        for day, periods in (schedule or {}).items():
            if not isinstance(periods, dict):
                continue
            for period, payload in periods.items():
                try:
                    sid = (payload or {}).get('subject_id')
                except Exception:
                    sid = None
                if sid:
                    sid_str = str(sid)
                    if sid_str not in allowed_subject_ids:
                        invalid_subjects.append(sid_str)
        if invalid_subjects:
            flash('توجد مواد محددة لا تنتمي للفصل المختار. يرجى اختيار مواد هذا الفصل فقط.', 'danger')
            # إعادة عرض الصفحة مع نفس البيانات
            class_subjects_map = {}
            for c in classes:
                subs = getattr(c, 'subjects', []) or []
                class_subjects_map[str(c.id)] = [
                    {'id': str(s.id), 'name': s.name}
                    for s in subs
                ]
            return render_template('admin/timetable_add.html', subjects=subjects, classes=classes, class_subjects_map=class_subjects_map)

        # احفظ بيانات الجدول في حقل name بشكل JSON مؤقتاً
        import json
        timetable_data = {
            'schedule': schedule,
            'period_times': period_times
        }
        # احصل على اسم الفصل المختار
        classroom_name = None
        for c in classes:
            if str(c.id) == str(classroom_id):
                classroom_name = c.name
                break
        name = f"جدول الفصل {classroom_name}" if classroom_name else "جدول جديد"
        # نحفظ البيانات في حقل منفصل إذا تم تعديل قاعدة البيانات مستقبلاً، حالياً نستخدم فقط name للعرض
        # لكن البيانات الفعلية محفوظة في الجدول الجديد (يجب لاحقاً نقلها لحقل منفصل)
        # إذا كنت تريد حفظ البيانات في حقل آخر، أضف حقلاً جديداً في النموذج
        new_tt = Timetable(
            classroom_id=classroom_id,
            name=name,
            schedule=json.dumps(schedule, ensure_ascii=False),
            period_times=json.dumps(period_times, ensure_ascii=False)
        )
        db.session.add(new_tt)
        db.session.commit()
        flash('تم حفظ الجدول بنجاح','success')
        return redirect(url_for('admin.timetables_list'))
    subjects = Subject.query.all()
    classes = Classroom.query.all()
    # جهّز خريطة مواد كل فصل لإرسالها للواجهة
    class_subjects_map = {}
    for c in classes:
        try:
            subs = getattr(c, 'subjects', []) or []
        except Exception:
            subs = []
        class_subjects_map[str(c.id)] = [
            {'id': str(s.id), 'name': s.name}
            for s in subs
        ]
    return render_template('admin/timetable_add.html', subjects=subjects, classes=classes, class_subjects_map=class_subjects_map)

@admin_bp.route('/admin/timetable/<int:timetable_id>')
@admin_required
def timetable_info(timetable_id):
    from app.models import Timetable, Subject, Classroom
    from app.models.school_settings import SchoolSettings
    import json
    timetable = Timetable.query.get_or_404(timetable_id)
    schedule = {}
    period_times = {}
    # استخراج بيانات الجدول وأوقات الحصص من الحقول الجديدة
    try:
        schedule = json.loads(timetable.schedule) if timetable.schedule else {}
    except Exception:
        schedule = {}
    try:
        period_times = json.loads(timetable.period_times) if timetable.period_times else {}
    except Exception:
        period_times = {}
    # جلب أسماء المواد المستخدمة في الجدول
    subject_ids = set()
    for day_data in schedule.values():
        for cell in day_data.values():
            if isinstance(cell, dict) and 'subject_id' in cell and cell['subject_id']:
                subject_ids.add(str(cell['subject_id']))
    # حوِّل المعرّفات إلى أعداد صحيحة لتطابق نوع الحقل في قاعدة البيانات
    subject_ids_int = []
    for sid in subject_ids:
        try:
            subject_ids_int.append(int(sid))
        except (TypeError, ValueError):
            pass
    subjects = Subject.query.filter(Subject.id.in_(subject_ids_int)).all() if subject_ids_int else []
    subject_map = {str(s.id): s.name for s in subjects}
    # جلب جميع مواد الفصل المرتبط بهذا الجدول
    classroom = Classroom.query.get(timetable.classroom_id)
    # إذا لم يكن للفصل مواد مرتبطة، اعرض كل المواد كحل بديل حتى لا تكون القائمة فارغة
    try:
        from sqlalchemy import asc
    except Exception:
        asc = None
    if classroom:
        classroom_subjects = list(classroom.subjects) if getattr(classroom, 'subjects', None) else []
    else:
        classroom_subjects = []
    if not classroom_subjects:
        # بديل: كل المواد مرتبة بالاسم
        try:
            classroom_subjects = Subject.query.order_by(Subject.name.asc()).all()
        except Exception:
            classroom_subjects = Subject.query.all()
    settings = SchoolSettings.get_cached()
    return render_template(
        'admin/timetable_info.html',
        timetable=timetable,
        schedule=schedule,
        period_times=period_times,
        subject_map=subject_map,
        classroom_subjects=classroom_subjects,
        school_settings=settings,
        public_view=False
    )

@admin_bp.route('/admin/timetable/<int:timetable_id>/edit_cell', methods=['POST'])
@admin_required
def edit_timetable_cell(timetable_id):
    from app.models import Timetable
    from app import db
    import json
    timetable = Timetable.query.get_or_404(timetable_id)
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'error': 'No data provided'}), 400
    edit_type = data.get('type')  # 'subject' or 'time'
    day = data.get('day')
    period = data.get('period')
    if edit_type == 'subject':
        subject_id = data.get('subject_id')
        # Allow subject_id to be empty string ("غير مخصص")
        if not (day and period):
            return jsonify({'success': False, 'error': 'Missing required fields'}), 400
        try:
            schedule = json.loads(timetable.schedule) if timetable.schedule else {}
        except Exception:
            schedule = {}
        # Ensure the day and period exist
        if day not in schedule:
            schedule[day] = {}
        if period not in schedule[day]:
            schedule[day][period] = {}
        schedule[day][period]['subject_id'] = subject_id if subject_id else None
        timetable.schedule = json.dumps(schedule, ensure_ascii=False)
        db.session.commit()
        # Get subject name for UI update
        from app.models import Subject
        subject_name = 'غير مخصص'
        if subject_id:
            try:
                subj_id_int = int(subject_id)
            except (TypeError, ValueError):
                subj_id_int = None
            subj = Subject.query.get(subj_id_int) if subj_id_int is not None else None
            if subj:
                subject_name = subj.name
        return jsonify({'success': True, 'subject_id': subject_id, 'subject_name': subject_name}), 200
    elif edit_type == 'time':
        start = data.get('start')
        end = data.get('end')
        if not (period and start is not None and end is not None):
            return jsonify({'success': False, 'error': 'Missing required fields'}), 400
        try:
            period_times = json.loads(timetable.period_times) if timetable.period_times else {}
        except Exception:
            period_times = {}
        period_times[period] = {'start': start, 'end': end}
        timetable.period_times = json.dumps(period_times, ensure_ascii=False)
        db.session.commit()
        return jsonify({'success': True, 'period': period, 'start': start, 'end': end}), 200
    else:
        return jsonify({'success': False, 'error': 'Invalid edit type'}), 400

# ===================== الأدوات العلمية: صفحة وحل المعادلات =====================
@admin_bp.route('/admin/tools/science', methods=['GET'], endpoint='tools_science')
@admin_required
def tools_science():
    """عرض صفحة الأدوات العلمية (حل المعادلات)."""
    return render_template('admin/tools_science.html')


@admin_bp.route('/admin/api/tools/solve_equation', methods=['POST'], endpoint='api_solve_equation')
@admin_required
def api_solve_equation():
    """حل معادلة رمزية مبسطة باستخدام SymPy.

    المدخلات JSON:
      - equation: نص المعادلة، مثل "2x + 3 = 7" أو "x^2 - 5x + 6 = 0" أو تعبير بدون مساواة.
      - variables: قائمة أسماء المتغيرات المراد الحل بالنسبة لها، مثل ["x"].

    المخرجات JSON:
      - ok: true/false
      - rendered_equation: صيغة MathJax للمعادلة الأصلية
      - steps: قائمة خطوات فيها: text, latex, rendered
      - solutions: قائمة حلول نصية
      - text_solutions, latex_solutions, rendered_solutions
    """
    try:
        data = request.get_json(silent=True) or {}
        eq_str = (data.get('equation') or '').strip()
        var_names = data.get('variables') or ['x']
        mode = (data.get('mode') or 'auto').strip().lower()  # auto|solve|simplify|factor|expand|diff|integrate|limit|evaluate
        diff_var = (data.get('diff_var') or '').strip() or (var_names[0] if var_names else 'x')
        diff_order = int(data.get('diff_order') or 1)
        int_var = (data.get('int_var') or '').strip() or (var_names[0] if var_names else 'x')
        limit_var = (data.get('limit_var') or '').strip() or (var_names[0] if var_names else 'x')
        limit_point = data.get('limit_point')
        substitutions = (data.get('substitutions') or '').strip()  # e.g. "x=2;y=3"
        precision = int(data.get('precision') or 8)
        if not eq_str:
            return jsonify({'ok': False, 'error': 'نص المعادلة فارغ'}), 400

        # إعداد التحويلات لقبول ^ للأسس والضرب الضمني
        transformations = standard_transformations + (convert_xor, implicit_multiplication_application)

        # تحضير المتغيرات المطلوبة
        # نبقي الأسماء كما أرسلت مع تجاهل المكررات والقيم غير الصالحة
        unique_vars = []
        for n in var_names:
            if not n:
                continue
            s = str(n)
            if s not in unique_vars:
                unique_vars.append(s)
        if not unique_vars:
            unique_vars = ['x']
        sym_vars = symbols(' '.join(unique_vars)) if len(unique_vars) > 1 else (symbols(unique_vars[0]),)

        # فرع المهام العامة (غير الحل) عندما يحدد المستخدم وضعاً واضحاً (ليس solve/auto مع معادلة)
        if mode in ('simplify','factor','expand','diff','integrate','limit','evaluate'):
            # حضّر متغيرات ورموز
            ctx_syms = {}
            for n in var_names:
                try:
                    ctx_syms[str(n)] = symbols(str(n))
                except Exception:
                    continue
            expr = parse_expr(eq_str, transformations=transformations, local_dict=ctx_syms)
            steps = []
            result_expr = None
            if mode == 'simplify':
                result_expr = simplify(expr)
                steps.append({'text':'تبسيط التعبير','latex': sympy_latex(result_expr), 'rendered': f"$$ {sympy_latex(result_expr)} $$"})
            elif mode == 'factor':
                result_expr = factor(expr)
                steps.append({'text':'تحليل التعبير','latex': sympy_latex(result_expr), 'rendered': f"$$ {sympy_latex(result_expr)} $$"})
            elif mode == 'expand':
                result_expr = expand(expr)
                steps.append({'text':'نشر التعبير','latex': sympy_latex(result_expr), 'rendered': f"$$ {sympy_latex(result_expr)} $$"})
            elif mode == 'diff':
                v = symbols(diff_var)
                result_expr = diff(expr, v, diff_order)
                steps.append({'text': f'اشتقاق بالنسبة إلى {diff_var} من رتبة {diff_order}','latex': sympy_latex(result_expr), 'rendered': f"$$ {sympy_latex(result_expr)} $$"})
            elif mode == 'integrate':
                v = symbols(int_var)
                result_expr = integrate(expr, v)
                steps.append({'text': f'تكامل غير محدد بالنسبة إلى {int_var}','latex': sympy_latex(result_expr), 'rendered': f"$$ {sympy_latex(result_expr)} $$"})
            elif mode == 'limit':
                v = symbols(limit_var)
                try:
                    pt = parse_expr(str(limit_point)) if (limit_point is not None and str(limit_point).strip() != '') else 0
                except Exception:
                    pt = 0
                result_expr = limit(expr, v, pt)
                steps.append({'text': f'النهاية عندما {limit_var} \u2192 {pt}','latex': sympy_latex(result_expr), 'rendered': f"$$ {sympy_latex(result_expr)} $$"})
            elif mode == 'evaluate':
                # طبق إحلالات إن وجدت
                subs_map = {}
                if substitutions:
                    for part in substitutions.split(';'):
                        if '=' in part:
                            k, val = part.split('=',1)
                            try:
                                subs_map[symbols(k.strip())] = parse_expr(val.strip())
                            except Exception:
                                pass
                try:
                    result_expr = expr.subs(subs_map) if subs_map else expr
                except Exception:
                    result_expr = expr
                try:
                    numeric = N(result_expr, precision)
                    steps.append({'text': f'تقييم عددي بدقة {precision}','latex': sympy_latex(numeric), 'rendered': f"$$ {sympy_latex(numeric)} $$"})
                except Exception:
                    steps.append({'text': 'تعذّر التقييم العددي، عرض التعبير بعد الإحلال','latex': sympy_latex(result_expr), 'rendered': f"$$ {sympy_latex(result_expr)} $$"})

            return jsonify({
                'ok': True,
                'rendered_equation': f"$$ {sympy_latex(expr)} $$",
                'steps': steps,
                'solutions': [],
                'text_solutions': sympy_latex(result_expr) if result_expr is not None else '',
                'latex_solutions': sympy_latex(result_expr) if result_expr is not None else '',
                'rendered_solutions': f"$$ {sympy_latex(result_expr)} $$" if result_expr is not None else '',
            })

        # دعم أنظمة المعادلات: إذا كان الإدخال يحتوي على أكثر من سطر/فاصلة منقوطة
        raw_lines = [s.strip() for s in (
            eq_str.replace('\r', '').replace(';', '\n').split('\n')
        ) if s.strip()]
        if len(raw_lines) > 1:
            equations = []
            for line in raw_lines:
                if '=' in line:
                    lhs_s, rhs_s = line.split('=', 1)
                    lhs = parse_expr(lhs_s, transformations=transformations)
                    rhs = parse_expr(rhs_s, transformations=transformations)
                    equations.append(Eq(lhs, rhs))
                else:
                    expr = parse_expr(line, transformations=transformations)
                    equations.append(Eq(expr, 0))

            steps = []
            # عرض النظام الأصلي
            steps.append({
                'text': 'النظام الأصلي من المعادلات:',
                'latex': ' \\ '.join(sympy_latex(e) for e in equations),
                'rendered': '\n'.join(f"$$ {sympy_latex(e)} $$" for e in equations),
            })

            # تحويل كل معادلة إلى الصورة القياسية
            standard_eqs = []
            for eq in equations:
                try:
                    f = simplify(eq.lhs - eq.rhs)
                except Exception:
                    f = eq.lhs - eq.rhs
                standard_eqs.append(f)
            steps.append({
                'text': 'تحويل إلى الصورة القياسية (كل معادلة = 0):',
                'latex': ' \\ '.join(sympy_latex(Eq(f, 0)) for f in standard_eqs),
                'rendered': '\n'.join(f"$$ {sympy_latex(Eq(f, 0))} $$" for f in standard_eqs),
            })

            # حل النظام
            try:
                sol = solve([Eq(f, 0) for f in standard_eqs], symbols(' '.join(unique_vars)), dict=True)
            except Exception as e:
                sol = []
                steps.append({'text': f'تعذّر حل النظام: {e}', 'latex': '', 'rendered': ''})

            solutions_list = []
            latex_solutions_parts = []
            rendered_solutions_parts = []
            sol_list = sol if isinstance(sol, list) else [sol]
            if not sol_list:
                solutions_list.append('لا توجد حلول فريدة للنظام (قد تكون لانهائية أو لا يوجد حل).')
            for d in sol_list:
                if not isinstance(d, dict):
                    continue
                parts_txt = []
                parts_rendered = []
                for vn in unique_vars:
                    v = symbols(vn)
                    val = d.get(v)
                    if val is None:
                        continue
                    parts_txt.append(f"{vn} = {val}")
                    latex_solutions_parts.append(sympy_latex(Eq(v, val)))
                    parts_rendered.append(f"$$ {sympy_latex(Eq(v, val))} $$")
                if parts_txt:
                    solutions_list.append(', '.join(parts_txt))
                if parts_rendered:
                    rendered_solutions_parts.append('<br/>'.join(parts_rendered))

            return jsonify({
                'ok': True,
                'rendered_equation': '\n'.join(f"$$ {sympy_latex(e)} $$" for e in equations),
                'steps': steps,
                'solutions': solutions_list,
                'text_solutions': '\n'.join(solutions_list),
                'latex_solutions': ' \\ '.join(latex_solutions_parts),
                'rendered_solutions': '<br/>'.join(rendered_solutions_parts),
            })

        # في وضع auto: إذا لم توجد علامة مساواة وكان هناك سطر واحد فقط، تعامل كتعبير عام
        if mode == 'auto' and len(raw_lines) == 1 and ('=' not in eq_str):
            ctx_syms = {str(n): symbols(str(n)) for n in unique_vars}
            expr = parse_expr(eq_str, transformations=transformations, local_dict=ctx_syms)
            steps = []
            simp = simplify(expr)
            steps.append({'text':'تبسيط التعبير','latex': sympy_latex(simp), 'rendered': f"$$ {sympy_latex(simp)} $$"})
            # محاولة تقييم عددي إذا كان بدون متغيرات أو بعد إحلال
            try:
                numeric = N(simp, precision)
                # لا تكرر إذا لم يتغير
                if str(numeric) != str(simp):
                    steps.append({'text': f'تقييم عددي بدقة {precision}','latex': sympy_latex(numeric), 'rendered': f"$$ {sympy_latex(numeric)} $$"})
                    rendered_solutions = f"$$ {sympy_latex(numeric)} $$"
                    latex_solutions = sympy_latex(numeric)
                    text_solutions = str(numeric)
                else:
                    rendered_solutions = f"$$ {sympy_latex(simp)} $$"
                    latex_solutions = sympy_latex(simp)
                    text_solutions = str(simp)
            except Exception:
                rendered_solutions = f"$$ {sympy_latex(simp)} $$"
                latex_solutions = sympy_latex(simp)
                text_solutions = str(simp)

            return jsonify({
                'ok': True,
                'rendered_equation': f"$$ {sympy_latex(expr)} $$",
                'steps': steps,
                'solutions': [],
                'text_solutions': text_solutions,
                'latex_solutions': latex_solutions,
                'rendered_solutions': rendered_solutions,
            })

        # تحليل المعادلة: إذا وُجد '=', افصل طرفين؛ وإلا اعتبرها expr = 0
        if '=' in eq_str:
            lhs_s, rhs_s = eq_str.split('=', 1)
            lhs = parse_expr(lhs_s, transformations=transformations)
            rhs = parse_expr(rhs_s, transformations=transformations)
            equation = Eq(lhs, rhs)
        else:
            expr = parse_expr(eq_str, transformations=transformations)
            equation = Eq(expr, 0)

        # خطوة 1: عرض المعادلة الأصلية
        rendered_equation = f"$$ {sympy_latex(equation)} $$"
        steps = [
            {
                'text': 'المعادلة الأصلية:',
                'latex': sympy_latex(equation),
                'rendered': f"$$ {sympy_latex(equation)} $$",
            }
        ]

        # خطوة 2: طرح الطرفين لنحصل على صورة قياسية f(x)=0
        try:
            f = simplify(equation.lhs - equation.rhs)
        except Exception:
            f = equation.lhs - equation.rhs
        steps.append({
            'text': 'نقل الحدود إلى طرف واحد للحصول على صفر بالطرف الآخر:',
            'latex': sympy_latex(Eq(f, 0)),
            'rendered': f"$$ {sympy_latex(Eq(f, 0))} $$",
        })

        # حاوِل الحل بالنسبة لأول متغير محدد
        main_var = sym_vars[0]
        # إن كانت تربيعية صريحة: قدّم خطوة التمييز وصيغة الحلول
        sol_set = None
        try:
            poly_tmp = Poly(f, main_var)
            if poly_tmp.degree() == 2:
                a, b, c = poly_tmp.all_coeffs()
                Delta = simplify(b**2 - 4*a*c)
                steps.append({
                    'text': 'تمييز المعادلة التربيعية: Δ = b^2 - 4ac',
                    'latex': sympy_latex(Eq(symbols('\\Delta'), Delta)),
                    'rendered': f"$$ {sympy_latex(Eq(symbols('\\Delta'), Delta))} $$",
                })
                x1 = simplify((-b + sqrt(Delta)) / (2*a))
                x2 = simplify((-b - sqrt(Delta)) / (2*a))
                sol_set = {x1, x2}
            else:
                raise Exception('not quadratic')
        except Exception:
            # عام: استخدم solveset
            try:
                sol_set = solveset(Eq(f, 0), main_var, domain=S.Complexes)
            except Exception:
                try:
                    poly = Poly(f, main_var)
                    roots = poly.nroots() if not poly.all_roots() else poly.all_roots()
                    sol_set = set(roots)
                except Exception:
                    sol_set = S.EmptySet

        # إن أمكن عامل f لإظهار خطوة توضيحية
        try:
            fact_latex = sympy_latex(Eq(f, 0))
            # لا نستخدم factor() مباشرة في كل الحالات لتفادي بطء/تعقيد بعض التعابير
            # سنعرض التعبير المبسط كما هو خطوة وسيطة
            steps.append({
                'text': 'الصيغة القياسية بعد التبسيط:',
                'latex': fact_latex,
                'rendered': f"$$ {fact_latex} $$",
            })
        except Exception:
            pass

        # تجهيز شكل الحلول
        solutions_list = []
        latex_solutions_parts = []
        rendered_solutions_parts = []

        try:
            # sol_set قد يكون FiniteSet أو Union أو ImageSet...
            if hasattr(sol_set, 'args') and sol_set.__class__.__name__ == 'FiniteSet':
                sols = list(sol_set)
            elif hasattr(sol_set, 'is_FiniteSet') and sol_set.is_FiniteSet:
                sols = list(sol_set)
            else:
                # عرض كما هو
                sols = []
                if sol_set is not None and sol_set != S.EmptySet:
                    solutions_list.append(str(sol_set))
                    latex_solutions_parts.append(sympy_latex(sol_set))
                    rendered_solutions_parts.append(f"$$ {sympy_latex(sol_set)} $$")
            
            if sols:
                for s in sols:
                    solutions_list.append(f"{main_var} = {s}")
                    latex_solutions_parts.append(sympy_latex(Eq(main_var, s)))
                    rendered_solutions_parts.append(f"$$ {sympy_latex(Eq(main_var, s))} $$")
        except Exception:
            pass

        text_solutions = "\n".join(solutions_list) if solutions_list else 'لم يتم العثور على حلول مغلقة الشكل أو الحل مجموعة غير منتهية.'
        latex_solutions = ' \\ '.join(latex_solutions_parts) if latex_solutions_parts else sympy_latex(sol_set) if sol_set is not None else ''
        rendered_solutions = '<br/>'.join(rendered_solutions_parts) if rendered_solutions_parts else (f"$$ {sympy_latex(sol_set)} $$" if sol_set is not None else '')

        return jsonify({
            'ok': True,
            'rendered_equation': rendered_equation,
            'steps': steps,
            'solutions': solutions_list,
            'text_solutions': text_solutions,
            'latex_solutions': latex_solutions,
            'rendered_solutions': rendered_solutions,
        })
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 400

@admin_bp.route('/admin/timetable/<int:timetable_id>/delete', methods=['POST'])
@admin_required
def timetable_delete(timetable_id):
    from app.models import Timetable
    from app import db
    timetable = Timetable.query.get_or_404(timetable_id)
    db.session.delete(timetable)
    db.session.commit()
    flash('تم حذف الجدول بنجاح', 'success')
    return redirect(url_for('admin.timetables_list'))

@admin_bp.route('/admin/translator')
@admin_required
def translator_page():
    return render_template('admin/translator.html')

# ===================== إعدادات المدرسة =====================
@admin_bp.route('/admin/settings', methods=['GET', 'POST'])
@admin_required
def school_settings():
    """عرض وتحديث إعدادات المدرسة (اسم، شعار، بيانات المدير، تواريخ العام)."""
    settings = SchoolSettings.get_cached()
    if request.method == 'POST':
        if not settings:
            settings = SchoolSettings()
            db.session.add(settings)
        # حقول نصية
        settings.school_name = (request.form.get('school_name') or '').strip() or settings.school_name
        settings.slogan = (request.form.get('slogan') or '').strip() or None
        settings.admin_phone = (request.form.get('admin_phone') or '').strip() or None
        settings.admin_whatsapp = (request.form.get('admin_whatsapp') or '').strip() or settings.admin_whatsapp
        settings.admin_email = (request.form.get('admin_email') or '').strip() or None
        settings.admin_whatsapp_bot = (request.form.get('admin_whatsapp_bot') or '').strip() or settings.admin_whatsapp_bot
        settings.principal_name = (request.form.get('principal_name') or '').strip() or None
        
        # حقول البنك الجديدة
        settings.bank_account_number = (request.form.get('bank_account_number') or '').strip() or None
        settings.bank_name = (request.form.get('bank_name') or '').strip() or None
        settings.bank_account_holder = (request.form.get('bank_account_holder') or '').strip() or None
        # تواريخ العام الدراسي
        from datetime import datetime as _dt
        start_str = (request.form.get('academic_year_start') or '').strip()
        end_str = (request.form.get('academic_year_end') or '').strip()
        try:
            settings.academic_year_start = _dt.strptime(start_str, '%Y-%m-%d').date() if start_str else None
        except Exception:
            flash('صيغة تاريخ بداية العام غير صحيحة. استخدم YYYY-MM-DD', 'warning')
        try:
            settings.academic_year_end = _dt.strptime(end_str, '%Y-%m-%d').date() if end_str else None
        except Exception:
            flash('صيغة تاريخ نهاية العام غير صحيحة. استخدم YYYY-MM-DD', 'warning')

        # رفع الملفات: الشعار وتوقيع المدير
        def _save_file(field_name, subdir):
            file = request.files.get(field_name)
            if file and file.filename:
                filename = secure_filename(file.filename)
                ext = (os.path.splitext(filename)[1] or '').lower()
                allowed = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg'}
                if ext not in allowed:
                    flash('نوع الملف غير مدعوم للشعار/التوقيع', 'danger')
                    return None
                static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')
                upload_dir = os.path.join(static_dir, 'uploads', 'settings', subdir)
                os.makedirs(upload_dir, exist_ok=True)
                ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
                safe_name = f"{subdir}_{ts}{ext}"
                save_path = os.path.join(upload_dir, safe_name)
                file.save(save_path)
                rel_path = f"uploads/settings/{subdir}/{safe_name}"
                return url_for('static', filename=rel_path)
            return None

        from datetime import datetime
        logo_url = _save_file('logo', 'logo')
        if logo_url:
            settings.logo_path = logo_url
        sign_url = _save_file('principal_signature', 'principal_signature')
        if sign_url:
            settings.principal_signature_path = sign_url
        
        # رفع صورة QR للحساب البنكي
        qr_url = _save_file('bank_qr', 'bank_qr')
        if qr_url:
            # حفظ المسار النسبي فقط (بدون url_for)
            rel_path = qr_url.replace('/static/', '')
            settings.bank_qr_path = rel_path

        try:
            db.session.add(settings)
            db.session.commit()
            flash('تم حفظ الإعدادات بنجاح', 'success')
            return redirect(url_for('admin.school_settings'))
        except Exception as e:
            db.session.rollback()
            flash(f'خطأ في حفظ الإعدادات: {e}', 'danger')

    return render_template('admin/settings.html', settings=settings)


# ===================== الأرشيف (مكان لعمليات نهاية العام لاحقًا) =====================
@admin_bp.route('/admin/archive')
@admin_required
def archive_index():
    """قائمة دفعات الأرشيف مع روابط التصدير."""
    from app.models.archive import ArchiveBatch, ArchiveSnapshot
    batches = []
    try:
        batches = ArchiveBatch.query.order_by(ArchiveBatch.created_at.desc()).all()
    except Exception as e:
        batches = []
        try:
            current_app.logger.exception("فشل تحميل دفعات الأرشيف")
        except Exception:
            pass
        flash('تعذّر تحميل دفعات الأرشيف. يرجى التأكد من ترقية قاعدة البيانات (migrations).', 'danger')
    return render_template('admin/archive.html', batches=batches)

# ===================== إعدادات صفحة الهبوط =====================
@admin_bp.route('/admin/landing', methods=['GET', 'POST'])
@admin_required
def landing_settings():
    """عرض وتحديث إعدادات صفحة الهبوط (الألوان، البطل، الأزرار، إظهار الأقسام)."""
    lp = LandingPage.query.order_by(LandingPage.id.asc()).first()
    if not lp:
        lp = LandingPage(
            hero_title='مرحبًا بكم في مدرستنا',
            cta_register_text='التسجيل الإلكتروني',
            cta_results_text='الاستعلام عن النتائج',
            theme_primary_color='#4F46E5',
            theme_secondary_color='#06B6D4',
            theme_accent_color='#F59E0B',
            theme_bg_color='#F3F4F6',
        )
        db.session.add(lp)
        db.session.flush()

    if request.method == 'POST':
        # نصوص وأزرار
        lp.hero_title = (request.form.get('hero_title') or '').strip() or None
        lp.hero_subtitle = (request.form.get('hero_subtitle') or '').strip() or None
        lp.cta_register_text = (request.form.get('cta_register_text') or '').strip() or None
        lp.cta_register_link = (request.form.get('cta_register_link') or '').strip() or None
        lp.cta_results_text = (request.form.get('cta_results_text') or '').strip() or None
        lp.cta_results_link = (request.form.get('cta_results_link') or '').strip() or None

        # ألوان الثيم
        lp.theme_primary_color = (request.form.get('theme_primary_color') or '').strip() or lp.theme_primary_color
        lp.theme_secondary_color = (request.form.get('theme_secondary_color') or '').strip() or lp.theme_secondary_color
        lp.theme_accent_color = (request.form.get('theme_accent_color') or '').strip() or lp.theme_accent_color
        lp.theme_bg_color = (request.form.get('theme_bg_color') or '').strip() or lp.theme_bg_color

        # روابط الجداول الدراسية والامتحانات
        lp.timetable_basic_link = (request.form.get('timetable_basic_link') or '').strip() or None
        lp.timetable_middle_link = (request.form.get('timetable_middle_link') or '').strip() or None
        lp.timetable_high_link = (request.form.get('timetable_high_link') or '').strip() or None
        lp.exam_basic_link = (request.form.get('exam_basic_link') or '').strip() or None
        lp.exam_middle_link = (request.form.get('exam_middle_link') or '').strip() or None
        lp.exam_high_link = (request.form.get('exam_high_link') or '').strip() or None

        # تبديل إظهار الأقسام
        lp.show_activities = True if request.form.get('show_activities') == 'on' else False
        lp.show_timetables = True if request.form.get('show_timetables') == 'on' else False
        lp.show_exam_schedules = True if request.form.get('show_exam_schedules') == 'on' else False
        lp.show_about = True if request.form.get('show_about') == 'on' else False
        lp.show_staff = True if request.form.get('show_staff') == 'on' else False
        lp.show_quick_ctas = True if request.form.get('show_quick_ctas') == 'on' else False
        lp.show_gallery = True if request.form.get('show_gallery') == 'on' else False
        lp.show_bank_footer = True if request.form.get('show_bank_footer') == 'on' else False
        lp.show_services = True if request.form.get('show_services') == 'on' else False
        lp.show_levels = True if request.form.get('show_levels') == 'on' else False

        # قسم من نحن
        lp.about_text = (request.form.get('about_text') or '').strip() or None
        lp.about_youtube_url = (request.form.get('about_youtube_url') or '').strip() or None
        # خريطة تواصل (Google Maps Embed)
        lp.contact_map_embed = (request.form.get('contact_map_embed') or '').strip() or None

        # رفع الملفات (شعار وبانر وصورة قسم من نحن) — يحفظ مسارات نسبية تحت static/uploads/landing
        def _save_file(field_name: str, subdir: str):
            file = request.files.get(field_name)
            if file and file.filename:
                filename = secure_filename(file.filename)
                ext = (os.path.splitext(filename)[1] or '').lower()
                allowed = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg'}
                if ext not in allowed:
                    flash('نوع ملف غير مدعوم', 'danger')
                    return None
                static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')
                upload_dir = os.path.join(static_dir, 'uploads', 'landing', subdir)
                os.makedirs(upload_dir, exist_ok=True)
                ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
                safe_name = f"{subdir}_{ts}{ext}"
                save_path = os.path.join(upload_dir, safe_name)
                file.save(save_path)
                rel_path = f"uploads/landing/{subdir}/{safe_name}"
                return rel_path
            return None

        from datetime import datetime as _dt_2
        logo_rel = _save_file('school_logo', 'logo')
        if logo_rel:
            lp.school_logo_path = logo_rel
        hero_rel = _save_file('hero_image', 'hero')
        if hero_rel:
            lp.hero_image_path = hero_rel
        about_rel = _save_file('about_image', 'about')
        if about_rel:
            lp.about_image_path = about_rel

        try:
            db.session.add(lp)
            db.session.commit()
            flash('تم حفظ إعدادات صفحة الهبوط بنجاح', 'success')
            return redirect(url_for('admin.landing_settings'))
        except Exception as e:
            db.session.rollback()
            flash(f'تعذّر حفظ إعدادات صفحة الهبوط: {e}', 'danger')

    return render_template('admin/landing_settings.html', lp=lp)

# ===================== إدارة معرض صور/فيديو الهبوط =====================
@admin_bp.route('/admin/landing/gallery', methods=['GET', 'POST'])
@admin_required
def landing_gallery():
    if request.method == 'POST':
        gid = (request.form.get('id') or '').strip()
        title = (request.form.get('title') or '').strip() or None
        youtube_url = (request.form.get('youtube_url') or '').strip() or None
        order_index = int(request.form.get('order_index') or 0)
        is_active = True if request.form.get('is_active') == 'on' else False

        if gid:
            item = LandingGallery.query.get(int(gid))
            if not item:
                flash('العنصر المطلوب غير موجود', 'warning')
                return redirect(url_for('admin.landing_gallery'))
        else:
            item = LandingGallery()
            db.session.add(item)

        item.title = title
        item.youtube_url = youtube_url
        item.order_index = order_index
        item.is_active = is_active

        # رفع صورة اختيارية
        file = request.files.get('image')
        if file and file.filename:
            filename = secure_filename(file.filename)
            ext = (os.path.splitext(filename)[1] or '').lower()
            allowed = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
            if ext not in allowed:
                flash('نوع صورة غير مدعوم', 'danger')
            else:
                static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')
                upload_dir = os.path.join(static_dir, 'uploads', 'landing', 'gallery')
                os.makedirs(upload_dir, exist_ok=True)
                ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
                save_name = f"gallery_{ts}{ext}"
                file.save(os.path.join(upload_dir, save_name))
                item.image_path = f"uploads/landing/gallery/{save_name}"

        try:
            db.session.commit()
            flash('تم حفظ عنصر المعرض', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'تعذّر الحفظ: {e}', 'danger')
        return redirect(url_for('admin.landing_gallery'))

    items = LandingGallery.query.order_by(LandingGallery.order_index.asc(), LandingGallery.id.asc()).all()
    return render_template('admin/landing_gallery.html', items=items)

@admin_bp.route('/admin/landing/gallery/<int:gid>/delete', methods=['POST'])
@admin_required
def landing_gallery_delete(gid: int):
    try:
        item = LandingGallery.query.get_or_404(gid)
        db.session.delete(item)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

# ===================== إدارة فعاليات صفحة الهبوط =====================
@admin_bp.route('/admin/landing/activities', methods=['GET', 'POST'])
@admin_required
def landing_activities():
    """قائمة/إضافة/تعديل فعاليات الهبوط (بطاقات صورة/رابط يوتيوب/نص)."""
    # إضافة/تعديل
    if request.method == 'POST':
        act_id = (request.form.get('id') or '').strip()
        title = (request.form.get('title') or '').strip()
        body_text = (request.form.get('body_text') or '').strip() or None
        youtube_url = (request.form.get('youtube_url') or '').strip() or None
        order_index = int(request.form.get('order_index') or 0)
        is_active = True if request.form.get('is_active') == 'on' else False

        if act_id:
            act = LandingActivity.query.get(int(act_id))
            if not act:
                flash('العنصر المطلوب غير موجود', 'warning')
                return redirect(url_for('admin.landing_activities'))
        else:
            act = LandingActivity(title=title)
            db.session.add(act)

        act.title = title or act.title
        act.body_text = body_text
        act.youtube_url = youtube_url
        act.category = (request.form.get('category') or '').strip() or None
        act.order_index = order_index
        act.is_active = is_active

        # رفع صورة
        file = request.files.get('image')
        if file and file.filename:
            filename = secure_filename(file.filename)
            ext = (os.path.splitext(filename)[1] or '').lower()
            allowed = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
            if ext not in allowed:
                flash('نوع صورة غير مدعوم', 'danger')
            else:
                static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')
                upload_dir = os.path.join(static_dir, 'uploads', 'landing', 'activities')
                os.makedirs(upload_dir, exist_ok=True)
                ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
                save_name = f"act_{ts}{ext}"
                file.save(os.path.join(upload_dir, save_name))
                act.image_path = f"uploads/landing/activities/{save_name}"

        try:
            db.session.commit()
            flash('تم حفظ بيانات الفعالية', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'تعذّر الحفظ: {e}', 'danger')
        return redirect(url_for('admin.landing_activities'))

    items = LandingActivity.query.order_by(LandingActivity.order_index.asc(), LandingActivity.id.asc()).all()
    return render_template('admin/landing_activities.html', items=items)

@admin_bp.route('/admin/landing/activities/<int:act_id>/delete', methods=['POST'])
@admin_required
def landing_activities_delete(act_id: int):
    try:
        act = LandingActivity.query.get_or_404(act_id)
        db.session.delete(act)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

# ===================== إدارة طاقم المدرسة (صفحة الهبوط) =====================
@admin_bp.route('/admin/landing/staff', methods=['GET', 'POST'])
@admin_required
def landing_staff():
    if request.method == 'POST':
        st_id = (request.form.get('id') or '').strip()
        name = (request.form.get('name') or '').strip()
        role_title = (request.form.get('role_title') or '').strip() or None
        bio = (request.form.get('bio') or '').strip() or None
        order_index = int(request.form.get('order_index') or 0)
        is_active = True if request.form.get('is_active') == 'on' else False

        if st_id:
            st = LandingStaff.query.get(int(st_id))
            if not st:
                flash('العنصر المطلوب غير موجود', 'warning')
                return redirect(url_for('admin.landing_staff'))
        else:
            st = LandingStaff(name=name)
            db.session.add(st)

        st.name = name or st.name
        st.role_title = role_title
        st.bio = bio
        st.order_index = order_index
        st.is_active = is_active

        # رفع صورة
        file = request.files.get('photo')
        if file and file.filename:
            filename = secure_filename(file.filename)
            ext = (os.path.splitext(filename)[1] or '').lower()
            allowed = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
            if ext not in allowed:
                flash('نوع صورة غير مدعوم', 'danger')
            else:
                static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')
                upload_dir = os.path.join(static_dir, 'uploads', 'landing', 'staff')
                os.makedirs(upload_dir, exist_ok=True)
                ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
                save_name = f"staff_{ts}{ext}"
                file.save(os.path.join(upload_dir, save_name))
                st.photo_path = f"uploads/landing/staff/{save_name}"

        try:
            db.session.commit()
            flash('تم حفظ بيانات العضو', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'تعذّر الحفظ: {e}', 'danger')
        return redirect(url_for('admin.landing_staff'))

    items = LandingStaff.query.order_by(LandingStaff.order_index.asc(), LandingStaff.id.asc()).all()
    return render_template('admin/landing_staff.html', items=items)

@admin_bp.route('/admin/landing/staff/<int:st_id>/delete', methods=['POST'])
@admin_required
def landing_staff_delete_legacy(st_id: int):
    try:
        st = LandingStaff.query.get_or_404(st_id)
        db.session.delete(st)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

# ===================== الصفحة العامة: الهبوط =====================
@admin_bp.route('/landing')
def landing_public():
    lp = LandingPage.query.order_by(LandingPage.id.asc()).first()
    # datasets
    activities_q = LandingActivity.query.filter_by(is_active=True).order_by(LandingActivity.order_index.asc())
    activities = activities_q.limit(24).all()
    staff = LandingStaff.query.filter_by(is_active=True).order_by(LandingStaff.order_index.asc()).limit(20).all()
    gallery = LandingGallery.query.filter_by(is_active=True).order_by(LandingGallery.order_index.asc()).limit(12).all()
    # new sections
    from app.models import LandingService, LandingLevel, LandingExamCard
    services = LandingService.query.filter_by(is_active=True).order_by(LandingService.order_index.asc()).limit(12).all()
    levels = LandingLevel.query.filter_by(is_active=True).order_by(LandingLevel.order_index.asc()).limit(12).all()
    exam_cards = LandingExamCard.query.filter_by(is_active=True).order_by(LandingExamCard.order_index.asc()).limit(18).all()
    # فصول لعرض صور جداولها مباشرة في صفحة الهبوط
    from app.models.classroom import Classroom
    from app.models.exam_schedule import ExamSchedule
    public_classrooms = (
        db.session.query(Classroom)
        .join(ExamSchedule, ExamSchedule.classroom_id == Classroom.id)
        .group_by(Classroom.id)
        .order_by(Classroom.name.asc())
        .all()
    )
    settings = SchoolSettings.get_cached()
    # استخدم قيمة زمنية لتحديث الصور فوراً وتجاوز كاش المتصفح
    import time as _time
    cache_bust = int(_time.time())
    # أحدث الجداول الدراسية لعرضها كبطاقات في صفحة الهبوط
    from app.models.timetable import Timetable
    recent_timetables = db.session.query(Timetable).order_by(Timetable.created_at.desc()).limit(12).all()
    # أحدث جداول الاختبارات/الامتحانات (للقسم العام في الهبوط)
    from app.models.exam_schedule import ExamSchedule
    try:
        # أظهر فقط جداول الاختبارات (أنواع شائعة: اختبار/تجريبي/Quiz/Test)
        types = ['اختبار', 'تجريبي', 'Quiz', 'Test']
        public_tests = (
            db.session.query(ExamSchedule)
            .filter(ExamSchedule.exam_type.in_(types))
            .order_by(ExamSchedule.created_at.desc())
            .limit(12)
            .all()
        )
        if not public_tests:
            # fallback: آخر الجداول إذا لم توجد أنواع مطابقة
            public_tests = (
                db.session.query(ExamSchedule)
                .order_by(ExamSchedule.created_at.desc())
                .limit(12)
                .all()
            )
    except Exception:
        public_tests = []
    return render_template(
        'landing/index.html',
        lp=lp,
        activities=activities,
        staff=staff,
        gallery=gallery,
        services=services,
        levels=levels,
        exam_cards=exam_cards,
        public_classrooms=public_classrooms,
        settings=settings,
        cache_bust=cache_bust,
        timetables=recent_timetables,
        public_tests=public_tests,
    )

# ===================== عرض عام لصفحة معلومات الجدول =====================
@admin_bp.route('/timetable/<int:timetable_id>/public')
def timetable_public_info(timetable_id):
    """عرض صفحة معلومات الجدول للاطلاع العام (بدون أدوات الإدارة)."""
    from app.models import Timetable, Subject, Classroom
    from app.models.school_settings import SchoolSettings
    import json
    timetable = Timetable.query.get_or_404(timetable_id)
    # قراءة JSON
    try:
        schedule = json.loads(timetable.schedule) if timetable.schedule else {}
    except Exception:
        schedule = {}
    try:
        period_times = json.loads(timetable.period_times) if timetable.period_times else {}
    except Exception:
        period_times = {}
    # بناء subject_map كما في مسار الإدارة
    subject_ids = set()
    for day_data in schedule.values():
        for cell in day_data.values():
            if isinstance(cell, dict) and 'subject_id' in cell and cell['subject_id']:
                subject_ids.add(str(cell['subject_id']))
    subject_ids_int = []
    for sid in subject_ids:
        try:
            subject_ids_int.append(int(sid))
        except (TypeError, ValueError):
            pass
    subjects = Subject.query.filter(Subject.id.in_(subject_ids_int)).all() if subject_ids_int else []
    subject_map = {str(s.id): s.name for s in subjects}
    # مواد الفصل أو جميع المواد كبديل
    classroom = Classroom.query.get(timetable.classroom_id)
    classroom_subjects = list(classroom.subjects) if classroom and getattr(classroom, 'subjects', None) else []
    if not classroom_subjects:
        try:
            classroom_subjects = Subject.query.order_by(Subject.name.asc()).all()
        except Exception:
            classroom_subjects = Subject.query.all()
    settings = SchoolSettings.get_cached()
    return render_template(
        'admin/timetable_info.html',
        timetable=timetable,
        schedule=schedule,
        period_times=period_times,
        subject_map=subject_map,
        classroom_subjects=classroom_subjects,
        school_settings=settings,
        public_view=True
    )

# ===================== إدارة خدمات صفحة الهبوط =====================
@admin_bp.route('/admin/landing/services', methods=['GET', 'POST'])
@admin_required
def landing_services():
    from app.models import LandingService
    if request.method == 'POST':
        sid = (request.form.get('id') or '').strip()
        title = (request.form.get('title') or '').strip()
        body_text = (request.form.get('body_text') or '').strip() or None
        icon_class = (request.form.get('icon_class') or '').strip() or None
        link_url = (request.form.get('link_url') or '').strip() or None
        order_index = int(request.form.get('order_index') or 0)
        is_active = True if request.form.get('is_active') == 'on' else False

        if sid:
            item = LandingService.query.get(int(sid))
            if not item:
                flash('العنصر المطلوب غير موجود', 'warning')
                return redirect(url_for('admin.landing_services'))
        else:
            item = LandingService(title=title)
            db.session.add(item)

        item.title = title or item.title
        item.body_text = body_text
        item.icon_class = icon_class
        item.link_url = link_url
        item.order_index = order_index
        item.is_active = is_active

        # رفع صورة اختيارية
        file = request.files.get('image')
        if file and file.filename:
            filename = secure_filename(file.filename)
            ext = (os.path.splitext(filename)[1] or '').lower()
            allowed = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
            if ext not in allowed:
                flash('نوع صورة غير مدعوم', 'danger')
            else:
                static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')
                upload_dir = os.path.join(static_dir, 'uploads', 'landing', 'services')
                os.makedirs(upload_dir, exist_ok=True)
                ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
                save_name = f"service_{ts}{ext}"
                file.save(os.path.join(upload_dir, save_name))
                item.image_path = f"uploads/landing/services/{save_name}"

        try:
            db.session.commit()
            flash('تم حفظ الخدمة', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'تعذّر الحفظ: {e}', 'danger')
        return redirect(url_for('admin.landing_services'))

    items = LandingService.query.order_by(LandingService.order_index.asc(), LandingService.id.asc()).all()
    return render_template('admin/landing_services.html', items=items)

@admin_bp.route('/admin/landing/services/<int:sid>/delete', methods=['POST'])
@admin_required
def landing_services_delete(sid: int):
    from app.models import LandingService
    try:
        item = LandingService.query.get_or_404(sid)
        db.session.delete(item)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

# ===================== إدارة مستويات صفحة الهبوط =====================
@admin_bp.route('/admin/landing/levels', methods=['GET', 'POST'])
@admin_required
def landing_levels():
    from app.models import LandingLevel
    if request.method == 'POST':
        lid = (request.form.get('id') or '').strip()
        name = (request.form.get('name') or '').strip()
        body_text = (request.form.get('body_text') or '').strip() or None
        link_url = (request.form.get('link_url') or '').strip() or None
        order_index = int(request.form.get('order_index') or 0)
        is_active = True if request.form.get('is_active') == 'on' else False

        if lid:
            item = LandingLevel.query.get(int(lid))
            if not item:
                flash('العنصر المطلوب غير موجود', 'warning')
                return redirect(url_for('admin.landing_levels'))
        else:
            item = LandingLevel(name=name)
            db.session.add(item)

        item.name = name or item.name
        item.body_text = body_text
        item.link_url = link_url
        item.order_index = order_index
        item.is_active = is_active

        # رفع صورة اختيارية
        file = request.files.get('image')
        if file and file.filename:
            filename = secure_filename(file.filename)
            ext = (os.path.splitext(filename)[1] or '').lower()
            allowed = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
            if ext not in allowed:
                flash('نوع صورة غير مدعوم', 'danger')
            else:
                static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')
                upload_dir = os.path.join(static_dir, 'uploads', 'landing', 'levels')
                os.makedirs(upload_dir, exist_ok=True)
                ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
                save_name = f"level_{ts}{ext}"
                file.save(os.path.join(upload_dir, save_name))
                item.image_path = f"uploads/landing/levels/{save_name}"

        try:
            db.session.commit()
            flash('تم حفظ المستوى', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'تعذّر الحفظ: {e}', 'danger')
        return redirect(url_for('admin.landing_levels'))

    items = LandingLevel.query.order_by(LandingLevel.order_index.asc(), LandingLevel.id.asc()).all()
    return render_template('admin/landing_levels.html', items=items)

@admin_bp.route('/admin/landing/levels/<int:lid>/delete', methods=['POST'])
@admin_required
def landing_levels_delete(lid: int):
    from app.models import LandingLevel
    try:
        item = LandingLevel.query.get_or_404(lid)
        db.session.delete(item)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

# ===================== إدارة بطاقات الجداول (امتحانات/اختبارات) =====================
@admin_bp.route('/admin/landing/exam-cards', methods=['GET', 'POST'])
@admin_required
def landing_exam_cards():
    from app.models import LandingExamCard
    if request.method == 'POST':
        eid = (request.form.get('id') or '').strip()
        title = (request.form.get('title') or '').strip()
        description = (request.form.get('description') or '').strip() or None
        stage = (request.form.get('stage') or '').strip() or None
        link_url = (request.form.get('link_url') or '').strip() or None
        card_type = (request.form.get('card_type') or 'exam').strip() or 'exam'
        order_index = int(request.form.get('order_index') or 0)
        is_active = True if request.form.get('is_active') == 'on' else False

        if eid:
            item = LandingExamCard.query.get(int(eid))
            if not item:
                flash('العنصر المطلوب غير موجود', 'warning')
                return redirect(url_for('admin.landing_exam_cards'))
        else:
            item = LandingExamCard(title=title)
            db.session.add(item)

        item.title = title or item.title
        item.description = description
        item.stage = stage
        item.link_url = link_url
        item.card_type = card_type
        item.order_index = order_index
        item.is_active = is_active

        # رفع صورة مطلوبة للبطاقة
        file = request.files.get('image')
        if file and file.filename:
            filename = secure_filename(file.filename)
            ext = (os.path.splitext(filename)[1] or '').lower()
            allowed = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
            if ext not in allowed:
                flash('نوع صورة غير مدعوم', 'danger')
            else:
                static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')
                upload_dir = os.path.join(static_dir, 'uploads', 'landing', 'exam_cards')
                os.makedirs(upload_dir, exist_ok=True)
                ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
                save_name = f"exam_{ts}{ext}"
                file.save(os.path.join(upload_dir, save_name))
                item.image_path = f"uploads/landing/exam_cards/{save_name}"

        try:
            db.session.commit()
            flash('تم حفظ البطاقة', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'تعذّر الحفظ: {e}', 'danger')
        return redirect(url_for('admin.landing_exam_cards'))

    items = LandingExamCard.query.order_by(LandingExamCard.order_index.asc(), LandingExamCard.id.asc()).all()
    return render_template('admin/landing_exam_cards.html', items=items)

@admin_bp.route('/admin/landing/exam-cards/<int:eid>/delete', methods=['POST'])
@admin_required
def landing_exam_cards_delete(eid: int):
    from app.models import LandingExamCard
    try:
        item = LandingExamCard.query.get_or_404(eid)
        db.session.delete(item)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

# ===================== التسجيل أونلاين: لوحة الإدارة =====================
@admin_bp.route('/admin/online-registration')
@admin_required
def online_registration_admin():
    """لوحة التحكم لإدارة طلبات التسجيل أونلاين مع بحث وفلاتر.
    تربط البيانات بنموذج OnlineRegistration إن توفر الجدول؛ وإلا تعرض بيانات مبدئية.
    """
    # مدخلات البحث والفلترة
    q = (request.args.get('q') or '').strip()
    classroom = (request.args.get('classroom') or '').strip()
    status_in = (request.args.get('status') or '').strip().lower()

    # تطبيع الحالة: دعم العربية والإنجليزية
    status_map = {
        'جديد': 'new', 'new': 'new',
        'قيد المراجعة': 'review', 'review': 'review',
        'مكتمل': 'done', 'done': 'done'
    }
    status_norm = status_map.get(status_in, '') if status_in else ''

    # محاولة الجلب من قاعدة البيانات إن توفر النموذج والجدول
    requests_list = []
    class_filters = []
    stats = {'total': 0, 'new': 0, 'review': 0, 'done': 0}
    try:
        from app.models.online_registration import OnlineRegistration
        # بناء الاستعلام
        query = OnlineRegistration.query
        if q:
            # بحث بالاسم أو رقم التسجيل أو رقم الطلب
            from sqlalchemy import or_
            clauses = [OnlineRegistration.student_name.ilike(f"%{q}%")]
            clauses.append(OnlineRegistration.registration_number.ilike(f"%{q}%"))
            try:
                q_id = int(q)
                clauses.append(OnlineRegistration.id == q_id)
            except Exception:
                pass
            query = query.filter(or_(*clauses))
        if classroom:
            query = query.filter(OnlineRegistration.class_level == classroom)
        if status_norm:
            query = query.filter(OnlineRegistration.status == status_norm)

        query = query.order_by(OnlineRegistration.created_at.desc())
        requests_list = query.limit(300).all()

        # إحصائيات سريعة
        try:
            from sqlalchemy import func
            stats['total'] = OnlineRegistration.query.count()
            stats['new'] = OnlineRegistration.query.filter(OnlineRegistration.status == 'new').count()
            stats['review'] = OnlineRegistration.query.filter(OnlineRegistration.status == 'review').count()
            stats['done'] = OnlineRegistration.query.filter(OnlineRegistration.status == 'done').count()
        except Exception:
            # fallback: احسب من القائمة الحالية
            all_rows = OnlineRegistration.query.all()
            stats['total'] = len(all_rows)
            for r in all_rows:
                s = (r.status or '').lower()
                if s in stats:
                    stats[s] += 1

        # قائمة الفصول المتاحة من البيانات الفعلية
        try:
            from sqlalchemy import distinct
            class_filters = [row[0] for row in OnlineRegistration.query.with_entities(distinct(OnlineRegistration.class_level)).all() if row[0]]
            # ترتيب أبجدي بسيط
            class_filters.sort()
        except Exception:
            class_filters = []

        # تصدير CSV عند الطلب
        if (request.args.get('export') or '').lower() == 'csv':
            from flask import Response
            import csv, io
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(['id', 'registration_number', 'student_name', 'class_level', 'status', 'guardian_name', 'phone', 'created_at'])
            for r in requests_list:
                writer.writerow([
                    getattr(r, 'id', ''),
                    getattr(r, 'registration_number', ''),
                    getattr(r, 'student_name', ''),
                    getattr(r, 'class_level', ''),
                    getattr(r, 'status', ''),
                    getattr(r, 'guardian_name', ''),
                    getattr(r, 'phone', ''),
                    r.created_at.strftime('%Y-%m-%d %H:%M') if getattr(r, 'created_at', None) else ''
                ])
            csv_data = buf.getvalue()
            return Response(csv_data, mimetype='text/csv', headers={
                'Content-Disposition': 'attachment; filename=online_registrations.csv'
            })

    except Exception:
        # fallback: جدول غير موجود أو أي خطأ — استخدم بيانات مبدئية لعرض التصميم
        requests_list = [
            { 'id': 1001, 'student_name': 'محمد أحمد', 'class_level': 'الأول أساس', 'status': 'new' },
            { 'id': 1002, 'student_name': 'سارة علي', 'class_level': 'الثاني أساس', 'status': 'review' },
            { 'id': 1003, 'student_name': 'آدم يوسف', 'class_level': 'الأول متوسط', 'status': 'done' },
        ]
        class_filters = ['الأول أساس', 'الثاني أساس', 'الثالث أساس', 'الأول متوسط', 'الثاني متوسط']
        stats['total'] = len(requests_list)
        for r in requests_list:
            s = (r.get('status') or '').lower()
            if s in stats:
                stats[s] += 1

    from app.models.school_settings import SchoolSettings
    settings = None
    try:
        settings = SchoolSettings.get_cached()
    except Exception:
        settings = None
    return render_template('admin/online_registration.html', requests_list=requests_list, class_filters=class_filters, stats=stats, settings=settings)

@admin_bp.route('/admin/online-registration/<int:req_id>')
@admin_required
def online_registration_detail(req_id: int):
    """صفحة تفاصيل طلب تسجيل."""
    try:
        from app.models.online_registration import OnlineRegistration
        from app.models.school_settings import SchoolSettings
        rec = OnlineRegistration.query.get_or_404(req_id)
        settings = SchoolSettings.get_cached()
        return render_template('admin/online_registration_detail.html', rec=rec, settings=settings)
    except Exception as e:
        # في حال عدم توفر الجدول بعد
        flash('تعذر فتح تفاصيل الطلب (هل تم إنشاء جدول التسجيلات؟): %s' % str(e), 'warning')
        return redirect(url_for('admin.online_registration_admin'))

# ==== الفصول المطابقة لطلب أونلاين ====
@admin_bp.route('/admin/online-registration/<int:req_id>/eligible_classes')
@admin_required
def online_registration_eligible_classes(req_id: int):
    try:
        from app.models.online_registration import OnlineRegistration
        from app.models import Classroom
        rec = OnlineRegistration.query.get_or_404(req_id)
        base_q = Classroom.query
        from sqlalchemy import or_
        # المحاولة 1: مطابقة النوع والصف بدقة/بالاسم
        q1 = base_q
        if rec.level_type:
            q1 = q1.filter(Classroom.type == rec.level_type)
        if rec.class_level:
            q1 = q1.filter(or_(Classroom.grade == rec.class_level, Classroom.name.ilike(f"%{rec.class_level}%")))
        rows = q1.order_by(Classroom.name.asc()).all()
        # المحاولة 2: إن لم نجد، طابق الصف فقط
        if not rows and rec.class_level:
            q2 = base_q.filter(or_(Classroom.grade == rec.class_level, Classroom.name.ilike(f"%{rec.class_level}%")))
            rows = q2.order_by(Classroom.name.asc()).all()
        # المحاولة 3: إن لم نجد، طابق النوع فقط
        if not rows and rec.level_type:
            q3 = base_q.filter(Classroom.type == rec.level_type)
            rows = q3.order_by(Classroom.name.asc()).all()
        # المحاولة 4: كملاذ أخير، جميع الفصول
        if not rows:
            rows = base_q.order_by(Classroom.name.asc()).all()
        out = [
            {
                'id': c.id,
                'name': c.name,
                'type': c.type,
                'grade': c.grade,
                'fee_k': int(c.fee or 0),
                'max_students': int(c.max_students or 0),
                'student_count': int(c.student_count or 0),
            }
            for c in rows
        ]
        # فرز اختياري: المتاحة مقاعدها أولاً
        out.sort(key=lambda x: (0 if (x['max_students'] - x['student_count']) > 0 else 1, x['name']))
        return jsonify({'success': True, 'classes': out})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# ==== رابط مراسلة الإدارة ببيانات الطلب (واتساب) ====
@admin_bp.route('/admin/online-registration/<int:req_id>/contact-whatsapp')
@admin_required
def online_registration_contact_whatsapp(req_id: int):
    """تجهيز رسالة واتساب تحتوي بيانات الطلب لإرسالها إلى رقم الإدارة إن وُجد."""
    try:
        from urllib.parse import quote, urlencode
        from app.models.online_registration import OnlineRegistration
        from app.models.school_settings import SchoolSettings
        rec = OnlineRegistration.query.get_or_404(req_id)
        settings = None
        try:
            settings = SchoolSettings.get_cached()
        except Exception:
            settings = None
        import os
        admin_wa = (getattr(settings, 'admin_whatsapp', None) or '').strip()
        # طبيع رقم الواتساب إلى أرقام فقط (مع دعم كود دولة افتراضي)
        norm_phone = ''.join([c for c in admin_wa if c.isdigit() or c == '+']).lstrip('+')
        if norm_phone.startswith('0') and os.getenv('WHATSAPP_DEFAULT_CC'):
            norm_phone = os.getenv('WHATSAPP_DEFAULT_CC').lstrip('+') + norm_phone.lstrip('0')
        school_name = (getattr(settings, 'school_name', None) or '').strip() or 'المدرسة'

        lines = []
        lines.append('طلب تسجيل أونلاين جديد')
        lines.append('المدرسة: ' + school_name)
        lines.append('اسم الطالب: ' + (rec.student_name or ''))
        if rec.registration_number:
            lines.append('رقم الطلب: ' + str(rec.registration_number))
        else:
            lines.append('رقم الطلب الداخلي: #' + str(rec.id))
        if getattr(rec, 'level_type', None):
            lines.append('المستوى: ' + str(rec.level_type))
        if getattr(rec, 'class_level', None):
            lines.append('الصف: ' + str(rec.class_level))
        if getattr(rec, 'guardian_name', None):
            lines.append('ولي الأمر: ' + str(rec.guardian_name))
        if getattr(rec, 'phone', None):
            lines.append('رقم الهاتف: ' + str(rec.phone))

        text_raw = '\n'.join(lines)
        if norm_phone:
            wa_url = 'https://api.whatsapp.com/send?' + urlencode({'phone': norm_phone, 'text': text_raw})
        else:
            wa_url = 'https://api.whatsapp.com/send?' + urlencode({'text': text_raw})
        return jsonify({'success': True, 'wa_url': wa_url})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# ==== رابط مراسلة ولي الأمر ببيانات الطلب (واتساب مباشر) ====
@admin_bp.route('/admin/online-registration/<int:req_id>/contact-guardian')
@admin_required
def online_registration_contact_guardian(req_id: int):
    """تجهيز رابط واتساب لمراسلة ولي الأمر مباشرة مع تضمين بيانات الطلب."""
    try:
        from urllib.parse import urlencode
        from app.models.online_registration import OnlineRegistration
        from app.models.school_settings import SchoolSettings
        rec = OnlineRegistration.query.get_or_404(req_id)
        if not getattr(rec, 'phone', None):
            return jsonify({'success': False, 'error': 'no_guardian_phone'}), 400
        # طبّع رقم ولي الأمر
        import os
        guardian_raw = (rec.phone or '').strip()
        guardian_phone = ''.join([c for c in guardian_raw if c.isdigit() or c == '+']).lstrip('+')
        if guardian_phone.startswith('0') and os.getenv('WHATSAPP_DEFAULT_CC'):
            guardian_phone = os.getenv('WHATSAPP_DEFAULT_CC').lstrip('+') + guardian_phone.lstrip('0')
        # نبني الرسالة
        try:
            settings = SchoolSettings.get_cached()
            school_name = (getattr(settings, 'school_name', None) or '').strip() or 'المدرسة'
        except Exception:
            school_name = 'المدرسة'
        lines = []
        lines.append('مرحباً، هذه رسالة من إدارة ' + school_name)
        lines.append('تم استلام طلب تسجيل جديد')
        lines.append('اسم الطالب: ' + (rec.student_name or ''))
        if rec.registration_number:
            lines.append('رقم الطلب: ' + str(rec.registration_number))
        else:
            lines.append('رقم الطلب الداخلي: #' + str(rec.id))
        if getattr(rec, 'level_type', None):
            lines.append('المستوى: ' + str(rec.level_type))
        if getattr(rec, 'class_level', None):
            lines.append('الصف: ' + str(rec.class_level))
        lines.append('سنقوم بالتواصل معكم قريباً لاستكمال الإجراءات')
        text_raw = '\n'.join(lines)
        wa_url = 'https://api.whatsapp.com/send?' + urlencode({'phone': guardian_phone, 'text': text_raw})
        return jsonify({'success': True, 'wa_url': wa_url})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# ==== قبول الطلب: إنشاء الطالب وإضافته للفصل وإصدار إيصال اختياري ====
@admin_bp.route('/admin/online-registration/<int:req_id>/accept', methods=['POST'])
@admin_required
def online_registration_accept(req_id: int):
    try:
        from app.models.online_registration import OnlineRegistration
        from app.models import Student, Classroom
        from app.models.financial import StudentFee, Receipt
        from flask_login import current_user
        from datetime import datetime
        rec = OnlineRegistration.query.get_or_404(req_id)
        data = request.get_json() if request.is_json else request.form
        classroom_id = int((data.get('classroom_id') or 0))
        fees_amount_k = float((data.get('fees_amount_k') or 0) or 0)
        if classroom_id <= 0:
            return jsonify({'success': False, 'error': 'invalid_class'}), 400
        cls = Classroom.query.get_or_404(classroom_id)
        # إنشاء الطالب
        stu = Student(
            name=rec.student_name,
            classroom_id=cls.id,
            guardian_phone=rec.phone,
            registration_method='online',
            class_fee=int(cls.fee or 0),  # بالآلاف كما في النموذج
            fees_amount=0.0,
            remaining_fee=float(int(cls.fee or 0) * 1000.0),
            paid_percent=0.0,
            fees_paid=False,
        )
        db.session.add(stu)
        # زيادة عداد الفصل
        cls.student_count = int((cls.student_count or 0) + 1)
        # تهيئة قبول بدون دفع أو مع دفع أولي
        receipt_id = None
        if fees_amount_k > 0:
            amount = float(fees_amount_k) * 1000.0
            # تحديث حقول الطالب بالجنيه
            stu.fees_amount = float(stu.fees_amount or 0) + amount
            class_fee = float(stu.class_fee or 0) * 1000.0
            stu.remaining_fee = max(class_fee - float(stu.fees_amount or 0), 0.0)
            if class_fee > 0:
                stu.paid_percent = round(min(100.0, float(stu.fees_amount or 0) / class_fee * 100.0), 2)
            else:
                stu.paid_percent = 0.0
            if float(stu.fees_amount or 0) >= class_fee and class_fee > 0:
                stu.fees_paid = True
                stu.fees_amount = class_fee
                stu.remaining_fee = 0.0
                stu.paid_percent = 100.0
            # سجل دفع
            fee_record = StudentFee(
                student=stu,
                amount=amount,
                is_paid=True,
                payment_date=datetime.now(),
                fee_type='رسوم تسجيل',
                description=f'دفعة أولى من قبول طلب أونلاين #{rec.id}'
            )
            db.session.add(fee_record)
            # إيصال
            try:
                from app.models.school_settings import SchoolSettings
                settings = SchoolSettings.get_cached()
                school_name = (getattr(settings, 'school_name', None) or '').strip() or "مدرستي الذكية"
            except Exception:
                school_name = "مدرستي الذكية"
            now = datetime.now()
            signature = current_user.username if hasattr(current_user, 'username') else 'الإدارة'
            receipt_number = f"R-{now.strftime('%Y%m%d-%H%M%S')}-{rec.id}"
            receipt = Receipt(
                student=stu,
                student_name=stu.name,
                classroom_name=cls.name,
                amount=amount,
                total_paid=stu.fees_amount,
                total_fees=class_fee,
                remaining_amount=stu.remaining_fee,
                receipt_number=receipt_number,
                payment_date=now,
                school_name=school_name,
                signature=signature
            )
            db.session.add(receipt)
            db.session.flush()  # للحصول على id
            receipt_id = receipt.id
        # تحديث حالة الطلب إلى مكتمل
        rec.status = 'done'
        db.session.commit()
        return jsonify({'success': True, 'student_id': stu.id, 'classroom_id': cls.id, 'receipt_id': receipt_id})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@admin_bp.route('/admin/online-registration/<int:req_id>/latest-receipt')
@admin_required
def online_registration_latest_receipt(req_id: int):
    """إيجاد أحدث إيصال لطالب مرتبط بالطلب عبر رقم الهاتف، وإرجاع رابط واتساب والمعاينة."""
    try:
        from app.models.online_registration import OnlineRegistration
        from app.models import Student
        from app.models.financial import Receipt
        from app.models.school_settings import SchoolSettings
        from urllib.parse import quote
        from flask import url_for
        rec = OnlineRegistration.query.get_or_404(req_id)
        phone = (rec.phone or '').strip()
        if not phone:
            return jsonify({'success': False, 'error': 'no_phone'}), 400
        # طابق حسب رقم ولي الأمر
        student = Student.query.filter(Student.guardian_phone == phone).order_by(Student.id.desc()).first()
        if not student:
            return jsonify({'success': False, 'error': 'student_not_found'}), 404
        # أحدث إيصال للطالب
        receipt = Receipt.query.filter(Receipt.student_id == student.id).order_by(Receipt.id.desc()).first()
        if not receipt:
            return jsonify({'success': True, 'student_id': student.id, 'has_receipt': False})
        # روابط المعاينة والطباعة
        receipt_id = receipt.id
        receipt_link = url_for('receipt.show_receipt_popup', receipt_id=receipt_id, _external=True)
        # بناء رسالة واتساب بسيطة
        school_name = (SchoolSettings.get_cached().school_name if hasattr(SchoolSettings, 'get_cached') else None) or 'المدرسة'
        lines = []
        lines.append('إيصال دفع الرسوم')
        lines.append('المدرسة: ' + str(school_name))
        # استخدم اسم الطالب من الإيصال لضمان التطابق مع لحظة الإصدار
        lines.append('الطالب: ' + (getattr(receipt, 'student_name', None) or getattr(student, 'name', '') or ''))
        if getattr(receipt, 'classroom_name', None):
            lines.append('الفصل: ' + str(receipt.classroom_name))
        try:
            paid_amount = int(getattr(receipt, 'amount', 0) or 0)
        except Exception:
            paid_amount = getattr(receipt, 'amount', 0) or 0
        lines.append('المبلغ المدفوع: ' + str(paid_amount) + ' جنيه')
        # الإجماليات
        total_fees = getattr(receipt, 'total_fees', 0) or 0
        total_paid = getattr(receipt, 'total_paid', 0) or 0
        remaining_amount = getattr(receipt, 'remaining_amount', 0) or 0
        if total_fees:
            lines.append('إجمالي الرسوم: ' + str(int(total_fees)) + ' جنيه')
        lines.append('إجمالي المدفوع حتى الآن: ' + str(int(total_paid)) + ' جنيه')
        lines.append('المبلغ المتبقي: ' + str(int(remaining_amount)) + ' جنيه')
        # تاريخ الدفع حسب payment_date في الإيصال، وإلا created_at
        if getattr(receipt, 'payment_date', None):
            try:
                dt = receipt.payment_date.strftime('%Y-%m-%d %H:%M')
                lines.append('التاريخ: ' + dt)
            except Exception:
                pass
        elif getattr(receipt, 'created_at', None):
            try:
                dt = receipt.created_at.strftime('%Y-%m-%d %H:%M')
                lines.append('التاريخ: ' + dt)
            except Exception:
                pass
        if getattr(receipt, 'receipt_number', None):
            lines.append('رقم الإيصال: ' + str(receipt.receipt_number))
        if getattr(receipt, 'signature', None):
            lines.append('المسؤول: ' + str(receipt.signature))
        # معلومات البنك من الإعدادات
        try:
            settings = SchoolSettings.get_cached()
        except Exception:
            settings = None
        if settings:
            if getattr(settings, 'bank_account_number', None):
                lines.append('رقم الحساب: ' + str(settings.bank_account_number))
            if getattr(settings, 'bank_name', None):
                lines.append('البنك: ' + str(settings.bank_name))
            if getattr(settings, 'bank_account_holder', None):
                lines.append('اسم الحساب: ' + str(settings.bank_account_holder))
        lines.append('رابط الإيصال: ' + receipt_link)
        wa_text = quote("\n".join(lines))
        wa_url = 'https://wa.me/?text=' + wa_text
        return jsonify({
            'success': True,
            'student_id': student.id,
            'receipt_id': receipt_id,
            'receipt_link': receipt_link,
            'wa_url': wa_url,
            'has_receipt': True,
            'details': {
                'student_name': getattr(receipt, 'student_name', None) or getattr(student, 'name', '') or '',
                'classroom_name': getattr(receipt, 'classroom_name', None),
                'paid_amount': int(paid_amount),
                'total_fees': int(total_fees) if total_fees else 0,
                'total_paid': int(total_paid) if total_paid else int(paid_amount),
                'remaining_amount': int(remaining_amount) if remaining_amount else 0,
                'payment_date': receipt.payment_date.strftime('%Y-%m-%d %H:%M') if getattr(receipt, 'payment_date', None) else None,
                'receipt_number': getattr(receipt, 'receipt_number', None),
                'signature': getattr(receipt, 'signature', None),
                'bank_account_number': getattr(settings, 'bank_account_number', None) if settings else None,
                'bank_name': getattr(settings, 'bank_name', None) if settings else None,
                'bank_account_holder': getattr(settings, 'bank_account_holder', None) if settings else None,
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# ========== إدارة التسجيل أونلاين (إنشاء/تعديل/حذف/تحديث حالة) ==========
@admin_bp.route('/admin/online-registration/add', methods=['GET', 'POST'])
@admin_required
def online_registration_add():
    try:
        from app.models.online_registration import OnlineRegistration
        if request.method == 'POST':
            name = (request.form.get('student_name') or '').strip()
            class_level = (request.form.get('class_level') or '').strip() or None
            reg_no = (request.form.get('registration_number') or '').strip() or None
            guardian_name = (request.form.get('guardian_name') or '').strip() or None
            phone = (request.form.get('phone') or '').strip() or None
            notes = (request.form.get('notes') or '').strip() or None
            status = (request.form.get('status') or 'new').strip().lower()
            if not name:
                flash('يرجى إدخال اسم الطالب', 'warning')
            else:
                rec = OnlineRegistration(
                    student_name=name,
                    class_level=class_level,
                    registration_number=reg_no,
                    guardian_name=guardian_name,
                    phone=phone,
                    notes=notes,
                    status=status if status in ('new','review','done') else 'new'
                )
                db.session.add(rec)
                db.session.commit()
                flash('تم إضافة طلب التسجيل بنجاح', 'success')
                return redirect(url_for('admin.online_registration_admin'))
        # GET
        return render_template('admin/online_registration_form.html', rec=None, form_action=url_for('admin.online_registration_add'))
    except Exception as e:
        db.session.rollback()
        flash('تعذر معالجة الطلب: ' + str(e), 'danger')
        return redirect(url_for('admin.online_registration_admin'))

@admin_bp.route('/admin/online-registration/edit/<int:req_id>', methods=['GET', 'POST'])
@admin_required
def online_registration_edit(req_id: int):
    try:
        from app.models.online_registration import OnlineRegistration
        rec = OnlineRegistration.query.get_or_404(req_id)
        if request.method == 'POST':
            name = (request.form.get('student_name') or '').strip()
            if not name:
                flash('يرجى إدخال اسم الطالب', 'warning')
            else:
                rec.student_name = name
                rec.class_level = (request.form.get('class_level') or '').strip() or None
                rec.registration_number = (request.form.get('registration_number') or '').strip() or None
                rec.guardian_name = (request.form.get('guardian_name') or '').strip() or None
                rec.phone = (request.form.get('phone') or '').strip() or None
                rec.notes = (request.form.get('notes') or '').strip() or None
                status = (request.form.get('status') or '').strip().lower()
                if status in ('new','review','done'):
                    rec.status = status
                db.session.commit()
                flash('تم تحديث الطلب بنجاح', 'success')
                return redirect(url_for('admin.online_registration_admin'))
        return render_template('admin/online_registration_form.html', rec=rec, form_action=url_for('admin.online_registration_edit', req_id=req_id))
    except Exception as e:
        db.session.rollback()
        flash('تعذر تعديل الطلب: ' + str(e), 'danger')
        return redirect(url_for('admin.online_registration_admin'))

@admin_bp.route('/admin/online-registration/delete/<int:req_id>', methods=['POST'])
@admin_required
def online_registration_delete(req_id: int):
    try:
        from app.models.online_registration import OnlineRegistration
        rec = OnlineRegistration.query.get_or_404(req_id)
        db.session.delete(rec)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

@admin_bp.route('/admin/online-registration/status/<int:req_id>', methods=['POST'])
@admin_required
def online_registration_status(req_id: int):
    try:
        from app.models.online_registration import OnlineRegistration
        rec = OnlineRegistration.query.get_or_404(req_id)
        new_status = (request.json.get('status') if request.is_json else request.form.get('status')) or ''
        new_status = new_status.strip().lower()
        if new_status not in ('new','review','done'):
            return jsonify({'success': False, 'error': 'حالة غير صالحة'}), 400
        rec.status = new_status
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

# تفاصيل دفعة أرشيف محددة
@admin_bp.route('/admin/archive/<int:batch_id>')
@admin_required
def archive_show(batch_id: int):
    from datetime import datetime, timedelta
    from app.models.archive import ArchiveBatch
    batch = ArchiveBatch.query.get_or_404(batch_id)
    # احصاءات مبسطة لكل لقطة
    snaps = sorted(batch.snapshots, key=lambda s: s.domain)
    can_rollback = False
    try:
        can_rollback = (datetime.utcnow() - batch.created_at) <= timedelta(days=30)
    except Exception:
        can_rollback = False
    return render_template('admin/archive_show.html', batch=batch, snaps=snaps, can_rollback=can_rollback)

# ===================== صفحة التسجيل أونلاين العامة (بدون صلاحيات) =====================
@admin_bp.route('/online/register', methods=['GET', 'POST'])
def public_online_registration():
    """نموذج تسجيل أونلاين متاح للجميع بدون تسجيل دخول."""
    # عند الإرسال نحاول الحفظ في قاعدة البيانات إن كان الجدول موجوداً
    if request.method == 'POST':
        name = (request.form.get('student_name') or '').strip()
        # نموذج جديد: نوع المستوى + الصف
        level_type = (request.form.get('level_type') or '').strip()
        class_grade = (request.form.get('class_grade') or '').strip()
        class_level = class_grade or None
        guardian_name = (request.form.get('guardian_name') or '').strip() or None
        phone = (request.form.get('phone') or '').strip() or None
        notes = (request.form.get('notes') or '').strip() or None

        # ملفات الصور (رفع ملف مباشر)
        student_photo_file = request.files.get('student_photo')
        report_card_file = request.files.get('report_card_file')
        # صور ملتقطة بالكاميرا (base64)
        student_photo_data = (request.form.get('student_photo_data') or '').strip()
        report_card_data = (request.form.get('report_card_data') or '').strip()

        def save_image_upload(file_storage, prefix):
            if not file_storage or not getattr(file_storage, 'filename', ''):
                return None
            try:
                import os, time
                from werkzeug.utils import secure_filename
                from PIL import Image
                # تحقق من نوع الملف (صورة فقط)
                content_type = (getattr(file_storage, 'mimetype', '') or '').lower()
                if not content_type.startswith('image/'):
                    flash('الملف المرفوع يجب أن يكون صورة فقط', 'warning')
                    return None
                _ = secure_filename(file_storage.filename)  # sanitize (not used further)
                upload_dir = os.path.join(current_app.static_folder, 'uploads')
                os.makedirs(upload_dir, exist_ok=True)
                unique = f"{prefix}_{int(time.time())}.webp"
                file_path = os.path.join(upload_dir, unique)
                # فتح بالصورة وضغط/تصغير
                img = Image.open(file_storage.stream)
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
                img.save(file_path, format='WEBP', quality=85, method=6)
                return f"uploads/{unique}"
            except Exception:
                return None

        def save_image_dataurl(data_url, prefix):
            if not data_url or not data_url.startswith('data:image/'):
                return None
            try:
                import os, base64, re, time, io
                from PIL import Image
                m = re.match(r'^data:image/(png|jpeg|jpg|webp);base64,(.+)$', data_url)
                if not m:
                    return None
                raw = base64.b64decode(m.group(2))
                img = Image.open(io.BytesIO(raw)).convert('RGB')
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
                upload_dir = os.path.join(current_app.static_folder, 'uploads')
                os.makedirs(upload_dir, exist_ok=True)
                unique = f"{prefix}_{int(time.time())}.webp"
                file_path = os.path.join(upload_dir, unique)
                img.save(file_path, format='WEBP', quality=85, method=6)
                return f"uploads/{unique}"
            except Exception:
                return None

        if not name:
            flash('يرجى إدخال اسم الطالب', 'warning')
        else:
            try:
                from app.models.online_registration import OnlineRegistration
                import random
                # توليد رقم طلب مكون من 8 أرقام بشكل فريد
                def generate_code():
                    return str(random.randint(10_000_000, 99_999_999))
                reg_num = generate_code()
                # التحقق من التفرد بعدة محاولات بسيطة
                try:
                    attempts = 0
                    while attempts < 5 and OnlineRegistration.query.filter_by(registration_number=reg_num).first():
                        reg_num = generate_code()
                        attempts += 1
                except Exception:
                    # لو الجدول غير متاح بعد، سنستخدم الرقم كما هو دون تحقق
                    pass
                # حفظ الصور إن توفرت
                student_photo_path = save_image_upload(student_photo_file, 'student_photo') or save_image_dataurl(student_photo_data, 'student_photo')
                report_card_path = save_image_upload(report_card_file, 'report_card') or save_image_dataurl(report_card_data, 'report_card')

                rec = OnlineRegistration(
                    student_name=name,
                    level_type=level_type or None,
                    class_level=class_level,
                    guardian_name=guardian_name,
                    phone=phone,
                    notes=notes,
                    status='new',
                    registration_number=reg_num,
                    student_photo_path=student_photo_path,
                    report_card_path=report_card_path
                )
                db.session.add(rec)
                db.session.commit()
                # إرسال إشعار للإدارة
                try:
                    from app.services.notification_service import NotificationService
                    # إشعار النظام العام (أنواع الإشعارات)
                    NotificationService.notify_admin(
                        type_name='online_registration_new',
                        title='طلب تسجيل أونلاين جديد',
                        body=f"طلب جديد: {name} - الصف: {class_level or 'غير محدد'}",
                        url=url_for('admin.online_registration_admin'),
                        data={'registration_number': reg_num, 'student_name': name, 'class_level': class_level, 'level_type': level_type}
                    )
                    # إشعار لوحة الإدارة (يرتبط بأيقونة الجرس وقائمة الإشعارات)
                    NotificationService.notify_admin_panel(
                        title='طلب تسجيل أونلاين جديد',
                        body=f"رقم الطلب: {reg_num} - الطالب: {name}",
                        url=url_for('admin.online_registration_admin')
                    )
                except Exception:
                    pass
                # إعادة التوجيه مع تمرير كود الطلب وبيانات مختصرة لعرضها في الواجهة/الرسالة
                return redirect(url_for(
                    'admin.public_online_registration',
                    code=reg_num,
                    name=name,
                    level_type=level_type,
                    class_grade=class_grade
                ))
            except Exception as e:
                db.session.rollback()
                # في حال عدم توفر الجدول بعد أو أي خطأ آخر
                flash('تعذر حفظ الطلب حالياً، يرجى المحاولة لاحقاً. السبب: ' + str(e), 'danger')

    # عرض النموذج
    # لا حاجة لجلب الفصول من DB هنا؛ سنبنيها في الواجهة حسب نوع المستوى
    # رقم واتساب الإدارة/البوت من الإعدادات (إن وُجد)
    admin_whatsapp = None
    try:
        settings = SchoolSettings.get_cached()
        import re
        # الأفضل استخدام رقم البوت إن وُجد لكي يستقبل الرد التلقائي عبر webhook
        if settings and getattr(settings, 'admin_whatsapp_bot', None):
            admin_whatsapp = re.sub(r'\D+', '', settings.admin_whatsapp_bot or '')
        elif settings and getattr(settings, 'admin_whatsapp', None):
            admin_whatsapp = re.sub(r'\D+', '', settings.admin_whatsapp or '')
        elif settings and getattr(settings, 'admin_phone', None):
            admin_whatsapp = re.sub(r'\D+', '', settings.admin_phone or '')
    except Exception:
        admin_whatsapp = None
    return render_template('public/online_register.html', admin_whatsapp=admin_whatsapp)

@admin_bp.route('/admin/archive/<int:batch_id>/rollback', methods=['POST'])
@admin_required
def archive_rollback(batch_id: int):
    """تراجع عن إغلاق العام خلال 30 يوماً مع أخذ نسخ احتياطية وحذف الدفعة."""
    from flask import request
    try:
        from app.services.archive_rollback_service import ArchiveRollbackService
    except Exception as e:
        flash('خدمة التراجع غير متوفرة: ' + str(e), 'danger')
        return redirect(url_for('admin.archive_show', batch_id=batch_id))

# ===================== عداد طلبات التسجيل الجديدة (لشارة الشريط الجانبي) =====================
@admin_bp.route('/admin/api/online-registrations/new_count')
@admin_required
def api_online_registrations_new_count():
    try:
        from app.models.online_registration import OnlineRegistration
        from sqlalchemy import func
        c = OnlineRegistration.query.filter(OnlineRegistration.status == 'new').with_entities(func.count()).scalar() or 0
        return jsonify({'success': True, 'count': int(c)})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'count': 0})

# ---- ACL Helpers ----
def user_has_permission(user_id: int, perm_key: str) -> bool:
    try:
        from app.models.acl import Permission, UserPermission, UserRole, RolePermission
        from app.models.user import User
        # direct user permission
        from app import db
        p = Permission.query.filter_by(key=perm_key).first()
        if not p:
            return False
        if UserPermission.query.filter_by(user_id=user_id, permission_id=p.id).first():
            return True
        # via role
        ur = UserRole.query.filter_by(user_id=user_id).first()
        if not ur:
            return False
        return RolePermission.query.filter_by(role_id=ur.role_id, permission_id=p.id).first() is not None
    except Exception:
        return False

def require_permission(perm_key: str):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('admin.login'))
            if not user_has_permission(current_user.id, perm_key):
                flash('ليس لديك صلاحية الوصول إلى هذه الصفحة', 'danger')
                return redirect(url_for('admin.dashboard')) if 'admin.dashboard' in current_app.view_functions else redirect('/')
            return fn(*args, **kwargs)
        return wrapper
    return decorator

def _seed_default_permissions():
    """أنشئ مجموعة صلاحيات افتراضية شائعة إن لم تكن موجودة."""
    try:
        from app import db
        from app.models.acl import Permission, Role, RolePermission
        defaults = [
            ('users.manage', 'إدارة المستخدمين', 'المستخدمون'),
            ('roles.manage', 'إدارة الأدوار والصلاحيات', 'المستخدمون'),
            ('landing.manage', 'إدارة صفحة الهبوط', 'الواجهة'),
            ('staff.manage', 'إدارة الطاقم', 'الواجهة'),
            ('activities.manage', 'إدارة الفعاليات', 'الواجهة'),
            ('gallery.manage', 'إدارة المعرض', 'الواجهة'),
            ('services.manage', 'إدارة الخدمات', 'الواجهة'),
            ('levels.manage', 'إدارة المستويات', 'الواجهة'),
            ('timetables.manage', 'إدارة الجداول الدراسية', 'الأكاديمي'),
            ('exams.manage', 'إدارة جداول الامتحانات', 'الأكاديمي'),
            ('registrations.manage', 'إدارة طلبات التسجيل', 'التسجيل'),
            ('notifications.manage', 'إدارة الإشعارات', 'النظام'),
            ('finance.view', 'عرض البيانات المالية', 'المالية'),
            ('finance.manage', 'إدارة البيانات المالية', 'المالية'),
        ]
        created_ids = []
        for key, name, group in defaults:
            if not Permission.query.filter_by(key=key).first():
                p = Permission(key=key, name=name, group=group)
                db.session.add(p)
                db.session.flush()
                created_ids.append(p.id)
        if created_ids:
            db.session.commit()
        # تأكد من وجود دور "مدير نظام" واجعل له كل الصلاحيات
        admin_role = Role.query.filter_by(name='مدير نظام').first()
        if not admin_role:
            admin_role = Role(name='مدير نظام', description='صلاحيات كاملة')
            db.session.add(admin_role)
            db.session.commit()
        # اربط كل الصلاحيات بالدور
        from sqlalchemy import not_, exists
        from app.models.acl import Permission as P, RolePermission as RP
        all_perms = P.query.all()
        for p in all_perms:
            if not RP.query.filter_by(role_id=admin_role.id, permission_id=p.id).first():
                db.session.add(RP(role_id=admin_role.id, permission_id=p.id))
        db.session.commit()
    except Exception:
        pass

# ===================== إدارة الأدوار والصلاحيات (ACL) =====================
@admin_bp.route('/admin/acl', methods=['GET', 'POST'])
@admin_required
def admin_acl():
    from app import db
    from app.models.user import User
    from app.models.acl import Role, Permission, UserRole, RolePermission, UserPermission
    # تأمين: إنشاء الجداول إذا لم تكن موجودة (حل سريع، يُفضّل لاحقًا ترحيل Alembic)
    try:
        db.create_all()
    except Exception:
        pass
    # زرع صلاحيات افتراضية وأدوار أساسية
    _seed_default_permissions()
    # تعيين دور مدير نظام للمستخدم الحالي إذا لم يكن لديه أي دور لئلا يُقفل عليه الوصول لاحقًا
    try:
        if current_user.is_authenticated:
            admin_role = Role.query.filter_by(name='مدير نظام').first()
            if admin_role and not UserRole.query.filter_by(user_id=current_user.id).first():
                db.session.add(UserRole(user_id=current_user.id, role_id=admin_role.id))
                db.session.commit()
    except Exception:
        db.session.rollback()

    if request.method == 'POST':
        action = (request.form.get('action') or '').strip()
        try:
            if action == 'add_permission':
                key = (request.form.get('perm_key') or '').strip()
                name = (request.form.get('perm_name') or '').strip() or key
                group = (request.form.get('perm_group') or '').strip() or None
                if not key:
                    flash('معرّف الصلاحية مطلوب', 'warning')
                else:
                    if not Permission.query.filter_by(key=key).first():
                        db.session.add(Permission(key=key, name=name, group=group))
                        db.session.commit()
                        flash('تمت إضافة الصلاحية', 'success')
            elif action == 'add_role':
                name = (request.form.get('role_name') or '').strip()
                description = (request.form.get('role_desc') or '').strip() or None
                if not name:
                    flash('اسم الدور مطلوب', 'warning')
                else:
                    role = Role(name=name, description=description)
                    db.session.add(role)
                    db.session.commit()
                    # إسناد صلاحيات للدور إن اختيرت
                    perm_ids = request.form.getlist('role_perm_ids')
                    if perm_ids:
                        for pid in perm_ids:
                            db.session.add(RolePermission(role_id=role.id, permission_id=int(pid)))
                        db.session.commit()
                    flash('تمت إضافة الدور', 'success')
            elif action == 'add_user':
                username = (request.form.get('username') or '').strip()
                email = (request.form.get('email') or '').strip()
                password = (request.form.get('password') or '').strip()
                role_id = (request.form.get('user_role_id') or '').strip()
                if not username or not email or not password:
                    flash('الاسم والبريد وكلمة المرور مطلوبة', 'warning')
                else:
                    if User.query.filter((User.username==username)|(User.email==email)).first():
                        flash('اسم المستخدم أو البريد مستخدم سابقًا', 'danger')
                    else:
                        u = User(username=username, email=email, role='admin')  # الحقل الحالي يتطلب قيمة
                        u.set_password(password)
                        db.session.add(u)
                        db.session.commit()
                        # إسناد دور إن وجد
                        if role_id:
                            db.session.add(UserRole(user_id=u.id, role_id=int(role_id)))
                        # إسناد صلاحيات محددة
                        perm_ids = request.form.getlist('user_perm_ids')
                        for pid in perm_ids:
                            db.session.add(UserPermission(user_id=u.id, permission_id=int(pid)))
                        db.session.commit()
                        flash('تمت إضافة المستخدم وإسناد الصلاحيات', 'success')
            elif action == 'update_user_perms':
                uid = int(request.form.get('uid'))
                perm_ids = set(int(x) for x in request.form.getlist('user_perm_ids'))
                role_id = (request.form.get('user_role_id') or '').strip()
                # حدث الدور
                if role_id:
                    # احذف أدوار المستخدم ثم عين الدور المختار
                    UserRole.query.filter_by(user_id=uid).delete()
                    db.session.add(UserRole(user_id=uid, role_id=int(role_id)))
                # حدث صلاحيات المستخدم الفردية
                UserPermission.query.filter_by(user_id=uid).delete()
                for pid in perm_ids:
                    db.session.add(UserPermission(user_id=uid, permission_id=pid))
                db.session.commit()
                flash('تم تحديث صلاحيات المستخدم', 'success')
            elif action == 'update_role_perms':
                rid = int(request.form.get('rid'))
                perm_ids = set(int(x) for x in request.form.getlist('role_perm_ids'))
                RolePermission.query.filter_by(role_id=rid).delete()
                for pid in perm_ids:
                    db.session.add(RolePermission(role_id=rid, permission_id=pid))
                db.session.commit()
                flash('تم تحديث صلاحيات الدور', 'success')
        except Exception as e:
            db.session.rollback()
            flash('خطأ: ' + str(e), 'danger')

    users = User.query.order_by(User.id.asc()).all()
    roles = Role.query.order_by(Role.name.asc()).all()
    perms = Permission.query.order_by(Permission.group.asc().nullsfirst(), Permission.name.asc()).all()
    # خرائط للانضمام السريع
    user_roles = {ur.user_id: ur.role_id for ur in UserRole.query.all()}
    user_perms = {}
    for up in UserPermission.query.all():
        user_perms.setdefault(up.user_id, set()).add(up.permission_id)
    role_perms = {}
    for rp in RolePermission.query.all():
        role_perms.setdefault(rp.role_id, set()).add(rp.permission_id)

    return render_template('admin/acl.html', users=users, roles=roles, perms=perms, user_roles=user_roles, user_perms=user_perms, role_perms=role_perms)

# ===================== إدارة طاقم المدرسة (LandingStaff) =====================
@admin_bp.route('/admin/landing-staff')
@admin_required
@require_permission('staff.manage')
def landing_staff_list():
    try:
        from app.models.landing import LandingStaff
        rows = LandingStaff.query.order_by(LandingStaff.order_index.asc(), LandingStaff.id.asc()).all()
        return render_template('admin/landing_staff_list.html', rows=rows)
    except Exception as e:
        flash('تعذر تحميل بيانات الطاقم: ' + str(e), 'danger')
        return render_template('admin/landing_staff_list.html', rows=[])

def _save_upload(file_storage, prefix='staff'):
    if not file_storage or not getattr(file_storage, 'filename', ''):
        return None
    try:
        import os
        from werkzeug.utils import secure_filename
        content_type = (getattr(file_storage, 'mimetype', '') or '').lower()
        if not content_type.startswith('image/'):
            return None
        filename = secure_filename(file_storage.filename)
        base, ext = os.path.splitext(filename)
        ext = ext.lower() or '.jpg'
        unique = f"{prefix}_{int(__import__('time').time())}{ext}"
        upload_dir = os.path.join(current_app.static_folder, 'uploads')
        os.makedirs(upload_dir, exist_ok=True)
        path = os.path.join(upload_dir, unique)
        file_storage.save(path)
        return f"uploads/{unique}"
    except Exception:
        return None

@admin_bp.route('/admin/landing-staff/add', methods=['GET', 'POST'])
@admin_required
def landing_staff_add():
    from app.models.landing import LandingStaff
    if request.method == 'POST':
        name = (request.form.get('name') or '').strip()
        role_title = (request.form.get('role_title') or '').strip() or None
        bio = (request.form.get('bio') or '').strip() or None
        order_index = int((request.form.get('order_index') or 0) or 0)
        is_active = True if (request.form.get('is_active') == 'on') else False
        photo = request.files.get('photo')
        photo_path = _save_upload(photo, 'staff_photo') if photo else None
        if not name:
            flash('الاسم مطلوب', 'warning')
        else:
            row = LandingStaff(name=name, role_title=role_title, bio=bio, photo_path=photo_path, order_index=order_index, is_active=is_active)
            db.session.add(row)
            db.session.commit()
            flash('تمت إضافة العضو بنجاح', 'success')
            return redirect(url_for('admin.landing_staff_list'))
    return render_template('admin/landing_staff_form.html', rec=None, form_action=url_for('admin.landing_staff_add'))

@admin_bp.route('/admin/landing-staff/edit/<int:staff_id>', methods=['GET', 'POST'])
@admin_required
def landing_staff_edit(staff_id: int):
    from app.models.landing import LandingStaff
    rec = LandingStaff.query.get_or_404(staff_id)
    if request.method == 'POST':
        rec.name = (request.form.get('name') or '').strip() or rec.name
        rec.role_title = (request.form.get('role_title') or '').strip() or None
        rec.bio = (request.form.get('bio') or '').strip() or None
        try:
            rec.order_index = int((request.form.get('order_index') or rec.order_index) or 0)
        except Exception:
            pass
        rec.is_active = True if (request.form.get('is_active') == 'on') else False
        if request.files.get('photo'):
            photo_path = _save_upload(request.files.get('photo'), 'staff_photo')
            if photo_path:
                rec.photo_path = photo_path
        db.session.commit()
        flash('تم تحديث بيانات العضو', 'success')
        return redirect(url_for('admin.landing_staff_list'))
    return render_template('admin/landing_staff_form.html', rec=rec, form_action=url_for('admin.landing_staff_edit', staff_id=staff_id))

@admin_bp.route('/admin/landing-staff/delete/<int:staff_id>', methods=['POST'])
@admin_required
def landing_staff_delete(staff_id: int):
    from app.models.landing import LandingStaff
    rec = LandingStaff.query.get_or_404(staff_id)
    db.session.delete(rec)
    db.session.commit()
    return jsonify({'success': True})

@admin_bp.route('/admin/landing-staff/move/<int:staff_id>/<string:direction>', methods=['POST'])
@admin_required
def landing_staff_move(staff_id: int, direction: str):
    """تحريك ترتيب العضو لأعلى/أسفل بتبديل order_index."""
    from app.models.landing import LandingStaff
    rec = LandingStaff.query.get_or_404(staff_id)
    delta = -1 if direction == 'up' else 1
    rec.order_index = int(rec.order_index or 0) + delta
    if rec.order_index < 0:
        rec.order_index = 0
    db.session.commit()
    return jsonify({'success': True, 'order_index': rec.order_index})

@admin_bp.route('/admin/landing-staff/reorder', methods=['POST'])
@admin_required
def landing_staff_reorder():
    """تحديث ترتيب العناصر دفعة واحدة حسب مصفوفة المعرفات الواردة."""
    try:
        data = request.get_json(force=True, silent=True) or {}
        ids = data.get('ids') or []
        if not isinstance(ids, list) or not ids:
            return jsonify({'success': False, 'error': 'no_ids'}), 400
        from app.models.landing import LandingStaff
        # اجلب كل العناصر المطلوبة
        rows = LandingStaff.query.filter(LandingStaff.id.in_(ids)).all()
        # اصنع خريطة للوصول السريع
        by_id = {r.id: r for r in rows}
        # عين order_index بحسب ترتيب القائمة
        for idx, sid in enumerate(ids):
            r = by_id.get(int(sid))
            if r is not None:
                r.order_index = idx
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@admin_bp.route('/admin/api/online-registrations/mark_all_review', methods=['POST'])
@admin_required
def api_online_registrations_mark_all_review():
    """تعيين كل الطلبات بحالة new إلى review وإرجاع عدد الطلبات التي تم تحديثها."""
    try:
        from app.models.online_registration import OnlineRegistration
        q = OnlineRegistration.query.filter(OnlineRegistration.status == 'new')
        changed = 0
        for r in q.all():
            r.status = 'review'
            changed += 1
        if changed:
            db.session.commit()
        return jsonify({'success': True, 'updated': changed})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

    confirm = request.form.get('confirm', '').strip()
    force = request.form.get('force', '') == 'on'
    if confirm != 'CONFIRM':
        flash('يرجى كتابة CONFIRM للتأكيد قبل التراجع.', 'danger')
        return redirect(url_for('admin.archive_show', batch_id=batch_id))

    svc = ArchiveRollbackService()
    result = svc.run(batch_id, force=force)
    if result.success:
        flash(result.message or 'تم التراجع بنجاح.', 'success')
        return redirect(url_for('admin.archive_index'))
    else:
        msg = result.message or 'تعذر تنفيذ التراجع.'
        if result.details.get('unsafe'):
            msg += ' | نشاط بعد الإغلاق: ' + str(result.details.get('unsafe'))
        flash(msg, 'danger')
        return redirect(url_for('admin.archive_show', batch_id=batch_id))

# ===================== توفر الفصول (عام بدون واتساب API) =====================
@admin_bp.route('/public/class-availability')
def public_class_availability_page():
    """صفحة عامة لعرض حالة الفصول حسب النوع والصف (بدون واتساب)."""
    from app.models.classroom import Classroom
    level = (request.args.get('level_type') or '').strip()
    grade = (request.args.get('class_grade') or '').strip()
    rows = []
    if level and grade:
        try:
            rows = Classroom.query.filter_by(type=level, grade=grade).order_by(Classroom.name.asc()).all()
        except Exception:
            rows = []
    # جهّز بيانات العرض
    data = []
    for c in rows:
        max_s = int(getattr(c, 'max_students', 0) or 0)
        cur = int(getattr(c, 'student_count', 0) or 0)
        remaining = max(0, max_s - cur)
        data.append({
            'name': c.name,
            'remaining': remaining,
            'status': 'شاغر' if remaining > 0 else 'ممتلئ',
            'fee': int(getattr(c, 'fee', 0) or 0)
        })
    return render_template('public/class_availability.html', level=level, grade=grade, items=data)

@admin_bp.route('/api/public/class-availability')
def api_public_class_availability():
    """واجهة JSON عامة لعرض حالة الفصول حسب النوع والصف."""
    from app.models.classroom import Classroom
    level = (request.args.get('level_type') or '').strip()
    grade = (request.args.get('class_grade') or '').strip()
    if not level or not grade:
        return jsonify({'success': False, 'error': 'level_type and class_grade are required'}), 400
    try:
        rows = Classroom.query.filter_by(type=level, grade=grade).order_by(Classroom.name.asc()).all()
        out = []
        for c in rows:
            max_s = int(getattr(c, 'max_students', 0) or 0)
            cur = int(getattr(c, 'student_count', 0) or 0)
            remaining = max(0, max_s - cur)
            out.append({
                'name': c.name,
                'remaining': remaining,
                'status': 'شاغر' if remaining > 0 else 'ممتلئ',
                'fee': int(getattr(c, 'fee', 0) or 0)
            })
        return jsonify({'success': True, 'level_type': level, 'class_grade': grade, 'items': out})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# مستكشف الأرشيف مع شريط جانبي وأدوات فلترة
@admin_bp.route('/admin/archive/<int:batch_id>/explore')
@admin_required
def archive_explore(batch_id: int):
    from app.models.archive import ArchiveBatch
    import json
    batch = ArchiveBatch.query.get_or_404(batch_id)
    section = (request.args.get('section') or 'students').strip()

    # تحميل اللقطات المطلوبة حسب القسم
    def _snap(domain):
        s = next((x for x in batch.snapshots if x.domain == domain), None)
        try:
            return json.loads(s.payload_json) if s else []
        except Exception:
            return []

    data = []
    meta = {}
    if section == 'students':
        rows = _snap('students')
        # فلاتر: name, classroom_id, registration_method
        name = (request.args.get('name') or '').strip()
        classroom_id = (request.args.get('classroom_id') or '').strip()
        reg_method = (request.args.get('registration_method') or '').strip()
        def ok(r):
            if name and name not in str(r.get('name','')):
                return False
            if classroom_id and str(r.get('classroom_id','')) != classroom_id:
                return False
            if reg_method and str(r.get('registration_method','')) != reg_method:
                return False
            return True
        data = [r for r in rows if ok(r)]
        meta = {'total': len(rows)}
    elif section == 'accounting':
        # اجمع مصادر متعددة: revenues, expenses, receipts, student_fees
        revs = _snap('revenues')
        exps = _snap('expenses')
        recs = _snap('receipts')
        fees = _snap('student_fees')
        # أضف نوع السجل
        for r in revs:
            r['__type'] = 'revenue'
        for e in exps:
            e['__type'] = 'expense'
        for r in recs:
            r['__type'] = 'receipt'
        for f in fees:
            f['__type'] = 'student_fee'
        rows = revs + exps + recs + fees
        # فلاتر: type, date_from, date_to, amount_min, amount_max
        rec_type = (request.args.get('type') or '').strip()
        date_from = (request.args.get('date_from') or '').strip()
        date_to = (request.args.get('date_to') or '').strip()
        amt_min = request.args.get('amount_min')
        amt_max = request.args.get('amount_max')
        from datetime import datetime as _dt
        def parse_date(s):
            for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%Y-%m', '%Y/%m'):
                try:
                    return _dt.strptime(s, fmt).date()
                except Exception:
                    continue
            return None
        df = parse_date(date_from) if date_from else None
        dt = parse_date(date_to) if date_to else None
        def get_date(r):
            for key in ('date','payment_date','expense_date','created_at'):
                v = r.get(key)
                if v:
                    return str(v)[:10]
            return None
        def get_amount(r):
            for key in ('amount','total_paid','remaining_amount','fees_amount'):
                if r.get(key) is not None:
                    try:
                        return float(r.get(key))
                    except Exception:
                        continue
            return None
        def ok(r):
            if rec_type and r.get('__type') != rec_type:
                return False
            if df or dt:
                ds = get_date(r)
                if not ds:
                    return False
                try:
                    d = parse_date(ds)
                except Exception:
                    d = None
                if d is None:
                    return False
                if df and d < df:
                    return False
                if dt and d > dt:
                    return False
            a = get_amount(r)
            if amt_min is not None and str(amt_min).strip() != '':
                try:
                    if a is None or a < float(amt_min):
                        return False
                except Exception:
                    return False
            if amt_max is not None and str(amt_max).strip() != '':
                try:
                    if a is None or a > float(amt_max):
                        return False
                except Exception:
                    return False
            return True
        data = [r for r in rows if ok(r)]
        meta = {'total': len(rows)}
    else:  # teachers
        teachers = _snap('teachers')
        bonuses = _snap('teacher_bonuses')
        advances = _snap('teacher_advances')
        pays = _snap('salary_payments')
        name = (request.args.get('name') or '').strip()
        is_active = (request.args.get('is_active') or '').strip()
        has_adv = (request.args.get('has_advances') or '').strip()
        # خرائط مساعدة حسب teacher_id
        adv_map = {}
        for a in advances:
            tid = a.get('teacher_id')
            if tid is None:
                continue
            adv_map.setdefault(str(tid), 0)
            try:
                adv_map[str(tid)] += float(a.get('amount') or 0)
            except Exception:
                pass
        def ok(t):
            if name and name not in str(t.get('full_name','')):
                return False
            if is_active:
                exp = (is_active == '1' or is_active.lower() == 'true')
                if bool(t.get('is_active')) != exp:
                    return False
            if has_adv:
                exp = (has_adv == '1' or has_adv.lower() == 'true')
                has_any = adv_map.get(str(t.get('id')), 0) > 0
                if exp and not has_any:
                    return False
                if not exp and has_any:
                    return False
            return True
        data = [t for t in teachers if ok(t)]
        meta = {
            'total': len(teachers),
            'bonuses_count': len(bonuses),
            'advances_count': len(advances),
            'payments_count': len(pays),
        }

    # ترقيم بسيط
    page = max(1, request.args.get('page', default=1, type=int))
    per_page = min(200, max(10, request.args.get('per_page', default=50, type=int)))
    start = (page - 1) * per_page
    end = start + per_page
    page_rows = data[start:end]
    total_pages = (len(data) + per_page - 1) // per_page

    return render_template('admin/archive_explore.html', batch=batch, section=section, rows=page_rows, page=page, per_page=per_page, total=len(data), total_pages=total_pages, meta=meta, query=request.args)

# صفحة طباعة مبسطة للقسم الحالي
@admin_bp.route('/admin/archive/<int:batch_id>/print')
@admin_required
def archive_print(batch_id: int):
    # إعادة استخدام archive_explore للحصول على نفس البيانات، ثم عرض قالب للطباعة فقط
    # سنستدعي الدالة داخليًا بمنطق مشابه (بدون تكرار كبير)
    with current_app.test_request_context():
        pass
    # إعادة توجيه بسيط إلى الاستكشاف لكن مع معلمة print=1 واستخدام قالب آخر
    from app.models.archive import ArchiveBatch
    import json
    batch = ArchiveBatch.query.get_or_404(batch_id)
    section = (request.args.get('section') or 'students').strip()

    # حمّل كما في archive_explore لكن بدون ترقيم
    def _snap(domain):
        s = next((x for x in batch.snapshots if x.domain == domain), None)
        try:
            return json.loads(s.payload_json) if s else []
        except Exception:
            return []
    # استخدم نفس منطق الأقسام لكن اجلب كل النتائج
    request_args = request.args.copy()
    request_args['per_page'] = '1000000'
    # حيلة: استدعي archive_explore للحصول على نفس الفلاتر، لكن هنا سنعيد تجميع المنطق سريعًا لتجنب استدعاء داخلي
    # لتفادي تكرار كبير، يمكن لاحقًا استخراج منطق مشترك.
    # لأجل الإيجاز، سنستخدم نسخة مقتضبة: نعيد توجيه إلى explore ثم نجلب نفس المعلمات في القالب للطباعة
    return redirect(url_for('admin.archive_explore', batch_id=batch_id, **request_args))

# تنفيذ ترقية نهاية العام (Placeholder)
@admin_bp.route('/admin/end_of_year', methods=['POST'])
@admin_required
def end_of_year_action():
    """تشغيل ملخص (Dry-run) لعملية نهاية العام وعرض النتائج دون تعديل قاعدة البيانات."""
    try:
        service = PromotionService()
        result = service.run(dry_run=True)
        if result.success:
            stats = result.stats or {}
            # رسالة موجزة تعرض الأرقام الأساسية
            msg = (
                f"ملخص ترقية نهاية العام (تجريبي): "
                f"إجمالي الطلاب: {stats.get('total_students', 0)} | "
                f"ترفيع: {stats.get('to_promote', 0)} | "
                f"تخرج: {stats.get('to_graduate', 0)} | "
                f"تصفير الرسوم: {stats.get('fee_resets', 0)}"
            )
            flash(msg, 'info')
            flash('لم يتم إجراء أي تغييرات فعلية (وضع تجريبي).', 'warning')
        else:
            flash(result.message or 'تعذّر تنفيذ الملخص التجريبي.', 'danger')
    except Exception as e:
        flash('تعذّر بدء عملية نهاية العام: ' + str(e), 'danger')
    return redirect(url_for('admin.archive_index'))

# تصدير الأرشيف: PDF
@admin_bp.route('/admin/archive/<int:batch_id>/export/pdf')
@admin_required
def archive_export_pdf(batch_id: int):
    from app.models.archive import ArchiveBatch, ArchiveSnapshot
    batch = ArchiveBatch.query.get_or_404(batch_id)
    snaps = {s.domain: s for s in batch.snapshots}
    # ابنِ تقرير HTML بسيط
    from flask import render_template_string
    html = render_template_string(
        """
        <html lang='ar' dir='rtl'>
          <head>
            <meta charset='utf-8'>
            <style> body{font-family: Cairo, Arial, sans-serif;} h1{font-size:18px} table{width:100%; border-collapse:collapse} th,td{border:1px solid #ddd; padding:6px} th{background:#f3f6fb} </style>
          </head>
          <body>
            <h1>تقرير الأرشيف للعام: {{ batch.academic_year }}</h1>
            <p>التاريخ: {{ batch.created_at }}</p>
            <table>
              <thead><tr><th>المجال</th><th>عدد السجلات</th></tr></thead>
              <tbody>
              {% for s in batch.snapshots %}
                <tr><td>{{ s.domain }}</td><td>{{ s.item_count }}</td></tr>
              {% endfor %}
              </tbody>
            </table>
          </body>
        </html>
        """,
        batch=batch,
    )
    # توليد PDF: Playwright (Chromium) كافتراضي، ثم بديل Chromium CLI، ثم wkhtmltopdf/pdfkit، ثم WeasyPrint كملاذ أخير
    pdf_bytes = None
    pw_error = None
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.set_content(html, wait_until='load')
            pdf_bytes = page.pdf(format='A4', print_background=True)
            browser.close()
    except Exception as e:
        pw_error = e
        pdf_bytes = None

    # بديل: تشغيل Chromium/Edge بالرأسية من سطر الأوامر (بدون Playwright)
    if pdf_bytes is None:
        cli_error = None
        try:
            import subprocess, tempfile, shutil, pathlib
            # اكتب HTML لملف مؤقت
            with tempfile.TemporaryDirectory() as tmpdir:
                html_path = os.path.join(tmpdir, 'report.html')
                pdf_path = os.path.join(tmpdir, 'report.pdf')
                with open(html_path, 'w', encoding='utf-8') as f:
                    f.write(html)
                # مسارات محتملة لـ Chrome/Chromium/Edge
                home = os.path.expanduser('~')
                candidates = [
                    os.environ.get('CHROME_PATH'),
                    current_app.config.get('CHROME_PATH') if hasattr(current_app, 'config') else None,
                    shutil.which('chrome'),
                    shutil.which('chromium'),
                    shutil.which('msedge'),
                    r"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
                    r"C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
                    r"C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe",
                    r"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
                    os.path.join(home, '.codeium', 'windsurf', 'ws-browser', 'chromium-1187', 'chrome-win', 'chrome.exe'),
                ]
                chrome_exe = next((p for p in candidates if p and os.path.exists(p)), None)
                if not chrome_exe:
                    raise FileNotFoundError('Chromium/Chrome/Edge executable not found')
                # استخدم file:/// لفتح الملف المحلي
                file_url = pathlib.Path(html_path).as_uri()
                cmd = [
                    chrome_exe,
                    '--headless=new',
                    '--disable-gpu',
                    f'--print-to-pdf={pdf_path}',
                    file_url,
                ]
                # نفّذ مع مهلة
                subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
                # اقرأ PDF
                with open(pdf_path, 'rb') as pf:
                    pdf_bytes = pf.read()
        except Exception as e:
            cli_error = e

    if pdf_bytes is None:
        try:
            import shutil
            import pdfkit
            # ابحث عن wkhtmltopdf في PATH أو في المواقع الشائعة على Windows
            # دعم متغير البيئة أو إعداد التطبيق لتحديد المسار يدوياً
            env_path = os.environ.get('WKHTMLTOPDF_PATH')
            cfg_path = None
            try:
                cfg_path = current_app.config.get('WKHTMLTOPDF_PATH')
            except Exception:
                cfg_path = None
            # تحقق من مجلد bin المحلي داخل المشروع (نسخة portable)
            here = os.path.abspath(os.path.dirname(__file__))
            project_root = os.path.abspath(os.path.join(here, os.pardir, os.pardir))
            local_bin = os.path.join(project_root, 'bin', 'wkhtmltopdf', 'bin', 'wkhtmltopdf.exe')
            local_wkhtmltox_bin = os.path.join(project_root, 'bin', 'wkhtmltopdf', 'wkhtmltox', 'bin', 'wkhtmltopdf.exe')
            candidates = [
                env_path,
                cfg_path,
                shutil.which('wkhtmltopdf'),
                local_bin,
                local_wkhtmltox_bin,
                r"C:\\Program Files\\wkhtmltopdf\\bin\\wkhtmltopdf.exe",
                r"C:\\Program Files (x86)\\wkhtmltopdf\\bin\\wkhtmltopdf.exe",
            ]
            wkhtml_path = next((p for p in candidates if p and os.path.exists(p)), None)
            if not wkhtml_path:
                config = None
            else:
                config = pdfkit.configuration(wkhtmltopdf=wkhtml_path)
            options = {
                'encoding': 'UTF-8',
                'dpi': 96,
                'page-size': 'A4',
                'quiet': ''
            }
            pdf_bytes = pdfkit.from_string(html, False, configuration=config, options=options)
        except Exception as e2:
            # الملاذ الأخير: WeasyPrint
            try:
                from weasyprint import HTML
                pdf_bytes = HTML(string=html).write_pdf()
            except Exception as e3:
                msg = (
                    "تعذّر إنشاء ملف PDF.\n\n"
                    f"بديل Playwright خطأ: {pw_error}\n\n"
                    f"بديل Chromium CLI خطأ: {cli_error}\n\n"
                    f"بديل wkhtmltopdf/pdfkit خطأ: {e2}\n\n"
                    f"WeasyPrint خطأ: {e3}\n\n"
                    "الحلول المقترحة على Windows: \n"
                    "1) الاعتماد على Playwright: pip install playwright && python -m playwright install chromium \n"
                    "2) أو تثبيت wkhtmltopdf وإضافته إلى PATH: https://wkhtmltopdf.org/downloads.html \n"
                    "3) أو تثبيت تبعيات WeasyPrint (GTK/Pango/Cairo).\n"
                )
                return Response(msg, status=500, mimetype='text/plain; charset=utf-8')

    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f"archive_{batch_id}.pdf",
    )

# تصدير الأرشيف: Excel (XLSX)
@admin_bp.route('/admin/archive/<int:batch_id>/export/xlsx')
@admin_required
def archive_export_xlsx(batch_id: int):
    from app.models.archive import ArchiveBatch
    batch = ArchiveBatch.query.get_or_404(batch_id)
    import json
    import openpyxl
    from openpyxl.utils import get_column_letter
    wb = openpyxl.Workbook()
    # ورقة الملخص
    ws = wb.active
    ws.title = 'Summary'
    ws.append(['العام الدراسي', batch.academic_year])
    ws.append(['تاريخ الإنشاء', str(batch.created_at)])
    ws.append([])
    ws.append(['المجال', 'عدد السجلات'])
    for s in batch.snapshots:
        ws.append([s.domain, s.item_count])
    for col in range(1, 3):
        ws.column_dimensions[get_column_letter(col)].width = 28
    
    # أوراق تفصيلية لكل مجال
    for snap in batch.snapshots:
        title = (snap.domain or 'data')[:31]  # حد طول اسم الورقة في Excel
        ws2 = wb.create_sheet(title)
        # حاول قراءة JSON
        try:
            data = json.loads(snap.payload_json or '[]')
        except Exception:
            data = []
        # البيانات يفترض أن تكون قائمة عناصر (قواميس)
        rows = data if isinstance(data, list) else []
        # استنتاج رؤوس الأعمدة من مفاتيح العناصر الأولى/الاتحاد الجزئي
        headers = []
        if rows:
            # استخدم اتحاد مفاتيح أول 50 عنصرًا لتقليل الضخامة
            keys = set()
            for item in rows[:50]:
                if isinstance(item, dict):
                    keys.update(item.keys())
            headers = list(keys)
        ws2.append(headers or ['record'])
        # اكتب البيانات
        if headers:
            for item in rows:
                if not isinstance(item, dict):
                    continue
                ws2.append([str(item.get(h, '')) for h in headers])
        else:
            # في حال كانت عناصر بدائية
            for item in rows:
                ws2.append([str(item)])
        # توسيع الأعمدة قليلاً
        for c in range(1, min(len(headers) or 1, 10) + 1):
            ws2.column_dimensions[get_column_letter(c)].width = 22

    bio = io.BytesIO()
    wb.save(bio)
    bio.seek(0)
    return send_file(
        bio,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=f"archive_{batch_id}.xlsx",
    )

# تنفيذ ترقية نهاية العام (تنفيذ فعلي مع الأرشفة)
@admin_bp.route('/admin/end_of_year/execute', methods=['POST'])
@admin_required
def end_of_year_execute():
    """تنفيذ فعلي لعملية نهاية العام مع الأرشفة داخل معاملة قاعدة البيانات."""
    try:
        service = PromotionService()
        result = service.run(dry_run=False)
        if result.success:
            stats = result.stats or {}
            details = result.details or {}
            batch_id = details.get('archive_batch_id')
            # تصفير المنصرفات من النظام المالي (حذف جميع قيود المصروفات)
            try:
                from app.models.financial import Expense
                deleted_expenses = db.session.query(Expense).delete()
                db.session.commit()
            except Exception:
                deleted_expenses = 0
            # تصفير سجلات المرتبات (المضافة والمصروفة) والحوافز والدفاتر والسلفيات، وإعادة ضبط الميزانية
            deleted_employee_salaries = 0
            deleted_teacher_bonuses = 0
            deleted_worker_bonuses = 0
            deleted_salary_payments = 0
            deleted_worker_salary_payments = 0
            deleted_budget_ledger = 0
            deleted_teacher_advances = 0
            deleted_worker_advances = 0
            try:
                from app.models.employee_salary import EmployeeSalary
                deleted_employee_salaries = db.session.query(EmployeeSalary).delete()
                db.session.commit()
            except Exception:
                deleted_employee_salaries = 0
            try:
                from app.models.salary_payment import SalaryPayment
                deleted_salary_payments = db.session.query(SalaryPayment).delete()
                db.session.commit()
            except Exception:
                deleted_salary_payments = 0
            try:
                from app.models.teacher_bonus import TeacherBonus
                deleted_teacher_bonuses = db.session.query(TeacherBonus).delete()
                db.session.commit()
            except Exception:
                deleted_teacher_bonuses = 0
            try:
                from app.models.worker_finance import WorkerBonus, WorkerSalaryPayment, BudgetLedger, SchoolBudget, WorkerAdvance
                deleted_worker_bonuses = db.session.query(WorkerBonus).delete()
                db.session.commit()
                deleted_worker_salary_payments = db.session.query(WorkerSalaryPayment).delete()
                db.session.commit()
                # تصفير دفتر القيود
                deleted_budget_ledger = db.session.query(BudgetLedger).delete()
                db.session.commit()
                # تصفير السلفيات للعمال
                deleted_worker_advances = db.session.query(WorkerAdvance).delete()
                db.session.commit()
                # إعادة ضبط رصيد الميزانية إلى صفر
                budget_row = SchoolBudget.get_single()
                budget_row.available_amount = 0
                db.session.commit()
            except Exception:
                pass
            try:
                from app.models.teacher_advance import TeacherAdvance
                deleted_teacher_advances = db.session.query(TeacherAdvance).delete()
                db.session.commit()
            except Exception:
                deleted_teacher_advances = 0
            msg = (
                f"تم تنفيذ نهاية العام: ترفيع {stats.get('promoted', 0)} | "
                f"تخرج {stats.get('graduated', 0)} | "
                f"تصفير الرسوم {stats.get('fee_resets_done', 0)} | "
                f"تصفير المصروفات {deleted_expenses} | "
                f"مسح مرتبات مضافة {deleted_employee_salaries} | "
                f"مسح مرتبات مصروفة (مدرسين) {deleted_salary_payments} | "
                f"مسح مرتبات مصروفة (عمال) {deleted_worker_salary_payments} | "
                f"مسح حوافز المدرسين {deleted_teacher_bonuses} | "
                f"مسح حوافز العمال {deleted_worker_bonuses} | "
                f"مسح دفتر القيود {deleted_budget_ledger} | "
                f"مسح سلف المدرسين {deleted_teacher_advances} | "
                f"مسح سلف العمال {deleted_worker_advances} | "
                f"تصفير ميزانية المدرسة إلى 0. "
                f"معرّف دفعة الأرشيف: {batch_id}"
            )
            flash(msg, 'success')
        else:
            flash(result.message or 'تعذّر تنفيذ عملية نهاية العام.', 'danger')
    except Exception as e:
        from traceback import format_exc
        flash('تعذّر تنفيذ عملية نهاية العام: ' + str(e), 'danger')
    return redirect(url_for('admin.archive_index'))

# ===================== إدارة الحضور =====================
@admin_bp.route('/admin/attendance')
@admin_required
def attendance_page():
    try:
        from app.models.teacher import Teacher
        teachers = Teacher.query.order_by(Teacher.full_name.asc()).all()
    except Exception:
        teachers = []
    classes = Classroom.query.order_by(Classroom.name.asc()).all()
    subjects = Subject.query.order_by(Subject.name.asc()).all()
    import json
    subjects_json = json.dumps([{'id': s.id, 'name': s.name} for s in subjects])
    return render_template('admin/attendance.html', classes=classes, subjects=subjects, subjects_json=subjects_json, teachers=teachers)

@admin_bp.route('/admin/results')
@admin_required
def results_page():
    try:
        from app.models.teacher import Teacher
        teachers = Teacher.query.order_by(Teacher.full_name.asc()).all()
    except Exception:
        teachers = []
    classes = Classroom.query.order_by(Classroom.name.asc()).all()
    subjects = Subject.query.order_by(Subject.name.asc()).all()
    import json
    subjects_json = json.dumps([{'id': s.id, 'name': s.name} for s in subjects])
    classes_json = json.dumps([{'id': c.id, 'name': c.name, 'type': c.type, 'grade': c.grade} for c in classes])
    return render_template('admin/results.html', classes=classes, subjects=subjects, subjects_json=subjects_json, classes_json=classes_json, teachers=teachers)

@admin_bp.route('/admin/api/attendance')
@admin_required
def api_attendance_list():
    """إرجاع قائمة الطلاب مع حالة الحضور لليوم/المادة/الفصل المحددة."""
    from datetime import date as _date, datetime as _dt
    day_str = (request.args.get('day') or '').strip()
    classroom_id = request.args.get('classroom_id', type=int)
    subject_id = request.args.get('subject_id', type=int)
    teacher_id = request.args.get('teacher_id', type=int)
    # اليوم الافتراضي: اليوم الحالي
    try:
        day = _dt.strptime(day_str, '%Y-%m-%d').date() if day_str else _date.today()
    except Exception:
        day = _date.today()

    # جلب الطلاب حسب الفصل إن وجد
    students = []
    if classroom_id:
        students = Student.query.filter_by(classroom_id=classroom_id).order_by(Student.id.asc()).all()
    else:
        students = Student.query.order_by(Student.id.asc()).limit(200).all()

    # جلب سجلات الحضور لهذا اليوم والمادة (إن وُجدت)
    att_query = Attendance.query.filter_by(day=day)
    if subject_id:
        att_query = att_query.filter_by(subject_id=subject_id)
    if classroom_id:
        att_query = att_query.filter_by(classroom_id=classroom_id)
    if teacher_id:
        att_query = att_query.filter_by(teacher_id=teacher_id)
    att_rows = att_query.all()
    att_map = {(r.student_id, r.subject_id, r.day): r for r in att_rows}

    payload = []
    for s in students:
        key = (s.id, subject_id, day) if subject_id else None
        r = att_map.get(key) if key else None
        payload.append({
            'student_id': s.id,
            'student_name': getattr(s, 'name', f'طالب #{s.id}'),
            'status': r.status if r else None,
            'notes': r.notes if r else '',
        })
    return jsonify({
        'day': day.isoformat(),
        'classroom_id': classroom_id,
        'subject_id': subject_id,
        'teacher_id': teacher_id,
        'records': payload
    })

@admin_bp.route('/admin/api/attendance/save', methods=['POST'])
@admin_required
def api_attendance_save():
    """حفظ الحضور (إضافة أو تحديث) بناءً على قيد فريد: الطالب+المادة+اليوم."""
    from datetime import datetime as _dt
    data = request.get_json(silent=True) or {}
    day_str = (data.get('day') or '').strip()
    classroom_id = data.get('classroom_id')
    subject_id = data.get('subject_id')
    teacher_id = data.get('teacher_id')
    records = data.get('records') or []
    try:
        day = _dt.strptime(day_str, '%Y-%m-%d').date() if day_str else _dt.utcnow().date()
    except Exception:
        return jsonify({'success': False, 'message': 'تنسيق تاريخ غير صالح'}), 400
    if not subject_id or not classroom_id:
        return jsonify({'success': False, 'message': 'المادة والفصل مطلوبان'}), 400
    try:
        for rec in records:
            sid = rec.get('student_id')
            status = (rec.get('status') or '').strip() or None
            notes = (rec.get('notes') or '').strip() or None
            if not sid:
                continue
            row = Attendance.query.filter_by(student_id=sid, subject_id=subject_id, day=day).first()
            if row:
                row.status = status or row.status or 'present'
                row.notes = notes
                row.teacher_id = teacher_id or row.teacher_id
                row.classroom_id = classroom_id or row.classroom_id
            else:
                row = Attendance(
                    student_id=sid,
                    classroom_id=classroom_id,
                    subject_id=subject_id,
                    teacher_id=teacher_id or 0,
                    day=day,
                    status=status or 'present',
                    notes=notes
                )
                db.session.add(row)
        db.session.commit()
        
        # Send notification about attendance recording
        from app.services.notification_service import NotificationTriggers
        from app.models.subject import Subject
        from app.models.classroom import Classroom
        subject = Subject.query.get(subject_id)
        classroom = Classroom.query.get(classroom_id)
        subject_name = subject.name if subject else f"المادة {subject_id}"
        classroom_name = classroom.name if classroom else f"الفصل {classroom_id}"
        NotificationTriggers.attendance_recorded(subject_name, classroom_name, current_user.id)
        
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@admin_bp.route('/api/translate', methods=['POST'])
def api_translate():
    data = request.get_json()
    text = data.get('text','')
    target = data.get('target','en')
    if not text:
        return jsonify({'translated': ''})
    
    # تقسيم النص الطويل إلى أجزاء أصغر
    def split_text(text, max_length=4000):
        if len(text) <= max_length:
            return [text]
        
        # تقسيم النص على الجمل أو الفقرات
        sentences = text.replace('\n\n', '\n\n|SPLIT|').replace('. ', '. |SPLIT|').replace('! ', '! |SPLIT|').replace('? ', '? |SPLIT|')
        parts = sentences.split('|SPLIT|')
        
        chunks = []
        current_chunk = ''
        
        for part in parts:
            if len(current_chunk + part) <= max_length:
                current_chunk += part
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = part
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks
    
    def translate_chunk(chunk, target_lang):
        url = 'https://translate.googleapis.com/translate_a/single'
        params = {
            'client': 'gtx',
            'sl': 'auto',
            'tl': target_lang,
            'dt': 't',
            'q': chunk
        }
        try:
            resp = requests.get(url, params=params, timeout=10)
            if resp.status_code == 200:
                result = resp.json()
                translated = ''.join([item[0] for item in result[0] if item[0]])
                return translated
            else:
                return None
        except Exception:
            return None
    
    try:
        # تقسيم النص إلى أجزاء
        text_chunks = split_text(text)
        translated_chunks = []
        
        for chunk in text_chunks:
            if not chunk.strip():
                continue
                
            translated_chunk = translate_chunk(chunk, target)
            if translated_chunk:
                translated_chunks.append(translated_chunk)
            else:
                # في حالة فشل ترجمة جزء معين، نحاول مرة أخرى بجزء أصغر
                if len(chunk) > 1000:
                    smaller_chunks = split_text(chunk, 1000)
                    for small_chunk in smaller_chunks:
                        small_translated = translate_chunk(small_chunk, target)
                        if small_translated:
                            translated_chunks.append(small_translated)
                        else:
                            translated_chunks.append('[خطأ في ترجمة هذا الجزء]')
                else:
                    translated_chunks.append('[خطأ في ترجمة هذا الجزء]')
        
        final_translation = ' '.join(translated_chunks)
        return jsonify({'translated': final_translation})
        
    except Exception as e:
        return jsonify({'translated': 'حدث خطأ في الترجمة. يرجى المحاولة مرة أخرى.', 'error': str(e)})

@admin_bp.route('/api/detect-language', methods=['POST'])
def api_detect_language():
    data = request.get_json()
    text = data.get('text', '')
    if not text:
        return jsonify({'language': 'unknown'})
    
    url = 'https://translate.googleapis.com/translate_a/single'
    params = {
        'client': 'gtx',
        'sl': 'auto',
        'tl': 'en',
        'dt': 't',
        'q': text[:100]  # أول 100 حرف فقط لاكتشاف اللغة
    }
    try:
        resp = requests.get(url, params=params, timeout=3)
        if resp.status_code == 200:
            result = resp.json()
            # اللغة المكتشفة تكون في result[2]
            if len(result) > 2 and result[2]:
                detected_lang = result[2]
                return jsonify({'language': detected_lang})
            else:
                return jsonify({'language': 'unknown'})
        else:
            return jsonify({'language': 'unknown'})
    except Exception as e:
        return jsonify({'language': 'unknown'})

# ===================== رسائل الإدارة =====================
@admin_bp.route('/admin/messages')
@admin_required
def messages_inbox():
    """صندوق الوارد للمدير مع فلاتر (الكل/غير مقروء/مقروء) وتجميع حسب المُرسل"""
    from app.models.message import Message
    from app.models.user import User
    status = request.args.get('status', 'all')  # all | unread | read
    base_q = Message.query.filter_by(to_role='admin').order_by(Message.created_at.desc())
    if status == 'unread':
        base_q = base_q.filter_by(is_read=False)
    elif status == 'read':
        base_q = base_q.filter_by(is_read=True)

    msgs = base_q.all()
    # تجميع حسب المُرسل (المدرس)
    threads = {}
    for m in msgs:
        sender_id = m.sender_user_id
        th = threads.setdefault(sender_id, {
            'teacher_user': None,
            'last_message': None,
            'unread_count': 0,
            'total': 0,
        })
        if th['last_message'] is None:
            th['last_message'] = m
        if not m.is_read:
            th['unread_count'] += 1
        th['total'] += 1
    # جلب بيانات المستخدمين + حقن الاسم الكامل من جدول المدرسين (إن وُجد)
    user_ids = list(threads.keys())
    users = User.query.filter(User.id.in_(user_ids)).all() if user_ids else []
    user_map = {u.id: u for u in users}

    # ربط المستخدم بالمدرس عبر البريد الإلكتروني لاستخراج الاسم الكامل
    try:
        from app.models.teacher import Teacher
        # اجلب كل المعلمين ذوي بريد مطابق لأي مستخدم في القائمة
        emails = [u.email for u in users if getattr(u, 'email', None)]
        teachers = Teacher.query.filter(Teacher.email.in_(emails)).all() if emails else []
        teacher_by_email = {t.email: t for t in teachers if getattr(t, 'email', None)}
        # احقن full_name مؤقتًا داخل كائن User ليتاح في Jinja
        for u in users:
            t = teacher_by_email.get(getattr(u, 'email', None))
            if t and getattr(t, 'full_name', None):
                setattr(u, 'full_name', t.full_name)
    except Exception:
        # في حال أي خلل، نستمر بدون حقن
        pass

    for uid, th in threads.items():
        th['teacher_user'] = user_map.get(uid)

    # تحويل إلى قائمة مرتبة حسب آخر رسالة
    thread_list = sorted(threads.values(), key=lambda t: t['last_message'].created_at if t['last_message'] else datetime.min, reverse=True)
    return render_template('admin/messages/index.html', threads=thread_list, status=status)


@admin_bp.route('/admin/messages/<int:teacher_user_id>', methods=['GET', 'POST'])
@admin_required
def messages_thread(teacher_user_id):
    """عرض محادثة المدير مع مدرس محدد + الرد من الإدارة"""
    from app.models.message import Message
    from app.models.user import User
    from werkzeug.utils import secure_filename
    import os

    teacher_user = User.query.get_or_404(teacher_user_id)
    teacher_id = None
    # احصل على الاسم الكامل من جدول المدرسين عند الإمكان
    try:
        from app.models.teacher import Teacher
        t = Teacher.query.filter_by(email=teacher_user.email).first()
        if t:
            if getattr(t, 'full_name', None):
                setattr(teacher_user, 'full_name', t.full_name)
            teacher_id = t.id
    except Exception:
        pass

    if request.method == 'POST':
        body = (request.form.get('body') or '').strip()
        if not body:
            flash('يرجى كتابة محتوى الرد', 'danger')
            return redirect(url_for('admin.messages_thread', teacher_user_id=teacher_user_id))

        # مرفق اختياري (نفس نهج صفحة المدرس)
        attach_marker = ''
        file = request.files.get('attachment')
        if file and file.filename:
            filename = secure_filename(file.filename)
            ext = (os.path.splitext(filename)[1] or '').lower()
            allowed = {'.png', '.jpg', '.jpeg', '.gif', '.pdf'}
            if ext not in allowed:
                flash('نوع الملف غير مدعوم. المسموح: صور أو PDF', 'danger')
                return redirect(url_for('admin.messages_thread', teacher_user_id=teacher_user_id))
            static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')
            upload_dir = os.path.join(static_dir, 'uploads', 'messages')
            os.makedirs(upload_dir, exist_ok=True)
            ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
            safe_name = f"{ts}_{filename}"
            save_path = os.path.join(upload_dir, safe_name)
            file.save(save_path)
            attachment_url = url_for('static', filename=f'uploads/messages/{safe_name}')
            attach_marker = f"\nATTACHMENT: {attachment_url}\n"

        auto_subject = (body[:60] + '…') if len(body) > 60 else (body or 'بدون عنوان')
        msg = Message(
            sender_user_id=current_user.id,
            recipient_user_id=teacher_user.id,
            to_role='teacher',
            subject=auto_subject,
            body=body + attach_marker,
            is_read=False
        )
        db.session.add(msg)
        db.session.commit()
        
        # Send notification about admin reply (notify the teacher's user id)
        from app.services.notification_service import NotificationTriggers
        NotificationTriggers.admin_replied(teacher_user_id, current_user.id)
        
        flash('تم إرسال الرد للمدرس', 'success')
        return redirect(url_for('admin.messages_thread', teacher_user_id=teacher_user_id))

    # جلب المحادثة: رسائل المدرس إلى الإدارة + ردود الإدارة إلى المدرس
    convo = Message.query.filter(
        (
            (Message.sender_user_id == teacher_user_id) & (Message.to_role == 'admin')
        ) |
        (
            (Message.sender_user_id == current_user.id) & (Message.recipient_user_id == teacher_user_id) & (Message.to_role == 'teacher')
        )
    ).order_by(Message.created_at.asc()).all()

    # تعليم رسائل المدرس غير المقروءة كمقروءة عند فتح المحادثة
    updated = False
    for m in convo:
        if m.sender_user_id == teacher_user_id and m.to_role == 'admin' and not m.is_read:
            m.is_read = True
            m.read_at = datetime.utcnow()
            updated = True
    if updated:
        db.session.commit()

    return render_template('admin/messages/thread.html', teacher_user=teacher_user, messages=convo, teacher_id=teacher_id)

@admin_bp.route('/admin/api/teachers')
@admin_required
def api_teachers():
    """واجهة API تعيد جميع المدرّسين الذين لديهم حسابات دخول (role=teacher, is_active=True).

    الربط يتم عبر مطابقة البريد الإلكتروني بين Teacher.email و User.email.
    """
    try:
        from app.models.teacher import Teacher
        from app.models.user import User
        # جلب جميع المستخدمين من نوع teacher وفعّالين
        users_q = User.query.filter_by(role='teacher', is_active=True).all()
        user_by_email = {u.email: u for u in users_q if getattr(u, 'email', None)}
        emails = list(user_by_email.keys())
        # جلب المعلّمين الذين بريدهم ضمن قائمة المستخدمين
        teachers = Teacher.query.filter(Teacher.email.in_(emails)).order_by(Teacher.full_name.asc()).all() if emails else []
        data = []
        for t in teachers:
            u = user_by_email.get(getattr(t, 'email', None))
            if not u:
                continue  # نتجاهل أي معلّم بلا حساب دخول مطابق
            data.append({
                'teacher_id': t.id,
                'teacher_name': t.full_name,
                'email': t.email,
                'teacher_user_id': u.id,
            })
        return jsonify({'teachers': data})
    except Exception as e:
        return jsonify({'teachers': [], 'error': str(e)}), 200

@admin_bp.route('/admin/api/messages/threads')
@admin_required
def api_messages_threads():
    """واجهة API تعيد قائمة المحادثات (للوارد) لتحديث فوري عبر استطلاع."""
    from app.models.message import Message
    from app.models.user import User
    status = request.args.get('status', 'all')  # all | unread | read
    base_q = Message.query.filter_by(to_role='admin').order_by(Message.created_at.desc())
    if status == 'unread':
        base_q = base_q.filter_by(is_read=False)
    elif status == 'read':
        base_q = base_q.filter_by(is_read=True)

    msgs = base_q.all()
    threads = {}
    for m in msgs:
        sender_id = m.sender_user_id
        th = threads.setdefault(sender_id, {
            'teacher_user': None,
            'last_message': None,
            'unread_count': 0,
            'total': 0,
        })
        if th['last_message'] is None:
            th['last_message'] = m
        if not m.is_read:
            th['unread_count'] += 1
        th['total'] += 1
    user_ids = list(threads.keys())
    users = User.query.filter(User.id.in_(user_ids)).all() if user_ids else []
    user_map = {u.id: u for u in users}

    # حقن الاسم الكامل من جدول المدرسين عبر مطابقة البريد الإلكتروني
    teacher_fullname_by_email = {}
    try:
        from app.models.teacher import Teacher
        emails = [u.email for u in users if getattr(u, 'email', None)]
        if emails:
            teachers = Teacher.query.filter(Teacher.email.in_(emails)).all()
            teacher_fullname_by_email = {t.email: t.full_name for t in teachers if getattr(t, 'email', None) and getattr(t, 'full_name', None)}
    except Exception:
        teacher_fullname_by_email = {}

    payload = []
    for uid, th in threads.items():
        u = user_map.get(uid)
        if not u:
            continue
        last_body = (th['last_message'].body or '') if th['last_message'] else ''
        # إزالة وسم المرفقات من المعاينة
        last_preview = last_body.replace('ATTACHMENT: ', '')[:90]
        # تحديد اسم المدرس ليكون الاسم الكامل إن توفر وإلا اسم المستخدم
        teacher_name = teacher_fullname_by_email.get(getattr(u, 'email', None)) or getattr(u, 'full_name', None) or getattr(u, 'username', f"مدرس #{u.id}")
        payload.append({
            'teacher_user_id': u.id,
            'teacher_name': teacher_name,
            'unread_count': th['unread_count'],
            'last_message_at': th['last_message'].created_at.isoformat() if th['last_message'] else None,
            'last_preview': last_preview,
        })
    # ترتيب تنازلي حسب آخر رسالة
    payload.sort(key=lambda x: x['last_message_at'] or '', reverse=True)
    return jsonify({'threads': payload})

@admin_bp.route('/admin/api/messages/thread/<int:teacher_user_id>')
@admin_required
def api_messages_thread(teacher_user_id):
    """واجهة API تعيد رسائل المحادثة لمدرس محدد، مع دعم since ISO للرسائل الجديدة فقط."""
    from app.models.message import Message
    from app.models.user import User
    from datetime import datetime
    since = request.args.get('since')
    try:
        since_dt = datetime.fromisoformat(since) if since else None
    except Exception:
        since_dt = None

    # تحقق من وجود المدرس
    u = User.query.get_or_404(teacher_user_id)

    q = Message.query.filter(
        (
            (Message.sender_user_id == teacher_user_id) & (Message.to_role == 'admin')
        ) |
        (
            (Message.sender_user_id == current_user.id) & (Message.recipient_user_id == teacher_user_id) & (Message.to_role == 'teacher')
        )
    )
    if since_dt is not None:
        q = q.filter(Message.created_at > since_dt)
    q = q.order_by(Message.created_at.asc())
    rows = q.all()

    def serialize(m):
        body = m.body or ''
        # تقسيم لاستخراج روابط المرفقات
        attachments = []
        clean_lines = []
        for ln in body.split('\n'):
            if ln.startswith('ATTACHMENT: '):
                url = ln.replace('ATTACHMENT: ', '').strip()
                if url:
                    attachments.append(url)
            else:
                clean_lines.append(ln)
        clean_body = '\n'.join(clean_lines)
        return {
            'id': m.id,
            'mine': m.sender_user_id == current_user.id,
            'created_at': m.created_at.isoformat(),
            'is_read': bool(m.is_read),
            'body': clean_body,
            'attachments': attachments,
        }

    data = [serialize(m) for m in rows]
    latest = data[-1]['created_at'] if data else since
    return jsonify({'messages': data, 'latest': latest})

@admin_bp.route('/admin/api/messages/thread/<int:teacher_user_id>/delete', methods=['POST'])
@admin_required
def api_delete_thread(teacher_user_id: int):
    """حذف كامل المحادثة بين المدير وهذا المستخدم (المدرس).
    نحذف الرسائل:
      - المرسلة من المدرس إلى الإدارة (to_role='admin')
      - المرسلة من المدير إلى المدرس (to_role='teacher' مع recipient_user_id مطابق)
    """
    try:
        from app.models.message import Message
        # احذف رسائل المدرس المرسلة للإدارة
        q1 = Message.query.filter(
            (Message.sender_user_id == teacher_user_id) & (Message.to_role == 'admin')
        )
        # احذف رسائل الإدارة المرسلة لهذا المدرس
        q2 = Message.query.filter(
            (Message.sender_user_id == current_user.id) & (Message.recipient_user_id == teacher_user_id) & (Message.to_role == 'teacher')
        )
        deleted_count = 0
        for m in q1.all():
            db.session.delete(m)
            deleted_count += 1
        for m in q2.all():
            db.session.delete(m)
            deleted_count += 1
        db.session.commit()
        return jsonify({'success': True, 'deleted': deleted_count})
    except Exception as e:
        try:
            db.session.rollback()
        except Exception:
            pass
        return jsonify({'success': False, 'error': str(e)}), 500

# ===================== إشعارات الأدمن =====================
@admin_bp.route('/admin/api/notifications/unread_count')
@admin_required
def api_admin_notifications_unread_count():
    try:
        c = db.session.query(db.func.count(AdminNotification.id)) \
            .filter_by(recipient_user_id=current_user.id, is_read=False).scalar() or 0
        return jsonify({'unread': int(c)})
    except Exception as e:
        return jsonify({'unread': 0, 'error': str(e)})

@admin_bp.route('/admin/api/notifications/list')
@admin_required
def api_admin_notifications_list():
    try:
        limit = request.args.get('limit', default=10, type=int)
        rows = AdminNotification.query \
            .filter_by(recipient_user_id=current_user.id) \
            .order_by(AdminNotification.created_at.desc()) \
            .limit(limit).all()
        return jsonify({'notifications': [r.to_dict() for r in rows]})
    except Exception as e:
        return jsonify({'notifications': [], 'error': str(e)})

@admin_bp.route('/admin/api/notifications/mark_read/<int:nid>', methods=['POST'])
@admin_required
def api_admin_notifications_mark_read(nid: int):
    try:
        n = AdminNotification.query.get_or_404(nid)
        if n.recipient_user_id != current_user.id:
            return jsonify({'success': False, 'message': 'صلاحية غير كافية'}), 403
        if not n.is_read:
            n.is_read = True
            n.read_at = datetime.utcnow() if hasattr(n, 'read_at') else None
            db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@admin_bp.route('/admin/api/notifications/mark_all_read', methods=['POST'])
@admin_required
def api_admin_notifications_mark_all_read():
    """تحديد كل إشعارات المدير الحالية كمقروءة."""
    try:
        # نحدّث كل سجلات هذا المدير غير المقروءة
        updated = AdminNotification.query \
            .filter_by(recipient_user_id=current_user.id, is_read=False) \
            .update({
                'is_read': True,
                'read_at': datetime.utcnow() if hasattr(AdminNotification, 'read_at') else None
            }, synchronize_session=False)
        db.session.commit()
        return jsonify({'success': True, 'updated': int(updated or 0)})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('يجب تسجيل الدخول كمدير للوصول لهذه الصفحة', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/admin/subjects')
@admin_required
def subjects_list():
    from app.models import Subject, Classroom
    # جلب الفلاتر
    search = request.args.get('q', '').strip()
    filter_type = request.args.get('type', 'name')
    filter_class = request.args.get('class', '')
    filter_teacher = request.args.get('teacher', '')
    # جلب المواد
    query = Subject.query
    if search:
        if filter_type == 'name':
            query = query.filter(Subject.name.ilike(f'%{search}%'))
        elif filter_type == 'id':
            if search.isdigit():
                query = query.filter(Subject.id == int(search))
        elif filter_type == 'teacher':
            # لاحقاً: البحث باسم المدرس
            pass
    subjects = query.all()
    data = []
    for subject in subjects:
        # تصفية حسب الفصل
        if filter_class:
            if not any(str(c.id) == filter_class for c in subject.classrooms):
                continue
        # تصفية حسب المدرس لاحقاً
        if filter_teacher:
            continue
        data.append({
            'id': subject.id,
            'name': subject.name,
            'class_count': len(subject.classrooms),
            'teacher_names': ', '.join([teacher.full_name for teacher in subject.teachers]) if subject.teachers else '-',
        })
    classes = Classroom.query.all()
    return render_template('admin/subjects.html', subjects=data, classes=classes, teachers=[])

@admin_bp.route('/admin/subject/<int:subject_id>')
@admin_required
def subject_detail(subject_id):
    from app.models import Subject
    subject = Subject.query.get_or_404(subject_id)
    data = {
        'id': subject.id,
        'name': subject.name,
        'class_count': len(subject.classrooms)
    }
    classrooms = subject.classrooms  # قائمة الفصول المرتبطة
    teachers = subject.teachers  # المدرسون المرتبطون فعليًا
    return render_template('admin/subject_detail.html', subject=data, classrooms=classrooms, teachers=teachers)

@admin_bp.route('/admin/subject/<int:subject_id>/delete', methods=['DELETE'])
@admin_required
def subject_delete(subject_id):
    from app.models import Subject
    subject = Subject.query.get_or_404(subject_id)
    db.session.delete(subject)
    db.session.commit()
    return jsonify({'success': True})

@admin_bp.route('/admin/subject/<int:subject_id>/edit', methods=['GET'], endpoint='edit_subject')
@admin_required
def edit_subject(subject_id):
    from app.models import Subject, Classroom, Teacher
    subject = Subject.query.get_or_404(subject_id)
    classrooms = Classroom.query.all()
    teachers = Teacher.query.all()
    selected_teacher_ids = [t.id for t in getattr(subject, 'teachers', [])]
    selected_class_ids = [c.id for c in getattr(subject, 'classrooms', [])]
    return render_template(
        'admin/subject_edit.html',
        subject=subject,
        classrooms=classrooms,
        teachers=teachers,
        selected_teacher_ids=selected_teacher_ids,
        selected_class_ids=selected_class_ids
    )

@admin_bp.route('/admin/subject/<int:subject_id>/edit', methods=['POST'], endpoint='update_subject')
@admin_required
def update_subject(subject_id):
    from app.models import Subject, Teacher, Classroom
    subject = Subject.query.get_or_404(subject_id)
    # Update basic fields
    subject.name = request.form.get('name', subject.name).strip() or subject.name
    # Update teachers if provided
    teacher_ids = request.form.getlist('teacher_ids')
    if teacher_ids:
        # Normalize unique ints
        tids = list(dict.fromkeys([int(tid) for tid in teacher_ids if str(tid).strip()]))
        teachers = Teacher.query.filter(Teacher.id.in_(tids)).all()
        # Replace association (support set-like or list-like collections)
        if hasattr(subject.teachers, 'update') and hasattr(subject.teachers, 'clear'):
            subject.teachers.clear()
            subject.teachers.update(teachers)
        else:
            subject.teachers = teachers
    # Update classrooms if provided (hidden comma-separated field)
    classroom_ids_str = request.form.get('classrooms', '').strip()
    if classroom_ids_str:
        cids = [cid for cid in classroom_ids_str.split(',') if cid.strip()]
        cids = list(dict.fromkeys([int(cid) for cid in cids]))
        classes = Classroom.query.filter(Classroom.id.in_(cids)).all()
        # Replace association (support set-like or list-like collections)
        if hasattr(subject.classrooms, 'update') and hasattr(subject.classrooms, 'clear'):
            subject.classrooms.clear()
            subject.classrooms.update(classes)
        else:
            subject.classrooms = classes
    db.session.commit()
    return redirect(url_for('admin.subjects_list'))

@admin_bp.route('/admin/subjects/<int:subject_id>/delete', methods=['POST', 'DELETE'])
@admin_required
def subject_delete_compat(subject_id):
    """Compatibility delete route to match template's plural path and POST method.
    Returns JSON for AJAX calls, redirects for normal POSTs.
    """
    from app.models import Subject
    subject = Subject.query.get_or_404(subject_id)
    db.session.delete(subject)
    db.session.commit()
    # If it's a normal POST (not AJAX), redirect back to list
    if request.method == 'POST' and request.headers.get('X-Requested-With') != 'XMLHttpRequest':
        return redirect(url_for('admin.subjects_list'))
    return jsonify({'success': True})

@admin_bp.route('/admin/subjects/add', methods=['GET', 'POST'])
@admin_required
def subject_add():
    from app.models import Teacher, Subject, Branch
    classrooms = Classroom.query.all()
    teachers = Teacher.query.all()
    
    # إعداد بيانات الفلترة
    filter_data = {
        'types': list(set([c.type for c in classrooms if c.type])),
        'grades': list(set([c.grade for c in classrooms if c.grade])),
        'branches': Branch.query.all()
    }
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        classroom_ids = request.form.get('classrooms', '')
        classroom_ids = [cid for cid in classroom_ids.split(',') if cid.strip()]
        # إزالة التكرارات مع الحفاظ على الترتيب
        classroom_ids = list(dict.fromkeys(classroom_ids))
        teacher_ids = request.form.getlist('teacher_ids')  # قائمة المدرسين المختارين
        teacher_ids = list(dict.fromkeys([tid for tid in teacher_ids if str(tid).strip()]))
        if not name or not classroom_ids or not teacher_ids:
            flash('يرجى إدخال اسم المادة واختيار فصل واحد على الأقل واختيار مدرس واحد على الأقل', 'danger')
            return render_template('admin/subject_add.html', classrooms=classrooms, teachers=teachers, filter_data=filter_data)
        # إن كانت المادة موجودة بنفس الاسم نعيد استخدامها لتفادي التكرار
        subject = Subject.query.filter(Subject.name == name).first()
        created_new = False
        if not subject:
            subject = Subject(name=name)
            created_new = True
            db.session.add(subject)
        # تأكيد توفر معرّف للمادة الجديدة قبل استخدامه في استعلامات جدول الربط
        if created_new:
            db.session.flush()
        # ربط المدرسين بالمادة (بدون تكرار)
        for teacher_id in teacher_ids:
            teacher = Teacher.query.get(int(teacher_id))
            if teacher:
                # استخدام مجموعة يمنع التكرار تلقائيًا
                subject.teachers.add(teacher)
        # ربط الفصول بالمادة (بدون تكرار) مع فحص مباشر لجدول الربط
        from app.models.classroom_subjects import classroom_subjects
        # حوّل المعرفات إلى أعداد صحيحة وثبّت الترتيب مع إزالة التكرار
        classroom_ids = list(dict.fromkeys([int(cid) for cid in classroom_ids]))
        for class_id in classroom_ids:
            classroom = Classroom.query.get(class_id)
            if not classroom:
                continue
            # استعلام وجود مباشر على جدول الربط لتفادي أي إدراج مكرر
            exists = None
            if subject.id is not None:
                exists = db.session.query(classroom_subjects.c.classroom_id) \
                    .filter(
                        classroom_subjects.c.classroom_id == class_id,
                        classroom_subjects.c.subject_id == subject.id
                    ).first()
            if exists:
                continue
            # استخدام مجموعة يمنع التكرار تلقائيًا
            subject.classrooms.add(classroom)
        # حفظ مع التعامل مع أخطاء التكرار في جدول الربط
        try:
            db.session.commit()
        except Exception as e:
            from sqlalchemy.exc import IntegrityError
            db.session.rollback()
            if isinstance(e, IntegrityError):
                flash('هذه المادة مرتبطة بالفعل ببعض الفصول المحددة. لم يتم تكرار الربط المسبق.', 'warning')
            else:
                flash('حدث خطأ أثناء حفظ المادة. يرجى المحاولة مرة أخرى.', 'danger')
                return render_template('admin/subject_add.html', classrooms=classrooms, teachers=teachers, filter_data=filter_data)
        # تحديث عدد المواد لكل فصل تمت إضافة المادة له
        for class_id in classroom_ids:
            classroom = Classroom.query.get(int(class_id))
            if classroom:
                classroom.subjects_count = len(classroom.subjects)
        db.session.commit()
        # إنشاء إشعارات فورية للمدرسين المعينين بهذه المادة والفصول
        try:
            from app.models import User, TeacherNotification
            from app.models.admin_notification import AdminNotification
            # تجهيز خريطة الفصول لأسماء مقروءة
            selected_classes = [Classroom.query.get(int(cid)) for cid in classroom_ids]
            selected_classes = [c for c in selected_classes if c]
            class_names = [c.name for c in selected_classes]
            # رابط لواجهة المدرس لعرض الفصول/المواد
            notif_url = url_for('teacher_portal.classes')
            for teacher_id in teacher_ids:
                teacher = Teacher.query.get(int(teacher_id))
                if not teacher:
                    continue
                # إيجاد المستخدم المرتبط بالمدرس عبر البريد
                user = User.query.filter_by(email=teacher.email, role='teacher').first()
                if not user:
                    # سجل إشعارًا إداريًا لإبلاغ المدير بعدم وجود مستخدم للمدرّس
                    admin_title = f"تعذّر إرسال إشعار للمدرّس {teacher.full_name} (لا يوجد مستخدم Teacher مطابق)"
                    admin_body = f"المدرّس '{teacher.full_name}' بريدُه '{teacher.email or '-'}' ولا يوجد User بدور teacher مطابق. يرجى إنشاء حساب مستخدم لهذا المدرّس."
                    admin_url = url_for('admin.subject_detail', subject_id=subject.id)
                    db.session.add(AdminNotification(
                        recipient_user_id=current_user.id,
                        title=admin_title,
                        body=admin_body,
                        url=admin_url
                    ))
                    continue
                # إرسال إشعار لكل فصل محدد لزيادة الوضوح
                for c in selected_classes:
                    title = f"تم تعيينك لمادة {subject.name} في فصل {c.name}"
                    body = f"تم تعيينك لتدريس مادة {subject.name} في الفصل {c.name}. يمكنك عرض تفاصيل فصولك وموادك من صفحة الفصول."
                    n = TeacherNotification(
                        recipient_user_id=user.id,
                        title=title,
                        body=body,
                        url=notif_url
                    )
                    db.session.add(n)
            db.session.commit()
        except Exception as e:
            # لا نفشل العملية الأساسية إذا تعثّر إنشاء الإشعارات؛ نرجع بدون رفع الاستثناء
            db.session.rollback()
        # تجهيز أسماء الفصول لعرضها في الرسالة
        classroom_names = [Classroom.query.get(int(cid)).name for cid in classroom_ids if Classroom.query.get(int(cid))]
        return render_template('admin/subject_add.html', classrooms=classrooms, teachers=teachers, filter_data=filter_data, success_subject=name, success_classrooms=classroom_names)
    return render_template('admin/subject_add.html', classrooms=classrooms, teachers=teachers, filter_data=filter_data)

@admin_bp.route('/admin/subjects/filter-classrooms', methods=['POST'])
@admin_required
def filter_classrooms():
    """API endpoint للفلترة الفورية للفصول"""
    from app.models import Branch
    
    data = request.get_json()
    type_filter = data.get('type', '')
    grade_filter = data.get('grade', '')
    branch_filter = data.get('branch_id', '')
    search_filter = data.get('search', '').lower()
    
    # بناء الاستعلام
    query = Classroom.query
    
    if type_filter:
        query = query.filter(Classroom.type == type_filter)
    
    if grade_filter:
        query = query.filter(Classroom.grade == grade_filter)
    
    if branch_filter:
        query = query.filter(Classroom.branch_id == int(branch_filter))
    
    classrooms = query.all()
    
    # تطبيق فلتر البحث النصي
    if search_filter:
        classrooms = [c for c in classrooms if search_filter in c.name.lower() or search_filter in c.grade.lower()]
    
    # تحويل النتائج إلى JSON
    result = []
    for classroom in classrooms:
        result.append({
            'id': classroom.id,
            'name': classroom.name,
            'grade': classroom.grade,
            'type': classroom.type,
            'branch_name': classroom.branch.name if classroom.branch else 'غير محدد',
            'student_count': classroom.student_count,
            'max_students': classroom.max_students
        })
    
    return jsonify({
        'classrooms': result,
        'total': len(result)
    })

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('يجب تسجيل الدخول كمدير للوصول لهذه الصفحة', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/admin/dashboard')
@login_required
def dashboard():
    """لوحة تحكم المدير"""
    if current_user.role != 'admin':
        flash('غير مصرح لك بالوصول للوحة الإدارية', 'error')
        return redirect(url_for('auth.login'))
    
    # حساب الإحصائيات
    from app.models.teacher import Teacher
    
    total_teachers = Teacher.query.count()
    total_students = Student.query.count()
    
    # حساب الإشعارات غير المقروءة للمدير
    unread_notifications_count = AdminNotification.query.filter_by(
        recipient_user_id=current_user.id,
        is_read=False
    ).count()
    
    stats = {
        'attendance_today': 92,
        'attendance_percentage': 96,
        'total_students': total_students,
        'total_teachers': total_teachers,
        'absent_today': 13
    }
    return render_template('admin/dashboard.html', stats=stats, unread_notifications_count=unread_notifications_count)

# API endpoints للإشعارات
@admin_bp.route('/admin/api/notifications')
@login_required
@admin_required
def api_get_notifications():
    """الحصول على إشعارات المدير"""
    notifications = AdminNotification.query.filter_by(
        recipient_user_id=current_user.id
    ).order_by(AdminNotification.created_at.desc()).limit(20).all()
    
    return jsonify({
        'success': True,
        'notifications': [notif.to_dict() for notif in notifications]
    })

@admin_bp.route('/admin/api/notifications/count')
@login_required
@admin_required
def api_notifications_count():
    """عدد الإشعارات غير المقروءة"""
    count = AdminNotification.query.filter_by(
        recipient_user_id=current_user.id,
        is_read=False
    ).count()
    
    return jsonify({'count': count})


@admin_bp.route('/admin/api/notifications/mark-all-read', methods=['POST'])
@login_required
@admin_required
def api_mark_all_notifications_read():
    """تحديد جميع الإشعارات كمقروءة"""
    AdminNotification.query.filter_by(
        recipient_user_id=current_user.id,
        is_read=False
    ).update({'is_read': True})
    
    db.session.commit()
    
    return jsonify({'success': True})

@admin_bp.route('/admin/student/add', methods=['GET', 'POST'])
@admin_required
def student_add():
    from app.models import Student, Classroom
    from app.services.notification_service import NotificationTriggers
    from app import db
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        age = request.form.get('age') or None
        address = request.form.get('address', '').strip()
        guardian_phone = request.form.get('guardian_phone', '').strip()
        classroom_id = request.form.get('classroom_id') or request.form.get('classroom') or None
        # Default registration method is always 'in_person' for new students
        registration_method = 'in_person'
        # معالجة صورة الطالب (اختياري) - ضغط وتخزين في قاعدة البيانات
        photo_blob = None
        photo_mime = None
        file = request.files.get('photo')
        if file and getattr(file, 'filename', ''):
            filename = secure_filename(file.filename)
            ext = (os.path.splitext(filename)[1] or '').lower()
            allowed = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
            if ext not in allowed:
                flash('نوع الصورة غير مدعوم. المسموح: PNG, JPG, JPEG, GIF, WEBP', 'danger')
                return redirect(url_for('admin.student_add'))
            try:
                img = Image.open(file.stream)
                img = img.convert('RGB')
                max_size = (720, 720)
                try:
                    resample = Image.Resampling.LANCZOS
                except Exception:
                    resample = Image.LANCZOS
                img.thumbnail(max_size, resample)
                buf = io.BytesIO()
                img.save(buf, format='WEBP', quality=85, method=6)
                photo_blob = buf.getvalue()
                photo_mime = 'image/webp'
            except Exception:
                flash('تعذّر معالجة الصورة. يرجى اختيار ملف صورة صالح', 'danger')
                return redirect(url_for('admin.student_add'))
        
        if not name:
            flash('اسم الطالب مطلوب', 'danger')
            return redirect(url_for('admin.student_add'))
        
        try:
            age = int(age) if age else None
        except ValueError:
            flash('العمر يجب أن يكون رقماً', 'danger')
            return redirect(url_for('admin.student_add'))
        
        try:
            classroom_id = int(classroom_id) if classroom_id else None
        except ValueError:
            flash('الفصل المختار غير صحيح', 'danger')
            return redirect(url_for('admin.student_add'))
        
        # تعيين رسوم الفصل للطالب (مضاعفة في 1000)
        classroom = Classroom.query.get(classroom_id) if classroom_id else None
        class_fee_multiplied = (classroom.fee * 1000) if classroom and classroom.fee else 0
        
        student = Student(
            name=name,
            age=age,
            address=address,
            guardian_phone=guardian_phone,
            classroom_id=classroom_id,
            class_fee=class_fee_multiplied,  # حفظ الرسوم مضاعفة في 1000
            remaining_fee=class_fee_multiplied,  # المبلغ المتبقي = الرسوم كاملة في البداية
            fees_amount=0,  # لم يدفع شيء بعد
            paid_percent=0,  # 0% مدفوع
            fees_paid=False,  # لم يسدد بعد
            photo=None,
            photo_blob=photo_blob,
            photo_mime=photo_mime,
            registration_method=registration_method
        )
        
        db.session.add(student)
        db.session.commit()
        
        # Send notification about new student
        classroom = Classroom.query.get(classroom_id) if classroom_id else None
        classroom_name = classroom.name if classroom else 'غير محدد'
        NotificationTriggers.student_added(name, classroom_name, current_user.id)
        
        flash('تم إضافة الطالب بنجاح', 'success')
        return redirect(url_for('admin.students'))
    
    # GET request - show form
    from app.models import Classroom, Branch
    classes = Classroom.query.all()
    branches = Branch.query.order_by(Branch.name.asc()).all()
    print(f"DEBUG: Found {len(classes)} classrooms")
    for c in classes[:3]:
        print(f"DEBUG: Classroom {c.id}: {c.name}")
    return render_template('admin/student_add.html', classes=classes, branches=branches)

@admin_bp.route('/admin/maps')
@admin_required
def maps():
    return render_template('admin/maps.html')

from datetime import datetime

# قائمة الفصول الدراسية المؤقتة (تستخدم كذاكرة مؤقتة)
classes = [
    {'id': 1, 'name': 'الفصل الأول', 'student_count': 25, 'grade': 'الأول', 'fee': 2000, 'subject_count': 6, 'teacher_count': 4, 'type': 'ابتدائي', 'created_at': '2025-07-17'},
    {'id': 2, 'name': 'الفصل الثاني', 'student_count': 23, 'grade': 'الثاني', 'fee': 2100, 'subject_count': 7, 'teacher_count': 5, 'type': 'ابتدائي', 'created_at': '2025-07-17'},
    {'id': 3, 'name': 'الفصل الثالث', 'student_count': 20, 'grade': 'الثالث', 'fee': 2200, 'subject_count': 8, 'teacher_count': 5, 'type': 'ابتدائي', 'created_at': '2025-07-17'},
]

@admin_bp.route('/admin/classes')
@admin_required
def classes_list():
    from app.models import Classroom, Branch
    # فلاتر من الطلب
    q = (request.args.get('q') or '').strip()
    sel_type = (request.args.get('type') or '').strip()
    sel_grade = (request.args.get('grade') or '').strip()
    sel_branch = (request.args.get('branch_id') or '').strip()

    # استعلام أساسي مع فلاتر اختيارية
    query = Classroom.query
    if sel_type:
        query = query.filter(Classroom.type == sel_type)
    if sel_grade:
        query = query.filter(Classroom.grade == sel_grade)
    if sel_branch:
        try:
            query = query.filter(Classroom.branch_id == int(sel_branch))
        except Exception:
            pass
    if q:
        # بحث بالاسم (جزئي)
        query = query.filter(Classroom.name.ilike(f"%{q}%"))

    classes = query.order_by(Classroom.id.asc()).all()

    # تحديث عدد المواد لكل فصل ديناميكياً من العلاقة
    for class_ in classes:
        class_.subject_count = len(class_.subjects)
    
    # قوائم المستويات والصفوف من قاعدة البيانات
    try:
        types_q = db.session.query(Classroom.type).distinct().order_by(Classroom.type.asc()).all()
        types = [t[0] for t in types_q if t[0]]
        if sel_type:
            grades_q = db.session.query(Classroom.grade).filter(Classroom.type == sel_type).distinct().order_by(Classroom.grade.asc()).all()
        else:
            grades_q = db.session.query(Classroom.grade).distinct().order_by(Classroom.grade.asc()).all()
        grades = [g[0] for g in grades_q if g[0]]
    except Exception:
        types = []
        grades = []

    # إعداد بيانات الرسم البياني (معتمدة على الفلاتر الحالية)
    chart_data = {
        'labels': [class_.name for class_ in classes],
        'data': [class_.student_count or 0 for class_ in classes]
    }
    
    branches = Branch.query.order_by(Branch.name.asc()).all()
    return render_template(
        'admin/classes.html',
        classes=classes,
        chart_data=chart_data,
        types=types,
        grades=grades,
        selected_type=sel_type,
        selected_grade=sel_grade,
        branches=branches,
        selected_branch=sel_branch,
        query_text=q,
    )

# ===================== إدارة الفروع =====================
@admin_bp.route('/admin/branches', methods=['GET', 'POST'])
@admin_required
def branches_index():
    # إضافة فرع جديد عبر المودال
    if request.method == 'POST':
        name = (request.form.get('name') or '').strip()
        description = (request.form.get('description') or '').strip() or None
        address = (request.form.get('address') or '').strip() or None
        map_location = (request.form.get('map_location') or '').strip() or None
        gender_type = (request.form.get('gender_type') or 'بنين').strip()
        if not name:
            flash('يرجى إدخال اسم الفرع', 'warning')
            return redirect(url_for('admin.branches_index'))
        try:
            br = Branch(name=name, description=description, address=address, map_location=map_location, gender_type=gender_type)
            db.session.add(br)
            db.session.commit()
            flash('تمت إضافة الفرع بنجاح', 'success')
        except Exception:
            db.session.rollback()
            flash('تعذر إضافة الفرع. تحقق من الاسم أو حاول لاحقاً', 'danger')
        return redirect(url_for('admin.branches_index'))

    # فلاتر بسيطة
    q = (request.args.get('q') or '').strip()
    gender = (request.args.get('gender') or '').strip()
    query = Branch.query
    if q:
        query = query.filter(Branch.name.ilike(f'%{q}%'))
    if gender:
        query = query.filter(Branch.gender_type == gender)
    branches = query.order_by(Branch.id.asc()).all()

    # إحصائيات: عدد الطلاب والفصول لكل فرع
    stats = []
    for b in branches:
        try:
            class_ids = [c.id for c in b.classrooms.all()]
        except Exception:
            class_ids = []
        students_count = 0
        classrooms_count = len(class_ids)
        if class_ids:
            from app.models import Student
            students_count = Student.query.filter(Student.classroom_id.in_(class_ids)).count()
        stats.append({
            'branch_id': b.id,
            'students': students_count,
            'classrooms': classrooms_count,
        })

    # لإحصاءات عامة حسب النوع بنين/بنات
    gender_stats = {
        'بنين': Branch.query.filter_by(gender_type='بنين').count(),
        'بنات': Branch.query.filter_by(gender_type='بنات').count(),
    }
    return render_template('admin/branches/index.html', branches=branches, stats=stats, gender_stats=gender_stats)

@admin_bp.route('/admin/branch/<int:branch_id>')
@admin_required
def branch_show(branch_id):
    br = Branch.query.get_or_404(branch_id)
    # جمع تفاصيل الفصول والطلاب
    cls = br.classrooms.order_by(Classroom.name.asc()).all() if hasattr(br.classrooms, 'order_by') else []
    from app.models import Student
    students_total = 0
    for c in cls:
        students_total += Student.query.filter_by(classroom_id=c.id).count()
    return render_template('admin/branches/show.html', branch=br, classrooms=cls, students_total=students_total)

@admin_bp.route('/admin/branch/<int:branch_id>/delete', methods=['POST'])
@admin_required
def branch_delete(branch_id):
    br = Branch.query.get_or_404(branch_id)
    try:
        db.session.delete(br)
        db.session.commit()
        flash('تم حذف الفرع', 'success')
    except Exception:
        db.session.rollback()
        flash('لا يمكن حذف الفرع حالياً (قد تكون هناك بيانات مرتبطة)', 'danger')
    return redirect(url_for('admin.branches_index'))

@admin_bp.route('/admin/branch/<int:branch_id>/edit', methods=['POST'])
@admin_required
def branch_edit(branch_id):
    br = Branch.query.get_or_404(branch_id)
    name = (request.form.get('name') or '').strip()
    description = (request.form.get('description') or '').strip() or None
    address = (request.form.get('address') or '').strip() or None
    map_location = (request.form.get('map_location') or '').strip() or None
    gender_type = (request.form.get('gender_type') or 'بنين').strip()
    if not name:
        flash('يرجى إدخال اسم الفرع', 'warning')
        return redirect(url_for('admin.branch_show', branch_id=br.id))
    try:
        br.name = name
        br.description = description
        br.address = address
        br.map_location = map_location
        br.gender_type = gender_type
        db.session.commit()
        flash('تم تعديل بيانات الفرع', 'success')
    except Exception:
        db.session.rollback()
        flash('تعذر تعديل بيانات الفرع', 'danger')
    return redirect(url_for('admin.branch_show', branch_id=br.id))

@admin_bp.route('/admin/timetables')
@admin_required
def timetables_list():
    from app.models import Timetable, Classroom
    timetables = Timetable.query.order_by(Timetable.id.desc()).all()
    classes = Classroom.query.all()
    return render_template('admin/timetables.html', timetables=timetables, classes=classes)

@admin_bp.route('/admin/class/<int:class_id>')
@admin_required
def class_detail(class_id):
    from app.models import Classroom
    class_ = Classroom.query.get_or_404(class_id)
    # تحديث عدد المواد وأسمائها ديناميكياً من العلاقة
    class_.subject_count = len(class_.subjects)
    class_.subject_names = [subject.name for subject in class_.subjects]
    # حساب عدد المعلمين المرتبطين بهذا الفصل عبر المواد (بدون تكرار)
    try:
        teacher_ids = set()
        teacher_subjects_map = {}
        for subject in class_.subjects:
            for teacher in getattr(subject, 'teachers', []) or []:
                if hasattr(teacher, 'id'):
                    teacher_ids.add(teacher.id)
                    teacher_subjects_map.setdefault(teacher.id, set()).add(getattr(subject, 'name', ''))
        class_.teacher_count = len(teacher_ids)
        # تجهيز أسماء المعلمين وقائمة موادهم داخل هذا الفصل
        teacher_names = []
        teacher_details = []
        if teacher_ids:
            from app.models import teacher as teacher_model_module
            TeacherModel = getattr(teacher_model_module, 'Teacher', None)
            if TeacherModel is not None:
                teachers_q = TeacherModel.query.filter(TeacherModel.id.in_(teacher_ids)).all()
                for t in teachers_q:
                    display_name = getattr(t, 'full_name', getattr(t, 'name', f"مدرس #{t.id}"))
                    teacher_names.append(display_name)
                    subjects_for_teacher = sorted([s for s in teacher_subjects_map.get(t.id, set()) if s])
                    teacher_details.append({
                        'id': t.id,
                        'name': display_name,
                        'subjects': subjects_for_teacher,
                    })
    except Exception:
        class_.teacher_count = 0
        teacher_names = []
        teacher_details = []
    # جلب أسماء الطلاب المرتبطين بهذا الفصل
    student_names = [student.name for student in class_.students]
    # تمرير كل المواد للفصل
    subjects = class_.subjects
    return render_template('admin/class_detail.html', class_=class_, student_names=student_names, subjects=subjects, teacher_names=teacher_names, teacher_details=teacher_details)


@admin_bp.route('/admin/class/<int:class_id>/cards', endpoint='class_cards')
@admin_required
def class_cards(class_id):
    from app.models import Classroom, Student
    class_ = Classroom.query.get_or_404(class_id)
    # استخدم العلاقة مباشرة ثم رتب بالأسم لتجنب أية مشاكل استعلام
    students = sorted(list(class_.students or []), key=lambda s: (s.name or '').strip())
    return render_template('admin/class_cards.html', class_=class_, students=students)


@admin_bp.route('/admin/class/<int:class_id>/delete', methods=['GET', 'POST'])
@admin_required
def delete_class(class_id):
    from app.models import Classroom
    from app import db
    class_ = Classroom.query.get_or_404(class_id)
    db.session.delete(class_)
    db.session.commit()
    flash('تم حذف الفصل بنجاح', 'success')
    return redirect(url_for('admin.classes_list'))

@admin_bp.route('/admin/class/<int:class_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_class(class_id):
    from app.models import Classroom, Branch
    from app import db
    class_ = Classroom.query.get_or_404(class_id)
    # استخراج الاسم الإضافي من الاسم الحالي (إن وُجد)
    extra_name = ""
    if class_.name:
        base_name = f"{class_.grade} {class_.type}"
        if class_.name.startswith(base_name):
            extra_name = class_.name[len(base_name):].lstrip(" -")
    if request.method == 'POST':
        extra_name = request.form.get('name', '').strip()
        class_type = request.form.get('type', '').strip()
        grade = request.form.get('grade', '').strip()
        name = f"{grade} {class_type}"
        if extra_name:
            name = f"{name} - {extra_name}"
        class_.name = name
        class_.type = class_type
        class_.grade = grade
        class_.fee = int(request.form.get('fee', 0))
        class_.max_students = int(request.form.get('max_students', 0))
        # فرع اختياري
        branch_id_val = request.form.get('branch_id')
        try:
            class_.branch_id = int(branch_id_val) if branch_id_val else None
        except Exception:
            class_.branch_id = None
        db.session.commit()
        flash('تم تحديث معلومات الفصل بنجاح', 'success')
        return redirect(url_for('admin.classes_list'))
    branches = Branch.query.order_by(Branch.name.asc()).all()
    return render_template('admin/edit_class.html', class_=class_, extra_name=extra_name, branches=branches)

@admin_bp.route('/admin/classes/add', methods=['GET', 'POST'])
@admin_required
def add_class():
    from app.models import Classroom, Branch
    from app import db
    if request.method == 'POST':
        extra_name = request.form.get('name', '').strip()
        class_type = request.form.get('type', '').strip()
        grade = request.form.get('grade', '').strip()
        name = f"{grade} {class_type}"
        if extra_name:
            name = f"{name} - {extra_name}"
        fee = int(request.form.get('fee', 0))
        max_students = int(request.form.get('max_students', 0))
        branch_id_val = request.form.get('branch_id')
        try:
            branch_id = int(branch_id_val) if branch_id_val else None
        except Exception:
            branch_id = None
        new_class = Classroom(
            name=name,
            type=class_type,
            grade=grade,
            fee=fee,
            max_students=max_students,
            branch_id=branch_id
        )
        db.session.add(new_class)
        db.session.commit()
        flash('تمت إضافة الفصل بنجاح', 'success')
        return redirect(url_for('admin.classes_list'))
    
    # جلب الفصول الموجودة لعرضها في القائمة المنسدلة
    existing_classes = Classroom.query.all()
    branches = Branch.query.order_by(Branch.name.asc()).all()
    return render_template('admin/add_class.html', existing_classes=existing_classes, branches=branches)


@admin_bp.route('/admin/students')
@admin_required
def students():
    q = request.args.get('q', '').strip()
    classroom = request.args.get('classroom', '').strip()
    fees_paid = request.args.get('fees_paid', '')
    registration_method = request.args.get('registration_method', '').strip()
    level_type = request.args.get('level_type', '').strip()
    class_grade = request.args.get('class_grade', '').strip()
    sel_branch = (request.args.get('branch_id') or '').strip()
    query = Student.query
    if q:
        query = query.filter(Student.name.ilike(f'%{q}%'))
    if classroom:
        # جلب الفصل بالاسم
        from app.models import Classroom
        classroom_obj = Classroom.query.filter_by(name=classroom).first()
        if classroom_obj:
            query = query.filter_by(classroom_id=classroom_obj.id)
        else:
            query = query.filter_by(classroom_id=0)  # لا يوجد فصل بهذا الاسم

    # فلترة بحسب المستوى/الصف عبر join على Classroom
    if level_type or class_grade or sel_branch:
        from app.models import Classroom
        query = query.join(Classroom, Student.classroom_id == Classroom.id)
        if level_type:
            query = query.filter(Classroom.type == level_type)
        if class_grade:
            query = query.filter(Classroom.grade == class_grade)
        if sel_branch:
            try:
                query = query.filter(Classroom.branch_id == int(sel_branch))
            except Exception:
                pass
    if fees_paid == '1':
        query = query.filter_by(fees_paid=True)
    elif fees_paid == '0':
        query = query.filter_by(fees_paid=False)
    if registration_method:
        query = query.filter_by(registration_method=registration_method)

    students = query.order_by(Student.id.asc()).all()
    from app.models import Classroom
    # طبّق فلاتر المستوى/الصف على قائمة الفصول المعروضة في الفلترة لتكون متعددة الطبقات
    class_q = Classroom.query
    if level_type:
        class_q = class_q.filter(Classroom.type == level_type)
    if class_grade:
        class_q = class_q.filter(Classroom.grade == class_grade)
    if sel_branch:
        try:
            class_q = class_q.filter(Classroom.branch_id == int(sel_branch))
        except Exception:
            pass
    classrooms = class_q.order_by(Classroom.name.asc()).all()
    # فروع للاختيار
    from app.models import Branch
    branches = Branch.query.order_by(Branch.name.asc()).all()

    # Distinct levels and grades (grades optionally filtered by selected level)
    try:
        levels = db.session.query(Classroom.type).distinct().order_by(Classroom.type.asc()).all()
        levels = [lv[0] for lv in levels if lv[0]]
        if level_type:
            grades_q = db.session.query(Classroom.grade).filter(Classroom.type == level_type).distinct().order_by(Classroom.grade.asc()).all()
        else:
            grades_q = db.session.query(Classroom.grade).distinct().order_by(Classroom.grade.asc()).all()
        grades = [gr[0] for gr in grades_q if gr[0]]
    except Exception:
        levels = []
        grades = []

    # Get unique registration methods from database (أي قيمة موجودة)
    registration_methods = [rm[0] for rm in db.session.query(Student.registration_method).distinct().all() if rm[0]]
    
    return render_template(
        'admin/students.html',
        students=students,
        classrooms=classrooms,
        registration_methods=registration_methods,
        levels=levels,
        grades=grades,
        selected_level=level_type,
        selected_grade=class_grade,
        branches=branches,
        selected_branch=sel_branch,
    )

@admin_bp.route('/admin/student/<int:student_id>')
@admin_required
def student_detail(student_id):
    from app.models import Student
    student = Student.query.get(student_id)
    if not student:
        flash('الطالب غير موجود', 'danger')
        return redirect(url_for('admin.students'))
    # النتائج الأكاديمية (فارغة مؤقتاً)
    results = []
    return render_template('admin/student_detail.html', student=student, results=results)

@admin_bp.route('/admin/student/<int:student_id>/card', endpoint='student_card')
@admin_required
def student_card(student_id):
    from app.models import Student
    student = Student.query.get(student_id)
    if not student:
        flash('الطالب غير موجود', 'danger')
        return redirect(url_for('admin.students'))
    return render_template('admin/student_card.html', student=student)

@admin_bp.route('/admin/student/<int:student_id>/photo')
@admin_required
def student_photo(student_id):
    student = Student.query.get_or_404(student_id)
    # إن وُجدت صورة مخزنة كبلوب نرسلها
    if getattr(student, 'photo_blob', None):
        bio = io.BytesIO(student.photo_blob)
        bio.seek(0)
        resp = send_file(bio, mimetype=student.photo_mime or 'image/webp')
        # تلميح تخزين مؤقت للمتصفح
        resp.headers['Cache-Control'] = 'public, max-age=86400'
        return resp
    # خلاف ذلك إن وُجد مسار ثابت قديم نعيد توجيهًا إليه
    if getattr(student, 'photo', None):
        return redirect(url_for('static', filename=student.photo))
    # وإلا نعيد صورة افتراضية
    return redirect(url_for('static', filename='placeholder-student.svg'))


@admin_bp.route('/admin/student/<int:student_id>/delete', methods=['POST'])
@admin_required
def student_delete(student_id):
    from app.models import Student
    student = Student.query.get_or_404(student_id)
    from app import db
    db.session.delete(student)
    db.session.commit()
    flash('تم حذف الطالب بنجاح', 'success')
    return redirect(url_for('admin.students'))

@admin_bp.route('/admin/student/<int:student_id>/edit', methods=['GET', 'POST'])
@admin_required
def student_edit(student_id):
    from app.models import Student
    student = Student.query.get_or_404(student_id)
    from app.models import Classroom
    if request.method == 'POST':
        student.name = request.form.get('name', '').strip()
        student.age = request.form.get('age') or None
        student.address = request.form.get('address', '').strip()
        student.guardian_phone = request.form.get('guardian_phone', '').strip()
        classroom_id = int(request.form.get('classroom'))
        student.classroom_id = classroom_id
        reg_method = (request.form.get('registration_method') or student.registration_method or 'in_person').strip()
        if reg_method not in {'in_person', 'online'}:
            reg_method = 'in_person'
        student.registration_method = reg_method
        student.academic_notes = request.form.get('academic_notes', '').strip()
        student.attendance_percent = request.form.get('attendance_percent') or None
        student.absence_percent = request.form.get('absence_percent') or None
        # معالجة رفع صورة جديدة (اختياري) - ضغط وتخزين في قاعدة البيانات
        file = request.files.get('photo')
        if file and getattr(file, 'filename', ''):
            filename = secure_filename(file.filename)
            ext = (os.path.splitext(filename)[1] or '').lower()
            allowed = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
            if ext not in allowed:
                flash('نوع الصورة غير مدعوم. المسموح: PNG, JPG, JPEG, GIF, WEBP', 'danger')
                return redirect(url_for('admin.student_edit', student_id=student.id))
            try:
                img = Image.open(file.stream)
                img = img.convert('RGB')
                max_size = (720, 720)
                try:
                    resample = Image.Resampling.LANCZOS
                except Exception:
                    resample = Image.LANCZOS
                img.thumbnail(max_size, resample)
                buf = io.BytesIO()
                img.save(buf, format='WEBP', quality=85, method=6)
                student.photo_blob = buf.getvalue()
                student.photo_mime = 'image/webp'
                # لم نعد نستخدم المسار الثابت
                student.photo = None
            except Exception:
                flash('تعذّر معالجة الصورة. يرجى اختيار ملف صورة صالح', 'danger')
                return redirect(url_for('admin.student_edit', student_id=student.id))
        # معالجة مبلغ الرسوم (مضاعفة في 1000)
        fees_amount_raw = request.form.get('fees_amount')
        try:
            fees_amount_k = float(fees_amount_raw) if fees_amount_raw else 0.0
            fees_amount = fees_amount_k * 1000.0  # قيمة المدفوع بالجنيه
        except ValueError:
            fees_amount = 0.0
        student.fees_amount = fees_amount
        # جلب رسوم الفصل (مخزنة بالآلاف) وتحويلها للجنيه
        class_fee_k = student.class_fee or 0
        class_fee = float(class_fee_k) * 1000.0
        # تحديث حالة السداد والمنطق المالي بوحدة الجنيه
        if class_fee > 0 and float(fees_amount) >= class_fee:
            student.fees_paid = True
            student.fees_amount = class_fee  # لا يتجاوز المبلغ إجمالي الرسوم
            student.remaining_fee = 0.0
            student.paid_percent = 100.0
        else:
            student.fees_paid = False
            student.remaining_fee = max(class_fee - float(fees_amount), 0.0)
            student.paid_percent = (round((float(fees_amount) / class_fee) * 100.0, 2) if class_fee > 0 else 0.0)
        from app import db
        db.session.commit()
        flash('تم تحديث معلومات الطالب بنجاح', 'success')
        return redirect(url_for('admin.student_detail', student_id=student.id))
    classes = Classroom.query.all()
    return render_template('admin/student_edit.html', student=student, classes=classes)

@admin_bp.route('/admin/notifications')
@admin_required
def notifications_center():
    """صفحة مركز الإشعارات"""
    return render_template('admin/notifications.html')

@admin_bp.route('/admin/api/notifications/<int:notification_id>/read', methods=['POST'])
@admin_required
def api_mark_notification_read(notification_id):
    """تحديد إشعار واحد كمقروء"""
    try:
        from app.models.notification import Notification
        notification = Notification.query.filter_by(
            id=notification_id,
            recipient_id=current_user.id
        ).first()
        if notification:
            notification.mark_as_read()
            db.session.commit()
            return jsonify({'success': True})
        # دعم الجدول القديم AdminNotification
        try:
            from app.models.admin_notification import AdminNotification
            legacy = AdminNotification.query.filter_by(
                id=notification_id,
                recipient_user_id=current_user.id
            ).first()
            if not legacy:
                return jsonify({'success': False, 'error': 'notification not found'}), 404
            legacy.is_read = True
            db.session.commit()
            return jsonify({'success': True})
        except Exception:
            return jsonify({'success': False, 'error': 'notification not found'}), 404
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@admin_bp.route('/admin/api/notifications/<int:notification_id>', methods=['DELETE'])
@admin_required
def api_delete_notification(notification_id):
    """حذف إشعار واحد"""
    try:
        from app.models.notification import Notification
        notification = Notification.query.filter_by(
            id=notification_id,
            recipient_id=current_user.id
        ).first()
        if notification:
            db.session.delete(notification)
            db.session.commit()
            return jsonify({'success': True})
        # دعم الجدول القديم AdminNotification
        try:
            from app.models.admin_notification import AdminNotification
            legacy = AdminNotification.query.filter_by(
                id=notification_id,
                recipient_user_id=current_user.id
            ).first()
            if not legacy:
                return jsonify({'success': False, 'error': 'notification not found'}), 404
            db.session.delete(legacy)
            db.session.commit()
            return jsonify({'success': True})
        except Exception:
            return jsonify({'success': False, 'error': 'notification not found'}), 404
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@admin_bp.route('/admin/api/notifications/bulk-read', methods=['POST'])
@admin_required
def api_bulk_mark_read():
    """تحديد عدة إشعارات كمقروءة"""
    try:
        from app.models.notification import Notification
        data = request.get_json()
        notification_ids = data.get('notification_ids', [])
        
        notifications = Notification.query.filter(
            Notification.id.in_(notification_ids),
            Notification.recipient_id == current_user.id
        ).all()
        
        for notification in notifications:
            notification.mark_as_read()
        
        db.session.commit()
        return jsonify({'success': True, 'marked_count': len(notifications)})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@admin_bp.route('/admin/api/notifications/bulk-delete', methods=['POST'])
@admin_required
def api_bulk_delete():
    """حذف عدة إشعارات"""
    try:
        from app.models.notification import Notification
        data = request.get_json()
        notification_ids = data.get('notification_ids', [])
        
        notifications = Notification.query.filter(
            Notification.id.in_(notification_ids),
            Notification.recipient_id == current_user.id
        ).all()
        
        for notification in notifications:
            db.session.delete(notification)
        
        db.session.commit()
        return jsonify({'success': True, 'deleted_count': len(notifications)})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500
