from flask import Blueprint, render_template, session, redirect, url_for, flash, request, send_file, current_app, Response
from flask_login import login_required, current_user
from app.models import Student
from functools import wraps
from werkzeug.utils import secure_filename
import os
import io
from PIL import Image
from itsdangerous import URLSafeTimedSerializer
import segno
from app.models.school_settings import SchoolSettings

admin_bp = Blueprint('admin', __name__)

from app.models import Subject, Classroom
from app import db

# تم حذف الدالة المكررة - ستبقى الدالة الأصلية في نهاية الملف

import requests
from flask import jsonify
from datetime import datetime
from app.models.admin_notification import AdminNotification
from app.models.attendance import Attendance
from app.services.promotion_service import PromotionService


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('يجب تسجيل الدخول كمدير للوصول لهذه الصفحة', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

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
    """توليد QR بصيغة SVG يحتوي رابط تحقق موقّع للمدرّس."""
    from app.models.teacher import Teacher
    t = Teacher.query.get_or_404(teacher_id)
    secret = current_app.config.get('SECRET_KEY', 'dev-secret')
    s = URLSafeTimedSerializer(secret, salt='teacher-verify')
    token = s.dumps({'tid': int(t.id)})
    verify_url = url_for('verify.teacher', token=token, _external=True)
    qr = segno.make(verify_url, error='q')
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
    return render_template('admin/timetable_add.html', subjects=subjects, classes=classes)

@admin_bp.route('/admin/timetable/<int:timetable_id>')
@admin_required
def timetable_info(timetable_id):
    from app.models import Timetable, Subject, Classroom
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
    subjects = Subject.query.filter(Subject.id.in_(subject_ids)).all() if subject_ids else []
    subject_map = {str(s.id): s.name for s in subjects}
    # جلب جميع مواد الفصل المرتبط بهذا الجدول
    classroom = Classroom.query.get(timetable.classroom_id)
    classroom_subjects = classroom.subjects if classroom else []
    return render_template('admin/timetable_info.html', timetable=timetable, schedule=schedule, period_times=period_times, subject_map=subject_map, classroom_subjects=classroom_subjects)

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
            subj = Subject.query.get(subject_id)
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
        settings.admin_email = (request.form.get('admin_email') or '').strip() or None
        settings.principal_name = (request.form.get('principal_name') or '').strip() or None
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
            msg = (
                f"تم تنفيذ نهاية العام: ترفيع {stats.get('promoted', 0)} | "
                f"تخرج {stats.get('graduated', 0)} | "
                f"تصفير الرسوم {stats.get('fee_resets_done', 0)}. "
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
        
        # Send notification about admin reply
        from app.services.notification_service import NotificationTriggers
        NotificationTriggers.admin_reply(teacher_user.name, current_user.id, teacher_user_id)
        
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
    from app.models import Teacher, Subject
    classrooms = Classroom.query.all()
    teachers = Teacher.query.all()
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
            return render_template('admin/subject_add.html', classrooms=classrooms, teachers=teachers)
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
                return render_template('admin/subject_add.html', classrooms=classrooms, teachers=teachers)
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
        return render_template('admin/subject_add.html', classrooms=classrooms, teachers=teachers, success_subject=name, success_classrooms=classroom_names)
    return render_template('admin/subject_add.html', classrooms=classrooms, teachers=teachers)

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
    from app.models import Classroom
    classes = Classroom.query.all()
    print(f"DEBUG: Found {len(classes)} classrooms")
    for c in classes[:3]:
        print(f"DEBUG: Classroom {c.id}: {c.name}")
    return render_template('admin/student_add.html', classes=classes)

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
    from app.models import Classroom
    classes = Classroom.query.all()
    # تحديث عدد المواد لكل فصل ديناميكياً من العلاقة
    for class_ in classes:
        class_.subject_count = len(class_.subjects)
    
    # إعداد بيانات الرسم البياني
    chart_data = {
        'labels': [class_.name for class_ in classes],
        'data': [class_.student_count or 0 for class_ in classes]
    }
    
    return render_template('admin/classes.html', classes=classes, chart_data=chart_data)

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
    from app.models import Classroom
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
        db.session.commit()
        flash('تم تحديث معلومات الفصل بنجاح', 'success')
        return redirect(url_for('admin.classes_list'))
    return render_template('admin/edit_class.html', class_=class_, extra_name=extra_name)

@admin_bp.route('/admin/classes/add', methods=['GET', 'POST'])
@admin_required
def add_class():
    from app.models import Classroom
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
        new_class = Classroom(
            name=name,
            type=class_type,
            grade=grade,
            fee=fee,
            max_students=max_students
        )
        db.session.add(new_class)
        db.session.commit()
        flash('تمت إضافة الفصل بنجاح', 'success')
        return redirect(url_for('admin.classes_list'))
    
    # جلب الفصول الموجودة لعرضها في القائمة المنسدلة
    existing_classes = Classroom.query.all()
    return render_template('admin/add_class.html', existing_classes=existing_classes)


@admin_bp.route('/admin/students')
@admin_required
def students():
    q = request.args.get('q', '').strip()
    classroom = request.args.get('classroom', '').strip()
    fees_paid = request.args.get('fees_paid', '')
    registration_method = request.args.get('registration_method', '').strip()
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
    if fees_paid == '1':
        query = query.filter_by(fees_paid=True)
    elif fees_paid == '0':
        query = query.filter_by(fees_paid=False)
    if registration_method in {'in_person', 'online'}:
        query = query.filter_by(registration_method=registration_method)
    students = query.order_by(Student.id.asc()).all()
    from app.models import Classroom
    classrooms = Classroom.query.all()
    
    # Get unique registration methods from database
    registration_methods = db.session.query(Student.registration_method).distinct().filter(
        Student.registration_method.in_(['in_person', 'online'])
    ).all()
    registration_methods = [rm[0] for rm in registration_methods if rm[0]]
    
    return render_template('admin/students.html', students=students, classrooms=classrooms, registration_methods=registration_methods)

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
            fees_amount_k = float(fees_amount_raw) if fees_amount_raw else 0
            fees_amount = fees_amount_k * 1000  # مضاعفة في 1000
        except ValueError:
            fees_amount = 0
        student.fees_amount = fees_amount
        # جلب رسوم الفصل
        class_fee = student.class_fee or 0
        # تحديث حالة السداد والمنطق المالي
        if fees_amount >= class_fee and class_fee > 0:
            student.fees_paid = True
            student.fees_amount = class_fee  # لا يتجاوز المبلغ
            student.remaining_fee = 0
            student.paid_percent = 100
        else:
            student.fees_paid = False
            student.remaining_fee = max(class_fee - fees_amount, 0)
            student.paid_percent = round((fees_amount / class_fee) * 100, 2) if class_fee else 0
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
            recipient_user_id=current_user.id
        ).first_or_404()
        
        notification.mark_as_read()
        db.session.commit()
        return jsonify({'success': True})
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
            recipient_user_id=current_user.id
        ).first_or_404()
        
        db.session.delete(notification)
        db.session.commit()
        return jsonify({'success': True})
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
            Notification.recipient_user_id == current_user.id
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
            Notification.recipient_user_id == current_user.id
        ).all()
        
        for notification in notifications:
            db.session.delete(notification)
        
        db.session.commit()
        return jsonify({'success': True, 'deleted_count': len(notifications)})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500
