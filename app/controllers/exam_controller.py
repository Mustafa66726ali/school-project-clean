from sqlalchemy import or_
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, send_file, current_app, Response
from flask_login import login_required, current_user
from app import db
from app.models.exam_schedule import ExamSchedule, ExamScheduleHistory
from app.models.subject import Subject
from app.models.classroom import Classroom
from app.models.teacher import Teacher
from app.models.user import User
from app.models.student import Student
from app.models.grade import Grade
from app.models.school_settings import SchoolSettings
from app.models import ExamSchedule, Grade, Student, Classroom, SchoolSettings, ApprovedResult, StudentResult, TestSchedule
from datetime import datetime, date, time, timedelta
import os
from sqlalchemy import or_, and_
from app.services.notification_service import NotificationService

# إنشاء البلوبرينت
exam_bp = Blueprint('exam', __name__, url_prefix='/exam')

@exam_bp.route('/')
@login_required
def index():
    """الصفحة الرئيسية لجداول الامتحانات"""
    # إحصائيات سريعة
    total_exams = ExamSchedule.query.count()
    upcoming_exams = ExamSchedule.query.filter(
        ExamSchedule.exam_date >= date.today(),
        ExamSchedule.status == 'مجدول'
    ).count()
    today_exams = ExamSchedule.query.filter(
        ExamSchedule.exam_date == date.today()
    ).count()
    
    # الامتحانات القريبة (الأسبوع القادم)
    from datetime import timedelta
    next_week = date.today() + timedelta(days=7)
    recent_exams = ExamSchedule.query.filter(
        and_(
            ExamSchedule.exam_date >= date.today(),
            ExamSchedule.exam_date <= next_week,
            ExamSchedule.status == 'مجدول'
        )
    ).order_by(ExamSchedule.exam_date, ExamSchedule.start_time).limit(5).all()
    
    return render_template('exam/index.html',
                         total_exams=total_exams,
                         upcoming_exams=upcoming_exams,
                         today_exams=today_exams,
                         recent_exams=recent_exams)

@exam_bp.route('/classroom_dashboard')
@login_required
def classroom_dashboard():
    """لوحة معلومات جدول الفصل: تعرض شعار المدرسة واختيار فصل وجدول أسبوعي ديناميكي."""
    settings = SchoolSettings.get_cached()
    classrooms = Classroom.query.order_by(Classroom.name.asc()).all()
    # اختَر فصلاً افتراضياً لإظهاره مباشرة
    selected_id = request.args.get('classroom_id', type=int)
    if not selected_id and classrooms:
        try:
            selected_id = classrooms[0].id
        except Exception:
            selected_id = None
    current_teacher_id = None
    try:
        if getattr(current_user, 'role', None) == 'teacher':
            t = _resolve_current_teacher()
            current_teacher_id = t.id if t else None
    except Exception:
        current_teacher_id = None
    return render_template('exam/classroom_dashboard.html', classrooms=classrooms, school_settings=settings, current_teacher_id=current_teacher_id, selected_classroom_id=selected_id)

@exam_bp.route('/public/classroom_dashboard')
def classroom_dashboard_public():
    """نسخة عامة بدون تسجيل دخول لعرض لوحة جدول الفصل للزوار (الطلاب/أولياء الأمور)."""
    settings = SchoolSettings.get_cached()
    classrooms = Classroom.query.order_by(Classroom.name.asc()).all()
    selected_id = request.args.get('classroom_id', type=int)
    return render_template('exam/classroom_dashboard.html', classrooms=classrooms, school_settings=settings, public_mode=True, selected_classroom_id=selected_id)

@exam_bp.route('/api/classroom_exams')
@login_required
def api_classroom_exams():
    """إرجاع امتحانات الفصل بشكل JSON مع اشتقاق اليوم/الحصة والحالة الحالية."""
    import re
    classroom_id = request.args.get('classroom_id', type=int)
    if not classroom_id:
        return jsonify({"success": False, "message": "classroom_id مطلوب"}), 400

    # إضافة logging للتشخيص
    from flask import current_app
    current_app.logger.info(f"API call for classroom_id: {classroom_id}")

    # اجلب كل الامتحانات الخاصة بالفصل (بما فيها الملغاة)
    exams = ExamSchedule.query.filter(
        ExamSchedule.classroom_id == classroom_id
    ).all()
    
    current_app.logger.info(f"Found {len(exams)} exams for classroom {classroom_id}")
    # توحيد الحالة: أي امتحان لديه درجات لكنه ليس معلماً كمصحح/منشور → نضبطه إلى مصحح (تصحيح لسجلات قديمة)
    changed = False
    for e in exams:
        # لا تغيّر حالة الامتحان إذا كانت ملغاة/مصححة/منشورة
        if e.status not in ('مصحح','منشور','ملغي'):
            try:
                if Grade.query.filter(Grade.exam_schedule_id == e.id).count() > 0:
                    e.status = 'مصحح'
                    e.updated_at = datetime.utcnow()
                    changed = True
            except Exception:
                pass
    if changed:
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()

    def parse_day_period(notes: str):
        if not notes:
            return None, None
        try:
            # ملاحظة: الصيغة التي نضعها: "اليوم: {day} | الحصة: {period}"
            m_day = re.search(r"اليوم:\s*([^|]+)", notes)
            m_p = re.search(r"الحصة:\s*(\d+)", notes)
            day = m_day.group(1).strip() if m_day else None
            period = int(m_p.group(1)) if m_p else None
            return day, period
        except Exception:
            return None, None

    # حساب الحالة في الوقت الحالي
    now = datetime.utcnow()
    today_str = now.strftime('%Y-%m-%d')

    def compute_status(e: ExamSchedule):
        try:
            date_str = e.exam_date.strftime('%Y-%m-%d') if e.exam_date else None
            start_dt = datetime.combine(e.exam_date, e.start_time) if e.exam_date and e.start_time else None
            end_dt = datetime.combine(e.exam_date, e.end_time) if e.exam_date and e.end_time else None
            # اعتمد على حالة الجدول أولاً لضمان التطابق مع منطق النشر
            if e.status == 'منشور':
                return 'منشور'
            if e.status == 'مصحح':
                return 'مصحح'
            if end_dt and end_dt < now:
                return 'تم الامتحان'
            if date_str == today_str and start_dt and end_dt and (start_dt <= now < end_dt):
                return 'جاري الامتحان'
            return 'مجدول'
        except Exception:
            return 'مجدول'

    payload = []
    for e in exams:
        # أولاً: حاول استخراج من notes
        day, period = parse_day_period(e.notes or '')
        
        # إن لم توجد، اشتق تلقائياً من التاريخ والوقت
        if not day or not period:
            auto_day, auto_period = auto_derive_day_period(e.exam_date, e.start_time)
            day = day or auto_day
            period = period or auto_period
        
        status = compute_status(e)
        
        current_app.logger.info(f"Exam {e.id}: {e.name}, day={day}, period={period}, status={status}")
        
        payload.append({
            'id': e.id,
            'name': e.name,
            'subject_name': e.subject.name if e.subject else '',
            'classroom_name': e.classroom.name if e.classroom else '',
            'teacher_id': e.teacher_id,
            'day': day,
            'period': period,
            'exam_date': e.exam_date.strftime('%Y-%m-%d') if e.exam_date else None,
            'start_time': e.start_time.strftime('%H:%M') if e.start_time else None,
            'end_time': e.end_time.strftime('%H:%M') if e.end_time else None,
            'room': e.exam_room,
            'status': status,
            'is_test': bool(getattr(e, 'is_test', False)),
            'min_mark': (float(e.min_mark) if e.min_mark is not None else None),
            'max_mark': (float(e.max_mark) if e.max_mark is not None else None)
        })

    # ملاحظة: بطلبكم، يتم الاعتماد حصراً على exam_schedules في هذه الواجهة.
    # أي اختبار تتم إضافته عبر /exam/add_test يتم أيضاً إنشاء سجل مناظر له في exam_schedules (is_test=True)،
    # وبالتالي سيظهر هنا تلقائياً.

    current_app.logger.info(f"Returning {len(payload)} exam records")
    return jsonify({"success": True, "exams": payload})

@exam_bp.route('/publish_classroom_results', methods=['POST'])
@login_required
def publish_classroom_results():
    """اعتماد/نشر نتائج الفصل: يسمح به للمدير فقط بعد التأكد أن جميع الامتحانات مصححة (توجد درجات لكل الامتحانات).
    يغيّر حالة الامتحانات إلى 'منشور'."""
    if getattr(current_user, 'role', None) != 'admin':
        return jsonify({"success": False, "message": "غير مسموح"}), 403
    classroom_id = request.args.get('classroom_id', type=int) or (request.get_json(silent=True) or {}).get('classroom_id')
    if not classroom_id:
        return jsonify({"success": False, "message": "classroom_id مطلوب"}), 400
    exams = ExamSchedule.query.filter(ExamSchedule.classroom_id == classroom_id, ExamSchedule.status != 'ملغي').all()
    if not exams:
        return jsonify({"success": False, "message": "لا توجد امتحانات لهذا الفصل"}), 404
    # منطق النشر: قارن إجمالي الامتحانات بعدد الامتحانات المصححة اعتمادًا على حالة الامتحان فقط
    def _norm(s: str):
        return (s or '').strip()
    def _is_corrected_status(s: str):
        s = _norm(s)
        return s == 'مصحح' or s == 'منشور'
    total_exams = len(exams)
    corrected_count = sum(1 for e in exams if _is_corrected_status(e.status))
    if corrected_count < total_exams:
        uncorrected = total_exams - corrected_count
        try:
            print('[publish] classroom', classroom_id, 'total', total_exams, 'corrected', corrected_count,
                  'statuses', [(e.id, _norm(e.status)) for e in exams],
                  'uncorrected_ids', [e.id for e in exams if not _is_corrected_status(e.status)])
        except Exception:
            pass
        return jsonify({"success": False, "message": "التصحيح غير مكتمل، نتيجة هذا الفصل قيد التصحيح"}), 400

    # سجّل النتيجة في جدول النتائج المعتمدة (unique per classroom)
    approved = ApprovedResult.query.filter_by(classroom_id=classroom_id).first()
    if not approved:
        approved = ApprovedResult(classroom_id=classroom_id)
        db.session.add(approved)
    # اجعل حالة الامتحانات منشور اختيارياً (يمكن الإبقاء حسب تفضيلك)
    for e in exams:
        e.status = 'منشور'
        e.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"success": True, "message": "تم اعتماد نتيجة هذا الفصل وإضافتها إلى النتائج المعتمدة"})

@exam_bp.route('/public/test_result_by_student')
def public_test_result_by_student():
    """إرجاع نتيجة طالب لاختبار محدد عبر exam_id + student_id"""
    exam_id = request.args.get('exam_id', type=int)
    student_id = request.args.get('student_id', type=int)
    if not exam_id or not student_id:
        return jsonify({"success": False, "message": "exam_id و student_id مطلوبان"}), 400

    exam = ExamSchedule.query.get(exam_id)
    if not exam:
        return jsonify({"success": False, "message": "الاختبار غير موجود"}), 404

    grade = Grade.query.filter_by(exam_schedule_id=exam_id, student_id=student_id).first()
    if not grade:
        return jsonify({"success": False, "message": "لا توجد نتيجة لهذا الطالب في الاختبار المختار"}), 404

    # تفاصيل المدرسة لعرضها في الواجهة
    settings = SchoolSettings.get_cached()

    # محاولة جلب اسم الطالب من العلاقة إن وُجدت
    student_name = None
    try:
        if hasattr(grade, 'student') and grade.student is not None:
            student_name = getattr(grade.student, 'full_name', None) or getattr(grade.student, 'name', None)
    except Exception:
        student_name = None

    payload = {
        "school_name": getattr(settings, 'school_name', None),
        "school_logo": getattr(settings, 'logo_path', None),
        "signature": (
            getattr(settings, 'signature_path', None)
            or getattr(settings, 'admin_signature_path', None)
            or getattr(settings, 'principal_signature_path', None)
            or getattr(settings, 'manager_signature_path', None)
        ),
        "exam": {
            "id": exam.id,
            "name": exam.name,
            "date": exam.exam_date.strftime('%Y-%m-%d') if exam.exam_date else None,
            "subject": exam.subject.name if exam.subject else '',
            "teacher": exam.teacher.full_name if getattr(exam, 'teacher', None) else '',
        },
        "student": {
            "id": student_id,
            "name": student_name,
        },
        "result": {
            "score": grade.score,
            "min": float(grade.min_required) if grade.min_required is not None else (float(exam.min_mark) if exam.min_mark is not None else None),
            "max": grade.max_score if grade.max_score is not None else (float(exam.max_mark) if exam.max_mark is not None else None),
            "evaluation": grade.evaluation or grade.pass_status or '',
        }
    }

    return jsonify({"success": True, "data": payload})

@exam_bp.route('/public/classroom_snapshot')
def classroom_snapshot_png():
    """صورة PNG عصرية وجذّابة لجدول امتحانات الفصل مع تلوين الحالات وأعلى جودة ممكنة."""
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    classroom_id = request.args.get('classroom_id', type=int)
    if not classroom_id:
        return jsonify({"success": False, "message": "classroom_id مطلوب"}), 400

    # جلب بيانات الامتحانات
    exams = ExamSchedule.query.filter_by(classroom_id=classroom_id).all()
    classroom = Classroom.query.get(classroom_id)
    settings = SchoolSettings.get_cached()
    days_order = ['السبت','الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس']
    periods = list(range(1,9))

    # حساب الحالة
    now = datetime.utcnow()
    def compute_status(e: ExamSchedule):
        try:
            if Grade.query.filter(Grade.exam_schedule_id == e.id, Grade.locked_at.isnot(None)).count() > 0:
                return 'مصحح'
            start_dt = datetime.combine(e.exam_date, e.start_time) if e.exam_date and e.start_time else None
            end_dt = datetime.combine(e.exam_date, e.end_time) if e.exam_date and e.end_time else None
            if end_dt and end_dt < now:
                return 'ممتحن'
            if start_dt and end_dt and (start_dt <= now < end_dt):
                return 'جاري'
            return 'مجدول'
        except Exception:
            return 'مجدول'

    # فهرسة حسب اليوم/الحصة عبر notes
    import re
    grid = {d: {p: None for p in periods} for d in days_order}
    for e in exams:
        notes = e.notes or ''
        m_day = re.search(r"اليوم:\s*([^|]+)", notes)
        m_p = re.search(r"الحصة:\s*(\d+)", notes)
        day = m_day.group(1).strip() if m_day else None
        period = int(m_p.group(1)) if m_p else None
        if day in grid and period in grid[day]:
            grid[day][period] = dict(
                subject=(e.subject.name if e.subject else ''),
                status=compute_status(e),
                start=e.start_time.strftime('%H:%M') if e.start_time else None,
                end=e.end_time.strftime('%H:%M') if e.end_time else None
            )

    # إعداد اللوحة (أبعاد أكبر + رأس وتذييل)
    cell_w, cell_h = 200, 100
    left_label_w, top_label_h = 140, 54
    header_h = 70
    legend_h = 48
    padding = 16
    w = left_label_w + cell_w * len(periods)
    h = header_h + top_label_h + cell_h * len(days_order) + legend_h + padding
    img = Image.new('RGB', (w + padding*2, h + padding*2), (246, 248, 252))  # خلفية فاتحة
    dr = ImageDraw.Draw(img)

    # خلفية بطاقة بيضاء مع ظل خفيف
    card_x0, card_y0 = padding, padding
    card_x1, card_y1 = padding + w, padding + h
    dr.rounded_rectangle([card_x0, card_y0, card_x1, card_y1], radius=18, fill=(255,255,255), outline=(226,232,240))

    # تحميل خطوط مناسبة (Cairo/NotoSansArabic إن وجدت) مع fallback
    def load_font(candidates, size):
        for path in candidates:
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
        return ImageFont.load_default()
    font_candidates = [
        'Cairo-Regular.ttf','Cairo-Bold.ttf','NotoSansArabic-Regular.ttf','NotoNaskhArabic-Regular.ttf','arial.ttf'
    ]
    font_header = load_font(font_candidates, 22)
    font_b = load_font(font_candidates, 18)
    font_s = load_font(font_candidates, 15)
    font_xs = load_font(font_candidates, 13)

    # ألوان الحالات
    colors = {
        'مجدول': (79,70,229),      # indigo-600
        'جاري': (245,158,11),      # amber-500
        'ممتحن': (16,185,129),     # emerald-500
        'مصحح': (217,70,239)       # fuchsia-500
    }
    text_on_dark = (255,255,255)
    slate_border = (226,232,240)
    slate_soft = (241,245,249)
    slate_text = (30,41,59)

    # رأس البطاقة: اسم المدرسة + اسم الفصل
    header_bg = (238, 242, 255)
    hx0, hy0 = card_x0, card_y0
    hx1, hy1 = card_x1, card_y0 + header_h
    dr.rectangle([hx0, hy0, hx1, hy1], fill=header_bg, outline=None)
    school_name = (settings.school_name if settings and settings.school_name else 'مدرستنا')
    class_name = (classroom.name if classroom else '')
    dr.text((hx1 - 16, hy0 + header_h/2), f"{school_name} — {class_name}", anchor='rm', fill=slate_text, font=font_header)

    # رؤوس الأعمدة (الحصص)
    grid_x0 = card_x0
    grid_y0 = card_y0 + header_h
    for i, p in enumerate(periods):
        x0 = grid_x0 + left_label_w + i*cell_w
        dr.rectangle([x0, grid_y0, x0+cell_w, grid_y0+top_label_h], fill=slate_soft, outline=slate_border)
        dr.text((x0+cell_w/2, grid_y0+top_label_h/2), f"الحصة {p}", anchor='mm', fill=slate_text, font=font_b)

    # عمود الأيام
    for j, d in enumerate(days_order):
        y0 = grid_y0 + top_label_h + j*cell_h
        dr.rectangle([grid_x0, y0, grid_x0+left_label_w, y0+cell_h], fill=(248,250,252), outline=slate_border)
        dr.text((grid_x0+left_label_w/2, y0+cell_h/2), d, anchor='mm', fill=slate_text, font=font_b)

    # الخلايا
    for j, d in enumerate(days_order):
        y0 = grid_y0 + top_label_h + j*cell_h
        for i, p in enumerate(periods):
            x0 = grid_x0 + left_label_w + i*cell_w
            cell = grid[d][p]
            # إطار خلية
            dr.rectangle([x0, y0, x0+cell_w, y0+cell_h], fill=(255,255,255), outline=slate_border)
            if cell:
                st = cell['status']
                fill = colors.get(st, (99,102,241))
                # خلفية ملوّنة مستديرة تغطي الخلية
                dr.rounded_rectangle([x0+2, y0+2, x0+cell_w-2, y0+cell_h-2], radius=14, fill=fill)
                subj = (cell['subject'] or '')
                time_txt = None
                if cell.get('start') and cell.get('end'):
                    time_txt = f"{cell['start']} - {cell['end']}"
                # اسم المادة (أعلى يمين)
                dr.text((x0+cell_w-12, y0+14), subj, anchor='ra', fill=text_on_dark, font=font_b)
                # الوقت (أسفل يسار) إن وجد
                if time_txt:
                    dr.text((x0+12, y0+cell_h-16), time_txt, anchor='la', fill=text_on_dark, font=font_xs)
                # شارة الحالة (أعلى يسار)
                dr.text((x0+12, y0+14), st, anchor='la', fill=text_on_dark, font=font_s)

    # تذييل: مفتاح للألوان (Legend)
    legend_y = card_y1 - legend_h
    dr.rectangle([card_x0, legend_y, card_x1, card_y1], fill=(255,255,255), outline=None)
    legends = [('مجدول', colors['مجدول']), ('جاري', colors['جاري']), ('ممتحن', colors['ممتحن']), ('مصحح', colors['مصحح'])]
    lx = card_x0 + 16
    for label, col in legends:
        pill_w, pill_h = 18, 18
        dr.rounded_rectangle([lx, legend_y+14, lx+pill_w, legend_y+14+pill_h], radius=9, fill=col)
        dr.text((lx+pill_w+8, legend_y+14+pill_h/2), label, anchor='lm', fill=slate_text, font=font_b)
        lx += 120

    # إخراج PNG
    import io
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return send_file(buf, mimetype='image/png', as_attachment=False, download_name=f'classroom_{classroom_id}_exams.png')

@exam_bp.route('/public/classroom_card')
def classroom_card_image():
    """بطاقة صورة ثابتة تمثل فصلًا (لا تعتمد على الجدول)، بخلفية متدرجة وشعار واسم الفصل."""
    from PIL import Image, ImageDraw, ImageFont
    classroom_id = request.args.get('classroom_id', type=int)
    if not classroom_id:
        return jsonify({"success": False, "message": "classroom_id مطلوب"}), 400
    classroom = Classroom.query.get(classroom_id)
    settings = SchoolSettings.get_cached()
    w, h = 900, 320
    from PIL import ImageOps
    # جرّب تحميل صورة افتراضية من static/uploads/landing
    bg_param = (request.args.get('bg') or '').strip()
    bg_img = None
    try:
        base_static = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')
        candidates = []
        if bg_param:
            # لا تسمح بالخروج من مجلد static
            safe_rel = bg_param.lstrip('/')
            candidates.append(os.path.join(base_static, safe_rel))
        else:
            for ext in ('jpg','jpeg','png','webp'):
                # الموقع الموصى به
                candidates.append(os.path.join(base_static, 'uploads', 'landing', f'exam_card_default.{ext}'))
                # دعم وضع الملف مباشرة داخل uploads/ كما فعل المستخدم
                candidates.append(os.path.join(base_static, 'uploads', f'exam_card_default.{ext}'))
        for cand in candidates:
            if os.path.isfile(cand):
                bg_img = Image.open(cand).convert('RGB')
                break
    except Exception:
        bg_img = None

    if bg_img is None:
        # خلفية متدرجة بسيطة
        img = Image.new('RGB', (w, h), (255,255,255))
        dr = ImageDraw.Draw(img)
        start = (67, 56, 202)
        end = (59, 130, 246)
        for y in range(h):
            r = int(start[0] + (end[0]-start[0]) * y / h)
            g = int(start[1] + (end[1]-start[1]) * y / h)
            b = int(start[2] + (end[2]-start[2]) * y / h)
            dr.line([(0, y), (w, y)], fill=(r,g,b))
    else:
        # قص/ملء للصورة لتطابق الحجم
        img = Image.new('RGB', (w, h), (0,0,0))
        # fit إلى الحجم مع اقتصاص مركزي
        fitted = ImageOps.fit(bg_img, (w, h), method=Image.Resampling.LANCZOS, bleed=0.0, centering=(0.5,0.5))
        img.paste(fitted, (0,0))
        dr = ImageDraw.Draw(img)
    # لوحة شفافة خفيفة للنص + تدرج سفلي لقرائية أفضل
    overlay = Image.new('RGBA', (w, h), (0,0,0,0))
    odr = ImageDraw.Draw(overlay)
    # إطار رقيق
    odr.rounded_rectangle([20, 20, w-20, h-20], radius=20, outline=(255,255,255,200), width=2)
    # شريط تظليل سفلي
    for i in range(80):
        alpha = int(180 * (i/80))
        odr.rectangle([20, h-20-80+i, w-20, h-20-80+i+1], fill=(0,0,0,alpha))
    img = Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')
    dr = ImageDraw.Draw(img)

    # الخطوط
    def load_font(cands, size):
        for p in cands:
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
        return ImageFont.load_default()
    font_candidates = ['Cairo-Bold.ttf','NotoSansArabic-Bold.ttf','arial.ttf']
    f_title = load_font(font_candidates, 44)
    f_sub = load_font(font_candidates, 24)
    school_name = (settings.school_name if settings and settings.school_name else 'مدرستنا')
    class_name = (classroom.name if classroom else 'فصل')
    # شعار المدرسة (إن وُجد في الإعدادات)
    try:
        logo_path = getattr(settings, 'logo_path', None)
        if logo_path and isinstance(logo_path, str):
            rel = logo_path
            if rel.startswith('/static/'):
                rel = rel[len('/static/'):]
            static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')
            full_logo = os.path.join(static_dir, rel.lstrip('/'))
            if os.path.isfile(full_logo):
                from PIL import ImageOps
                logo = Image.open(full_logo).convert('RGBA')
                logo = ImageOps.contain(logo, (96,96), Image.Resampling.LANCZOS)
                # خلفية بيضاء مستديرة خلف الشعار
                lx, ly = 28, 28
                dr.ellipse([lx-6, ly-6, lx+logo.width+6, ly+logo.height+6], fill=(255,255,255,255))
                img.paste(logo, (lx, ly), mask=logo)
    except Exception:
        pass

    # نصوص (اسم الفصل في الأسفل فوق التدرج، واسم المدرسة فوقه بخط أصغر)
    dr.text((w-40, h-40), class_name, anchor='rb', fill=(255,255,255), font=f_title)
    dr.text((w-40, h-80), school_name, anchor='rb', fill=(240,245,255), font=f_sub)
    # أيقونة بسيطة (دائرة بيضاء) في الزاوية اليسرى
    dr.ellipse([32, h-160, 160, h-32], fill=(255,255,255))
    dr.text((96, h-96), "📚", anchor='mm', fill=(67,56,202), font=load_font(font_candidates, 48))
    # إخراج
    import io
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return send_file(buf, mimetype='image/png', as_attachment=False, download_name=f'classroom_{classroom_id}_card.png')

@exam_bp.route('/public/classrooms')
def public_classrooms():
    """إرجاع الفصول التي لديها جداول امتحانات فعلية (واحد على الأقل)."""
    classes = (
        db.session.query(Classroom)
        .join(ExamSchedule, ExamSchedule.classroom_id == Classroom.id)
        .group_by(Classroom.id)
        .order_by(Classroom.name.asc())
        .all()
    )
    return jsonify({
        "success": True,
        "classrooms": [{"id": c.id, "name": c.name} for c in classes]
    })

# ---------- Public Results (landing for parents/students) ----------
@exam_bp.route('/public/results')
def public_results_home():
    """صفحة عامة للاستعلام عن النتائج (اختبارات/امتحانات) بتصميم عصري."""
    settings = SchoolSettings.get_cached()
    # Preload levels list from classrooms to render options server-side
    levels_rows = (
        db.session.query(Classroom.grade)
        .distinct()
        .order_by(Classroom.grade.asc())
        .all()
    )
    levels_list = [row[0] for row in levels_rows if row and row[0]]
    # Build classrooms grouped by level (grade)
    cls_rows = db.session.query(Classroom.id, Classroom.name, Classroom.grade).order_by(Classroom.grade.asc(), Classroom.name.asc()).all()
    classrooms_by_level = {}
    for cid, cname, cgrade in cls_rows:
        if not cgrade:
            continue
        classrooms_by_level.setdefault(cgrade, []).append({"id": cid, "name": cname})
    return render_template(
        'exam/results_public.html',
        settings=settings,
        levels_list=levels_list,
        classrooms_by_level=classrooms_by_level,
    )

# ---------- Exam correction (admin) ----------
def _resolve_current_teacher():
    """حاول إيجاد كيان المدرس المرتبط بالمستخدم الحالي عبر البريد أو صيغة اسم المستخدم teacher{number}."""
    try:
        # ربط بالبريد
        t = Teacher.query.filter(Teacher.email == current_user.email).first()
        if t:
            return t
        # teacher{number}
        import re
        m = re.match(r'^teacher(\w+)$', current_user.username or '')
        if m:
            return Teacher.query.filter(Teacher.teacher_number == m.group(1)).first()
    except Exception:
        pass
    return None

def _ensure_can_correct(exam: ExamSchedule):
    """تحقق صلاحية المستخدم لتصحيح/تعديل درجات هذا الامتحان."""
    # المدير: حر
    if getattr(current_user, 'role', None) == 'admin':
        return True, None
    # المدرس: يجب أن يكون صاحب الامتحان
    if getattr(current_user, 'role', None) == 'teacher':
        t = _resolve_current_teacher()
        if t and exam and exam.teacher_id == t.id:
            return True, None
        return False, 'ليست لديك صلاحية لتصحيح هذا الامتحان (ليس من موادك)'
    # غير ذلك
    return False, 'ليست لديك صلاحية الوصول'
@exam_bp.route('/admin_correction/<int:exam_id>', endpoint='admin_correction_modal')
@login_required
def correction_modal2(exam_id):
    """إرجاع HTML لمودال تصحيح درجات امتحان مادة لفصل محدد."""
    exam = ExamSchedule.query.get_or_404(exam_id)
    allowed, msg = _ensure_can_correct(exam)
    if not allowed:
        return jsonify({"success": False, "message": msg or 'غير مسموح'}), 403
    # جلب الطلبة في الفصل
    students = Student.query.filter_by(classroom_id=exam.classroom_id).order_by(Student.name.asc()).all()
    # جلب درجات موجودة لهذا الامتحان للفصل لتعبئة مسبقة
    existing_grades = Grade.query.filter_by(exam_schedule_id=exam.id).all()
    by_student = {g.student_id: g for g in existing_grades}
    settings = SchoolSettings.get_cached()
    proctor_name = getattr(exam, 'proctor_name', None)
    return render_template(
        'exam/_correction_modal.html',
        exam=exam,
        students=students,
        by_student=by_student,
        settings=settings,
        proctor_name=proctor_name,
    )


@exam_bp.route('/admin_save_results/<int:exam_id>', methods=['POST'], endpoint='admin_save_results')
@login_required
def save_results2(exam_id):
    """حفظ نتائج الطلاب لهذا الامتحان. ينشئ/يحدّث صفوف StudentResult ويجعل حالة الامتحان 'مصحح'."""
    exam = ExamSchedule.query.get_or_404(exam_id)
    allowed, msg = _ensure_can_correct(exam)
    if not allowed:
        return jsonify({"success": False, "message": msg or 'غير مسموح'}), 403
    data = request.get_json(silent=True) or {}
    rows = data.get('results') or []
    if not isinstance(rows, list):
        return jsonify({"success": False, "message": "تنسيق غير صالح"}), 400

    created = 0
    updated = 0
    for row in rows:
        try:
            sid = int(row.get('student_id'))
        except Exception:
            continue
        try:
            score_val = row.get('score')
            if score_val in (None, ""):
                continue
            score = float(score_val)
        except Exception:
            continue
        # احفظ النتيجة في StudentResult (مفتاح منطقي: student_id + subject + term)
        subject_name = exam.subject.name if exam.subject else ''
        term = data.get('term') or None
        notes = row.get('notes') or None
        existing = StudentResult.query.filter_by(student_id=sid, subject=subject_name, term=term).first()
        if existing:
            existing.score = score
            existing.notes = notes
            updated += 1
        else:
            sr = StudentResult(student_id=sid, subject=subject_name, score=score, term=term, notes=notes)
            db.session.add(sr)
            created += 1

    # جعل حالة الامتحان مصحح بعد الإدخال
    exam.status = 'مصحح'
    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": str(e)}), 500

    return jsonify({"success": True, "created": created, "updated": updated})

@exam_bp.route('/admin_save_test_results/<int:exam_id>', methods=['POST'], endpoint='admin_save_test_results')
@login_required
def save_test_results(exam_id):
    """حفظ نتائج الطلاب لاختبار (Test/Quiz). تُحفَظ في جدول Grade، وتُجعل حالة الامتحان 'مصحح'."""
    exam = ExamSchedule.query.get_or_404(exam_id)
    allowed, msg = _ensure_can_correct(exam)
    if not allowed:
        return jsonify({"success": False, "message": msg or 'غير مسموح'}), 403
    data = request.get_json(silent=True) or {}
    rows = data.get('results') or []
    if not isinstance(rows, list):
        return jsonify({"success": False, "message": "تنسيق غير صالح"}), 400

    # حدود الدرجات من الامتحان
    min_mark = float(exam.min_mark) if exam.min_mark is not None else None
    max_mark = float(exam.max_mark) if exam.max_mark is not None else None

    created = 0
    updated = 0
    for row in rows:
        try:
            sid = int(row.get('student_id'))
        except Exception:
            continue
        try:
            score_val = row.get('score')
            if score_val in (None, ""):
                continue
            score = float(score_val)
        except Exception:
            continue

        grade = Grade.query.filter_by(exam_schedule_id=exam.id, student_id=sid).first()
        if not grade:
            grade = Grade(
                student_id=sid,
                classroom_id=exam.classroom_id,
                subject_id=exam.subject_id,
                exam_schedule_id=exam.id,
                teacher_id=exam.teacher_id,
                score=score,
                max_score=max_mark if max_mark is not None else 100.0,
                min_required=min_mark,
            )
            if min_mark is not None:
                grade.pass_status = 'ناجح' if score >= min_mark else 'راسب'
            grade.evaluation = None
            db.session.add(grade)
            created += 1
        else:
            grade.score = score
            grade.max_score = max_mark if max_mark is not None else grade.max_score
            grade.min_required = min_mark
            if min_mark is not None:
                grade.pass_status = 'ناجح' if score >= min_mark else 'راسب'
            updated += 1

    exam.status = 'مصحح'
    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": str(e)}), 500

    return jsonify({"success": True, "created": created, "updated": updated})

@exam_bp.route('/public/levels')
def public_levels():
    """إرجاع قائمة المستويات (الصفوف) المميزة من الفصول."""
    levels_rows = (
        db.session.query(Classroom.grade)
        .distinct()
        .order_by(Classroom.grade.asc())
        .all()
    )
    levels = [row[0] for row in levels_rows if row and row[0]]
    return jsonify({"success": True, "levels": levels})

@exam_bp.route('/public/classrooms_by_level')
def public_classrooms_by_level():
    """إرجاع فصول مستوى محدد"""
    level = (request.args.get('level') or '').strip()
    if not level:
        return jsonify({"success": False, "message": "level مطلوب"}), 400
    classes = Classroom.query.filter_by(grade=level).order_by(Classroom.name.asc()).all()
    return jsonify({
        "success": True,
        "classrooms": [{"id": c.id, "name": c.name} for c in classes]
    })

def _compute_public_status(e: ExamSchedule):
    """منفعة لحساب حالة الامتحان/الاختبار للعرض العام مع اعتبار الدرجات المقفلة = مصحح"""
    try:
        now = datetime.utcnow()
        start_dt = datetime.combine(e.exam_date, e.start_time) if e.exam_date and e.start_time else None
        end_dt = datetime.combine(e.exam_date, e.end_time) if e.exam_date and e.end_time else None
        # يعتبر مصححاً إذا وُجدت أي درجات محفوظة لهذا الاختبار/الامتحان
        corrected = Grade.query.filter(Grade.exam_schedule_id == e.id).count() > 0
        if corrected:
            return 'مصحح'
        if end_dt and end_dt < now:
            return 'ممتحن'
        if start_dt and end_dt and (start_dt <= now < end_dt):
            return 'جاري'
        return 'مجدول'
    except Exception:
        return 'مجدول'

@exam_bp.route('/public/tests_by_classroom')
def public_tests_by_classroom():
    """إرجاع اختبارات/امتحانات الفصل على شكل بطاقات؛ نحدد القابل للنقر فقط إذا كان 'مصحح'"""
    classroom_id = request.args.get('classroom_id', type=int)
    if not classroom_id:
        return jsonify({"success": False, "message": "classroom_id مطلوب"}), 400

    exams = (
        ExamSchedule.query
        .filter_by(classroom_id=classroom_id)
        .order_by(ExamSchedule.exam_date.desc(), ExamSchedule.start_time.desc())
        .all()
    )

    def is_test_like(e: ExamSchedule):
        et = (e.exam_type or '').strip()
        name = (e.name or '').strip()
        return ('اختبار' in et) or ('Test' in et) or ('quiz' in et.lower()) or ('اختبار' in name)

    payload = []
    for e in exams:
        status = _compute_public_status(e)
        # Only include corrected tests (with results)
        if status != 'مصحح' or not is_test_like(e):
            continue
        payload.append({
            'id': e.id,
            'name': e.name,
            'subject': e.subject.name if e.subject else '',
            'date': e.exam_date.strftime('%Y-%m-%d') if e.exam_date else None,
            'status': status,
            'is_test': True,
            'selectable': True
        })

    return jsonify({"success": True, "tests": payload})

@exam_bp.route('/public/classroom_exams')
def public_classroom_exams():
    """واجهة عامة مشابهة لـ /api/classroom_exams بدون اشتراط تسجيل الدخول."""
    import re
    classroom_id = request.args.get('classroom_id', type=int)
    if not classroom_id:
        return jsonify({"success": False, "message": "classroom_id مطلوب"}), 400

    exams = ExamSchedule.query.filter_by(classroom_id=classroom_id).all()

    def parse_day_period(notes_text):
        """استخراج اليوم والحصة من النص"""
        if not notes_text:
            return None, None
        # البحث عن نمط: "اليوم: السبت | الحصة: 1"
        day_match = re.search(r'اليوم:\s*([^\|]+)', notes_text)
        period_match = re.search(r'الحصة:\s*(\d+)', notes_text)
        day = day_match.group(1).strip() if day_match else None
        period = int(period_match.group(1)) if period_match else None
        return day, period

    def auto_derive_day_period(exam_date, start_time):
        """اشتقاق تلقائي لليوم والحصة من التاريخ والوقت"""
        if not exam_date or not start_time:
            return None, None
        
        # تحويل اليوم إلى عربي
        weekday = exam_date.weekday()  # 0=Monday, 6=Sunday
        days_map = {
            5: 'السبت',    # Saturday
            6: 'الأحد',    # Sunday  
            0: 'الاثنين',  # Monday
            1: 'الثلاثاء', # Tuesday
            2: 'الأربعاء', # Wednesday
            3: 'الخميس',  # Thursday
            4: 'الجمعة'   # Friday
        }
        day_name = days_map.get(weekday)
        
        # تحديد الحصة من الوقت (خريطة افتراضية)
        hour = start_time.hour
        minute = start_time.minute
        time_minutes = hour * 60 + minute
        
        # خريطة الحصص (يمكن تعديلها حسب المدرسة)
        periods = [
            (8*60, 8*60+45, 1),      # 08:00-08:45 الحصة 1
            (8*60+50, 9*60+35, 2),   # 08:50-09:35 الحصة 2
            (9*60+40, 10*60+25, 3),  # 09:40-10:25 الحصة 3
            (10*60+45, 11*60+30, 4), # 10:45-11:30 الحصة 4
            (11*60+35, 12*60+20, 5), # 11:35-12:20 الحصة 5
            (12*60+25, 13*60+10, 6), # 12:25-13:10 الحصة 6
            (13*60+15, 14*60, 7),    # 13:15-14:00 الحصة 7
            (14*60+5, 14*60+50, 8),  # 14:05-14:50 الحصة 8
        ]
        
        period_num = None
        for start_min, end_min, period in periods:
            if start_min <= time_minutes <= end_min:
                period_num = period
                break
        
        return day_name, period_num

    now = datetime.utcnow()
    today_str = now.strftime('%Y-%m-%d')

    def compute_status(e: ExamSchedule):
        try:
            date_str = e.exam_date.strftime('%Y-%m-%d') if e.exam_date else None
            start_dt = datetime.combine(e.exam_date, e.start_time) if e.exam_date and e.start_time else None
            end_dt = datetime.combine(e.exam_date, e.end_time) if e.exam_date and e.end_time else None
            corrected = Grade.query.filter(Grade.exam_schedule_id == e.id).count() > 0
            if corrected:
                return 'مصحح'
            if end_dt and end_dt < now:
                return 'ممتحن'
            if date_str == today_str and start_dt and end_dt and (start_dt <= now < end_dt):
                return 'جاري'
            return 'مجدول'
        except Exception:
            return 'مجدول'

    payload = []
    for e in exams:
        day, period = parse_day_period(e.notes or '')
        status = compute_status(e)
        payload.append({
            'id': e.id,
            'name': e.name,
            'subject_name': e.subject.name if e.subject else '',
            'classroom_name': e.classroom.name if e.classroom else '',
            'day': day,
            'period': period,
            'exam_date': e.exam_date.strftime('%Y-%m-%d') if e.exam_date else None,
            'start_time': e.start_time.strftime('%H:%M') if e.start_time else None,
            'end_time': e.end_time.strftime('%H:%M') if e.end_time else None,
            'room': e.exam_room,
            'status': status,
            'min_mark': e.min_mark,
            'max_mark': e.max_mark
        })

    return jsonify({"success": True, "exams": payload})

@exam_bp.route('/list')
@login_required
def exam_list():
    """قائمة جداول الامتحانات مع البحث والفلترة"""
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    # بناء الاستعلام الأساسي
    query = ExamSchedule.query
    
    # البحث النصي
    search = request.args.get('search', '').strip()
    if search:
        query = query.join(Subject).join(Classroom).join(Teacher).filter(
            or_(
                ExamSchedule.name.contains(search),
                Subject.name.contains(search),
                Classroom.name.contains(search),
                Teacher.name.contains(search)
            )
        )
    
    # فلترة بالحالة
    status_filter = request.args.get('status', '')
    if status_filter:
        query = query.filter(ExamSchedule.status == status_filter)
    
    # فلترة بالفصل
    classroom_filter = request.args.get('classroom_id', '', type=int)
    if classroom_filter:
        query = query.filter(ExamSchedule.classroom_id == classroom_filter)
    
    # فلترة بالمادة
    subject_filter = request.args.get('subject_id', '', type=int)
    if subject_filter:
        query = query.filter(ExamSchedule.subject_id == subject_filter)
    
    # فلترة بتاريخ الإضافة
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')
    if date_from:
        try:
            date_from_obj = datetime.strptime(date_from, '%Y-%m-%d').date()
            query = query.filter(ExamSchedule.created_at >= date_from_obj)
        except ValueError:
            pass
    if date_to:
        try:
            date_to_obj = datetime.strptime(date_to, '%Y-%m-%d').date()
            query = query.filter(ExamSchedule.created_at <= date_to_obj)
        except ValueError:
            pass
    
    # فلترة بتاريخ الامتحان
    exam_date_from = request.args.get('exam_date_from', '')
    exam_date_to = request.args.get('exam_date_to', '')
    if exam_date_from:
        try:
            exam_date_from_obj = datetime.strptime(exam_date_from, '%Y-%m-%d').date()
            query = query.filter(ExamSchedule.exam_date >= exam_date_from_obj)
        except ValueError:
            pass
    if exam_date_to:
        try:
            exam_date_to_obj = datetime.strptime(exam_date_to, '%Y-%m-%d').date()
            query = query.filter(ExamSchedule.exam_date <= exam_date_to_obj)
        except ValueError:
            pass
    
    # الترتيب
    sort_by = request.args.get('sort', 'exam_date')
    if sort_by == 'name':
        query = query.order_by(ExamSchedule.name)
    elif sort_by == 'created_at':
        query = query.order_by(ExamSchedule.created_at.desc())
    else:  # exam_date
        query = query.order_by(ExamSchedule.exam_date, ExamSchedule.start_time)
    
    # التصفح
    exams = query.paginate(page=page, per_page=per_page, error_out=False)
    
    # بيانات للفلاتر
    subjects = Subject.query.all()
    classrooms = Classroom.query.all()
    statuses = ['مجدول', 'جاري', 'منتهي', 'ملغي']
    
    return render_template('exam/list.html',
                         exams=exams,
                         subjects=subjects,
                         classrooms=classrooms,
                         statuses=statuses,
                         search=search,
                         status_filter=status_filter,
                         classroom_filter=classroom_filter,
                         subject_filter=subject_filter,
                         date_from=date_from,
                         date_to=date_to,
                         exam_date_from=exam_date_from,
                         exam_date_to=exam_date_to,
                         sort_by=sort_by)

@exam_bp.route('/add', methods=['GET', 'POST'])
@login_required
def add_exam():
    """إضافة جدول امتحان جديد"""
    if request.method == 'POST':
        try:
            # استلام البيانات من النموذج
            name = request.form.get('name')
            subject_id = request.form.get('subject_id', type=int)
            classroom_id = request.form.get('classroom_id', type=int)
            teacher_id = request.form.get('teacher_id', type=int)
            exam_date = datetime.strptime(request.form.get('exam_date'), '%Y-%m-%d').date()
            start_time = datetime.strptime(request.form.get('start_time'), '%H:%M').time()
            end_time = datetime.strptime(request.form.get('end_time'), '%H:%M').time()
            exam_room = request.form.get('exam_room')
            exam_type = request.form.get('exam_type', 'تجريبي')
            status = request.form.get('status', 'مجدول')
            syllabus = request.form.get('syllabus', '')
            allowed_materials = request.form.get('allowed_materials', '')
            notes = request.form.get('notes', '')
            # درجات اختيارية
            min_mark_val = request.form.get('min_mark')
            max_mark_val = request.form.get('max_mark')
            min_mark = float(min_mark_val) if (min_mark_val is not None and str(min_mark_val).strip() != '') else None
            max_mark = float(max_mark_val) if (max_mark_val is not None and str(max_mark_val).strip() != '') else None
            
            # التحقق من صحة الأوقات
            if end_time <= start_time:
                flash('خطأ: وقت البداية يجب أن يكون أقل من وقت النهاية', 'error')
                # إعادة تحميل الصفحة مع البيانات
                subjects = Subject.query.all()
                classrooms = Classroom.query.all()
                teachers = Teacher.query.all()  # جلب جميع المدرسين من قاعدة البيانات
                return render_template('exam/add.html', 
                                     subjects=subjects, 
                                     classrooms=classrooms, 
                                     teachers=teachers,
                                     form_data=request.form)
            
            # التحقق من صحة الدرجات
            if (min_mark is not None and max_mark is not None) and (max_mark < min_mark):
                flash('خطأ: الدرجة الكبرى يجب أن تكون أكبر من أو تساوي الدرجة الصغرى', 'error')
                subjects = Subject.query.all()
                classrooms = Classroom.query.all()
                teachers = Teacher.query.all()  # جلب جميع المدرسين من قاعدة البيانات
                return render_template('exam/add.html', 
                                     subjects=subjects, 
                                     classrooms=classrooms, 
                                     teachers=teachers,
                                     form_data=request.form)

            # حساب مدة الامتحان بالدقائق
            start_datetime = datetime.combine(exam_date, start_time)
            end_datetime = datetime.combine(exam_date, end_time)
            duration_minutes = int((end_datetime - start_datetime).total_seconds() / 60)
            
            # التحقق من التعارضات
            conflicts = check_conflicts(classroom_id, teacher_id, exam_date, start_time, end_time)
            if conflicts:
                flash(f'تعارض في الجدول: {conflicts}', 'warning')
                # إعادة تحميل الصفحة مع البيانات
                subjects = Subject.query.all()
                classrooms = Classroom.query.all()
                teachers = Teacher.query.all()  # جلب جميع المدرسين من قاعدة البيانات
                return render_template('exam/add.html', 
                                     subjects=subjects, 
                                     classrooms=classrooms, 
                                     teachers=teachers,
                                     form_data=request.form)
            
            # إنشاء جدول امتحان جديد
            exam = ExamSchedule(
                name=name,
                subject_id=subject_id,
                classroom_id=classroom_id,
                teacher_id=teacher_id,
                exam_date=exam_date,
                start_time=start_time,
                end_time=end_time,
                duration_minutes=duration_minutes,
                exam_room=exam_room,
                exam_type=exam_type,
                status=status,
                syllabus=syllabus,
                allowed_materials=allowed_materials,
                notes=notes,
                min_mark=min_mark if min_mark is not None else 0.0,
                max_mark=max_mark if max_mark is not None else 100.0,
                created_by=current_user.id
            )
            
            db.session.add(exam)
            db.session.commit()
            
            # تسجيل الإضافة في السجل
            log_exam_change(exam.id, 'إضافة', {}, exam.to_dict(), current_user.id)
            
            flash('تم إضافة جدول الامتحان بنجاح', 'success')
            return redirect(url_for('exam.view_exam', exam_id=exam.id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'حدث خطأ: {str(e)}', 'error')
    
    # عرض نموذج الإضافة
    subjects = Subject.query.all()
    classrooms = Classroom.query.all()
    teachers = Teacher.query.all()  # جلب جميع المدرسين من قاعدة البيانات
    
    return render_template('exam/add.html', 
                         subjects=subjects, 
                         classrooms=classrooms, 
                         teachers=teachers)

@exam_bp.route('/add_test', methods=['GET', 'POST'])
@login_required
def add_test():
    """إضافة جدول اختبار مبسط بفئة نوع 'جدول اختبار' وحالة افتراضية 'مجدول'"""
    if request.method == 'POST':
        try:
            subject_id = request.form.get('subject_id', type=int)
            classroom_id = request.form.get('classroom_id', type=int)
            exam_date = datetime.strptime(request.form.get('exam_date'), '%Y-%m-%d').date()
            start_time = datetime.strptime(request.form.get('start_time'), '%H:%M').time()
            end_time = datetime.strptime(request.form.get('end_time'), '%H:%M').time()
            # اختياري: تعيين اسم تلقائي إن لم يُرسل
            name = (request.form.get('name') or '').strip()
            if not name:
                subj = Subject.query.get(subject_id)
                cls = Classroom.query.get(classroom_id)
                name = f"اختبار {subj.name if subj else ''} - {cls.name if cls else ''}"
            # حقول إضافية اختيارية
            teacher_id = request.form.get('teacher_id', type=int)
            exam_room = (request.form.get('exam_room') or '').strip() or 'قاعة رئيسية'
            notes = (request.form.get('notes') or '').strip()
            # تحقق من وجود المادة والفصل والمدرس
            if not subject_id or not classroom_id:
                flash('يرجى اختيار المادة والفصل', 'error')
                subjects = Subject.query.all()
                classrooms = Classroom.query.all()
                teachers = Teacher.query.all()
                return render_template('exam/add_test.html', subjects=subjects, classrooms=classrooms, teachers=teachers, form_data=request.form)
            if not teacher_id:
                flash('يرجى اختيار المدرس المراقب', 'error')
                subjects = Subject.query.all()
                classrooms = Classroom.query.all()
                teachers = Teacher.query.all()
                return render_template('exam/add_test.html', subjects=subjects, classrooms=classrooms, teachers=teachers, form_data=request.form)
            # الدرجات (اختياريان ولكن إن أُدخلا يجب تحقق الصحة)
            min_mark_val = request.form.get('min_mark')
            max_mark_val = request.form.get('max_mark')
            min_mark = float(min_mark_val) if (min_mark_val is not None and str(min_mark_val).strip() != '') else None
            max_mark = float(max_mark_val) if (max_mark_val is not None and str(max_mark_val).strip() != '') else None

            # التحقق من الدرجات مطلوبة
            if min_mark is None or max_mark is None:
                flash('يرجى إدخال الدرجة الصغرى والدرجة الكبرى للاختبار', 'error')
                subjects = Subject.query.all()
                classrooms = Classroom.query.all()
                teachers = Teacher.query.all()
                return render_template('exam/add_test.html', subjects=subjects, classrooms=classrooms, teachers=teachers, form_data=request.form)

            # التحقق من صحة الأوقات
            if end_time <= start_time:
                flash('خطأ: وقت البداية يجب أن يكون أقل من وقت النهاية', 'error')
                subjects = Subject.query.all()
                classrooms = Classroom.query.all()
                teachers = Teacher.query.all()
                return render_template('exam/add_test.html', subjects=subjects, classrooms=classrooms, teachers=teachers, form_data=request.form)

            # حساب المدة
            duration_minutes = int((datetime.combine(exam_date, end_time) - datetime.combine(exam_date, start_time)).total_seconds() / 60)

            # التحقق من صحة الدرجات
            if (min_mark is not None and max_mark is not None) and (max_mark < min_mark):
                flash('خطأ: الدرجة الكبرى يجب أن تكون أكبر من أو تساوي الدرجة الصغرى', 'error')
                subjects = Subject.query.all()
                classrooms = Classroom.query.all()
                teachers = Teacher.query.all()
                return render_template('exam/add_test.html', subjects=subjects, classrooms=classrooms, teachers=teachers, form_data=request.form)

            # التحقق من التعارضات
            conflicts = check_conflicts(classroom_id, teacher_id, exam_date, start_time, end_time)
            if conflicts:
                flash(f'تعارض في الجدول: {conflicts}', 'warning')
                subjects = Subject.query.all()
                classrooms = Classroom.query.all()
                teachers = Teacher.query.all()
                return render_template('exam/add_test.html', subjects=subjects, classrooms=classrooms, teachers=teachers, form_data=request.form)

            exam = ExamSchedule(
                name=name,
                subject_id=subject_id,
                classroom_id=classroom_id,
                teacher_id=teacher_id,
                exam_date=exam_date,
                start_time=start_time,
                end_time=end_time,
                duration_minutes=duration_minutes,
                exam_room=exam_room,
                exam_type='جدول اختبار',
                is_test=True,
                status='مجدول',
                notes=notes,
                min_mark=min_mark,
                max_mark=max_mark,
                created_by=current_user.id
            )
            db.session.add(exam)
            # احصل على رقم الامتحان قبل إنشاء سجل الاختبار الموازي
            db.session.flush()
            # أنشئ سجل في جدول جداول الاختبارات
            ts = TestSchedule(
                name=name,
                exam_schedule_id=exam.id,
                subject_id=subject_id,
                classroom_id=classroom_id,
                teacher_id=teacher_id,
                exam_date=exam_date,
                start_time=start_time,
                end_time=end_time,
                status='مجدول',
            )
            db.session.add(ts)
            db.session.commit()
            log_exam_change(exam.id, 'إضافة', {}, exam.to_dict(), current_user.id)
            flash('تم إضافة جدول الاختبار بنجاح', 'success')
            return redirect(url_for('exam.view_exam', exam_id=exam.id))
        except Exception as e:
            db.session.rollback()
            flash(f'حدث خطأ: {str(e)}', 'error')

    subjects = Subject.query.all()
    classrooms = Classroom.query.all()
    teachers = Teacher.query.all()
    return render_template('exam/add_test.html', subjects=subjects, classrooms=classrooms, teachers=teachers)

@exam_bp.route('/add_timetable', methods=['GET', 'POST'])
@login_required
def add_exam_timetable():
    """إنشاء جدول امتحان للفصل عبر شبكة حصص قابلة للتخصيص."""
    if request.method == 'POST':
        try:
            classroom_id = request.form.get('classroom_id', type=int)
            base_name = (request.form.get('name') or '').strip()
            if not classroom_id:
                flash('يرجى اختيار الفصل', 'error')
                return redirect(url_for('exam.add_exam_timetable'))

            # اجمع كل الخانات المرسلة schedule[day][period]
            created_ids = []
            for key, val in request.form.items():
                if not key.startswith('schedule['):
                    continue
                # val هو JSON يحتوي subject_id, exam_date, start_time, end_time, min_mark, max_mark, exam_room, day, period
                try:
                    import json
                    payload = json.loads(val or '{}')
                except Exception:
                    payload = {}

                subject_id = payload.get('subject_id')
                exam_date_str = (payload.get('exam_date') or '').strip()
                start_time_str = (payload.get('start_time') or '').strip()
                end_time_str = (payload.get('end_time') or '').strip()
                min_mark_val = payload.get('min_mark')
                max_mark_val = payload.get('max_mark')
                exam_room = (payload.get('exam_room') or '').strip() or 'قاعة رئيسية'
                day = payload.get('day')
                period = payload.get('period')

                if not subject_id:
                    continue  # خانة غير مستخدمة
                if not (exam_date_str and start_time_str and end_time_str):
                    # تجاهل الخانة إن لم تُحدد الأوقات/التاريخ
                    continue

                try:
                    exam_date = datetime.strptime(exam_date_str, '%Y-%m-%d').date()
                    start_time = datetime.strptime(start_time_str, '%H:%M').time()
                    end_time = datetime.strptime(end_time_str, '%H:%M').time()
                except Exception:
                    # تجاهل الخانات غير الصالحة
                    continue

                if end_time <= start_time:
                    # تجاهل خانة بتوقيت غير صحيح
                    continue

                # حساب المدة بالدقائق
                duration_minutes = int((datetime.combine(exam_date, end_time) - datetime.combine(exam_date, start_time)).total_seconds() / 60)

                # الدرجات
                try:
                    min_mark = float(min_mark_val) if (min_mark_val is not None and str(min_mark_val).strip() != '') else None
                except Exception:
                    min_mark = None
                try:
                    max_mark = float(max_mark_val) if (max_mark_val is not None and str(max_mark_val).strip() != '') else None
                except Exception:
                    max_mark = None

                # اختر مدرسًا للمادة (إن وُجد)
                teacher_id = None
                try:
                    subj = Subject.query.get(int(subject_id))
                    if subj and getattr(subj, 'teachers', None):
                        # اختر أي معلم مرتبط بالمادة (يمكن تحسينه لتصفية حسب الفصل لاحقًا)
                        t = next(iter(subj.teachers), None)
                        if t:
                            teacher_id = t.id
                except Exception:
                    pass

                # اسم افتراضي لكل خانة إن لم يُحدد اسم عام
                name = base_name or f"امتحان مادة {Subject.query.get(subject_id).name if Subject.query.get(subject_id) else ''} - {day or ''} الحصة {period or ''}"

                exam = ExamSchedule(
                    name=name,
                    subject_id=subject_id,
                    classroom_id=classroom_id,
                    teacher_id=teacher_id or Teacher.query.first().id,  # احتياط: أول مدرس
                    exam_date=exam_date,
                    start_time=start_time,
                    end_time=end_time,
                    duration_minutes=duration_minutes,
                    exam_room=exam_room,
                    exam_type='امتحان',
                    is_test=False,
                    status='مجدول',
                    notes=f"اليوم: {day} | الحصة: {period}",
                    min_mark=min_mark if min_mark is not None else 0.0,
                    max_mark=max_mark if max_mark is not None else 100.0,
                    created_by=current_user.id
                )
                db.session.add(exam)
                db.session.flush()  # احصل على ID قبل الإشعار
                created_ids.append(exam.id)

            if not created_ids:
                flash('لم يتم تحديد أي حصص صالحة للحفظ. يرجى ملء المواد والأوقات.', 'warning')
                return redirect(url_for('exam.add_exam_timetable'))

            db.session.commit()

            # سجل التغيير لكل عنصر
            for eid in created_ids:
                try:
                    ex = ExamSchedule.query.get(eid)
                    log_exam_change(ex.id, 'إضافة', {}, ex.to_dict(), current_user.id)
                except Exception:
                    pass

            # إرسال إشعارات للمدرسين المرتبطين بالمادة (محاولة مطابقة User عبر البريد الإلكتروني)
            try:
                NotificationService.ensure_type('exam_scheduled', name_ar='تمت جدولة امتحان', description='إشعار بجدولة امتحان لمادتك', color='#6366f1', icon='fas fa-calendar-check')
                for eid in created_ids:
                    ex = ExamSchedule.query.get(eid)
                    teacher = Teacher.query.get(ex.teacher_id) if ex.teacher_id else None
                    view_url = url_for('exam.view_exam', exam_id=ex.id)
                    title = f"تمت جدولة امتحان لمادة {ex.subject.name if ex.subject else ''}"
                    body = f"الفصل: {ex.classroom.name if ex.classroom else ''} | التاريخ: {ex.exam_date} | الوقت: {ex.start_time.strftime('%H:%M')} - {ex.end_time.strftime('%H:%M')}"
                    # إذا أمكن، طابق User بالبريد الإلكتروني للمدرس
                    notified = False
                    if teacher and getattr(teacher, 'email', None):
                        user = User.query.filter_by(email=teacher.email).first()
                        if user:
                            NotificationService.create_notification(
                                type_name='exam_scheduled',
                                recipient_id=user.id,
                                title=title,
                                body=body,
                                url=view_url,
                                sender_id=current_user.id,
                                data={'exam_id': ex.id}
                            )
                            notified = True
                    if not notified:
                        # إرسال كإشعار لوحة إدارة للمدراء كنسخة احتياطية
                        NotificationService.notify_admin_panel(title=title, body=body, url=view_url)
            except Exception as ne:
                current_app.logger.error(f'Exam schedule notifications failed: {ne}')

            flash('تم حفظ جدول الامتحان للفصل بنجاح', 'success')
            return redirect(url_for('exam.exam_list'))

        except Exception as e:
            db.session.rollback()
            flash(f'حدث خطأ أثناء الحفظ: {str(e)}', 'error')
            return redirect(url_for('exam.add_exam_timetable'))

    # GET
    subjects = Subject.query.all()
    classrooms = Classroom.query.all()
    return render_template('exam/add_timetable.html', subjects=subjects, classrooms=classrooms)

@exam_bp.route('/edit/<int:exam_id>', methods=['GET', 'POST'])
@login_required
def edit_exam(exam_id):
    """تعديل جدول امتحان"""
    exam = ExamSchedule.query.get_or_404(exam_id)
    
    if request.method == 'POST':
        try:
            # حفظ البيانات القديمة للسجل
            old_data = exam.to_dict()
            
            # تحديث البيانات
            exam.name = request.form.get('name', '').strip()
            exam.subject_id = request.form.get('subject_id', type=int)
            exam.classroom_id = request.form.get('classroom_id', type=int)
            exam.teacher_id = request.form.get('teacher_id', type=int)
            exam.exam_date = datetime.strptime(request.form.get('exam_date'), '%Y-%m-%d').date()
            exam.start_time = datetime.strptime(request.form.get('start_time'), '%H:%M').time()
            exam.end_time = datetime.strptime(request.form.get('end_time'), '%H:%M').time()
            exam.exam_room = request.form.get('exam_room', '').strip()
            exam.exam_type = request.form.get('exam_type', 'تحريري')
            exam.status = request.form.get('status', 'مجدول')
            exam.syllabus = request.form.get('syllabus', '').strip()
            exam.allowed_materials = request.form.get('allowed_materials', '').strip()
            exam.notes = request.form.get('notes', '').strip()
            
            # حساب مدة الامتحان بالدقائق
            start_datetime = datetime.combine(exam.exam_date, exam.start_time)
            end_datetime = datetime.combine(exam.exam_date, exam.end_time)
            exam.duration_minutes = int((end_datetime - start_datetime).total_seconds() / 60)
            
            # التحقق من صحة الأوقات
            if exam.end_time <= exam.start_time:
                flash('خطأ: وقت البداية يجب أن يكون أقل من وقت النهاية', 'error')
                # إعادة تحميل الصفحة مع البيانات
                subjects = Subject.query.all()
                classrooms = Classroom.query.all()
                teachers = Teacher.query.all()
                exam_types = ['تحريري', 'شفهي', 'عملي', 'مشروع']
                statuses = ['مجدول', 'جاري', 'منتهي', 'ملغي']
                return render_template('exam/edit.html',
                                     exam=exam,
                                     subjects=subjects,
                                     classrooms=classrooms,
                                     teachers=teachers,
                                     exam_types=exam_types,
                                     statuses=statuses)
            
            # التحقق من التعارضات (مع استثناء الامتحان الحالي)
            conflicts = check_conflicts(exam.classroom_id, exam.teacher_id, exam.exam_date, exam.start_time, exam.end_time, exam.id)
            if conflicts:
                flash(f'تعارض في الجدول: {conflicts}', 'warning')
                # إعادة تحميل الصفحة مع البيانات
                subjects = Subject.query.all()
                classrooms = Classroom.query.all()
                teachers = Teacher.query.all()
                exam_types = ['تحريري', 'شفهي', 'عملي', 'مشروع']
                statuses = ['مجدول', 'جاري', 'منتهي', 'ملغي']
                return render_template('exam/edit.html',
                                     exam=exam,
                                     subjects=subjects,
                                     classrooms=classrooms,
                                     teachers=teachers,
                                     exam_types=exam_types,
                                     statuses=statuses)
            
            db.session.commit()
            
            # تسجيل التعديل في السجل
            log_exam_change(exam.id, 'تعديل', old_data, exam.to_dict(), current_user.id)
            
            flash('تم تحديث جدول الامتحان بنجاح', 'success')
            
            # إذا كان الطلب AJAX، إرجاع JSON
            if request.headers.get('Content-Type') == 'application/json' or request.is_json:
                return jsonify({
                    'success': True,
                    'message': 'تم تحديث جدول الامتحان بنجاح',
                    'exam': exam.to_dict(),
                    'calendar_update': True  # إشارة لتحديث التقويم
                })
            
            return redirect(url_for('exam.exam_list'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'حدث خطأ: {str(e)}', 'error')
    
    # GET request - عرض النموذج
    subjects = Subject.query.all()
    classrooms = Classroom.query.all()
    teachers = Teacher.query.all()
    exam_types = ['تحريري', 'شفهي', 'عملي', 'مشروع']
    statuses = ['مجدول', 'جاري', 'منتهي', 'ملغي']
    
    return render_template('exam/edit.html',
                         exam=exam,
                         subjects=subjects,
                         classrooms=classrooms,
                         teachers=teachers,
                         exam_types=exam_types,
                         statuses=statuses)

@exam_bp.route('/view/<int:exam_id>')
@login_required
def view_exam(exam_id):
    """عرض تفاصيل جدول امتحان"""
    exam = ExamSchedule.query.get_or_404(exam_id)
    history = ExamScheduleHistory.query.filter_by(exam_schedule_id=exam_id).order_by(ExamScheduleHistory.changed_at.desc()).all()
    settings = SchoolSettings.get_cached()
    # ملخص الدرجات
    grades = Grade.query.filter_by(exam_schedule_id=exam_id).all()
    summary = {
        'count': len(grades),
        'avg': None,
        'min': None,
        'max': None,
        'pass_count': 0,
        'fail_count': 0,
    }
    if grades:
        scores = [g.score for g in grades if g.score is not None]
        if scores:
            summary['avg'] = round(sum(scores) / len(scores), 2)
            summary['min'] = round(min(scores), 2)
            summary['max'] = round(max(scores), 2)
        # حساب النجاح/الرسوب
        for g in grades:
            status = g.pass_status
            if not status:
                # fallback: قارن بـ min_required إن وجدت وإلا 0
                mr = g.min_required if g.min_required is not None else 0.0
                status = 'ناجح' if (g.score or 0) >= mr else 'راسب'
            if status == 'ناجح':
                summary['pass_count'] += 1
            else:
                summary['fail_count'] += 1

    return render_template('exam/view.html', exam=exam, history=history, grade_summary=summary, school_settings=settings)

# عرض عام لجدول الاختبار بدون عناصر الإدارة
@exam_bp.route('/public/view/<int:exam_id>')
def view_exam_public(exam_id):
    exam = ExamSchedule.query.get_or_404(exam_id)
    # في العرض العام لا نعرض الملخص أو السجل
    settings = SchoolSettings.get_cached()
    return render_template('exam/view.html', exam=exam, history=[], grade_summary=None, public_view=True, school_settings=settings)

@exam_bp.route('/view_week/<int:exam_id>')
@login_required
def view_classroom_week(exam_id: int):
    """عرض جدول أسبوعي لامتحانات نفس الفصل حول تاريخ الامتحان المحدد."""
    ex = ExamSchedule.query.get_or_404(exam_id)
    # احسب نطاق أسبوعي حول تاريخ الامتحان (من السبت إلى الخميس)
    from datetime import timedelta
    # اعتمد السبت بداية الأسبوع (weekday(): Monday=0..Sunday=6). نعيد حساب لإخراج السبت=5، الخميس=3 بالنسبة لهذه الدالة، فنستخدم طريقة أبسط: ارجع 6 أيام للأسبوع الكامل ونقتطع السبت-الخميس.
    # سنبني نطاق 6 أيام قبل و 6 بعد ثم نفلتر أيام السبت-الخميس فقط
    start = ex.exam_date - timedelta(days=3)
    end = ex.exam_date + timedelta(days=4)
    exams = ExamSchedule.query.filter(
        ExamSchedule.classroom_id == ex.classroom_id,
        ExamSchedule.exam_date >= start,
        ExamSchedule.exam_date <= end
    ).order_by(ExamSchedule.exam_date.asc(), ExamSchedule.start_time.asc()).all()

    # جهّز خريطة الأيام
    def day_name(d):
        days = ['الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت','الأحد']
        return days[d.weekday()]

    week = {}
    for e in exams:
        dn = day_name(e.exam_date)
        # تجاهل الجمعة إن أردت (حسب أيام التدريس الشائعة)
        # ندرج كل يوم
        week.setdefault(dn, []).append(e)

    # قائمة مرتبة لأيام العرض (السبت إلى الخميس)
    display_order = ['السبت','الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس']
    ordered = [(d, week.get(d, [])) for d in display_order]

    return render_template('exam/timetable_view.html', 
                           base_exam=ex,
                           classroom=ex.classroom,
                           ordered_days=ordered)

@exam_bp.route('/start/<int:exam_id>', methods=['POST'])
@login_required
def start_exam(exam_id):
    """بدء الامتحان: تغيير الحالة إلى يجلس الطلاب الآن"""
    exam = ExamSchedule.query.get_or_404(exam_id)
    old_data = exam.to_dict()
    exam.status = 'يجلس الطلاب الآن'
    exam.updated_at = datetime.utcnow()
    db.session.commit()
    log_exam_change(exam.id, 'تغيير الحالة', old_data, exam.to_dict(), current_user.id)
    return jsonify({'success': True, 'message': 'تم بدء الامتحان (يجلس الطلاب الآن).', 'exam': exam.to_dict()})

@exam_bp.route('/correct/<int:exam_id>', methods=['GET'])
@login_required
def correction_modal(exam_id):
    """إرجاع محتوى نافذة التصحيح المنبثقة"""
    exam = ExamSchedule.query.get_or_404(exam_id)
    classroom = Classroom.query.get(exam.classroom_id)
    students = Student.query.filter_by(classroom_id=exam.classroom_id).order_by(Student.name.asc()).all()
    settings = SchoolSettings.get_or_create()
    existing_count = Grade.query.filter_by(exam_schedule_id=exam.id).count()
    return render_template('exam/correct_modal.html', exam=exam, classroom=classroom, students=students, settings=settings, has_results=(existing_count > 0))

@exam_bp.route('/results/<int:exam_id>', methods=['POST'])
@login_required
def save_results(exam_id):
    """حفظ نتائج الطلاب لهذا الاختبار"""
    exam = ExamSchedule.query.get_or_404(exam_id)
    try:
        data = request.get_json() or {}
        # السماح بالحفظ مرة واحدة فقط لكل امتحان
        existing_count = Grade.query.filter_by(exam_schedule_id=exam.id).count()
        if existing_count > 0:
            return jsonify({'success': False, 'message': 'تم حفظ نتائج هذا الامتحان مسبقًا، لا يمكن الحفظ مرة أخرى.'}), 400
        rows = data.get('results', [])
        # استخدم دائمًا القيم من قاعدة البيانات لضمان الثبات
        min_mark = float(exam.min_mark or 0)
        max_mark = float(exam.max_mark or 100)

        saved = 0
        for row in rows:
            student_id = int(row.get('student_id'))
            score = row.get('score')
            if score is None or str(score).strip() == '':
                continue
            score = float(score)
            # تقدير
            percent = 0.0
            try:
                percent = (score / float(max_mark)) * 100.0 if float(max_mark) > 0 else 0.0
            except Exception:
                percent = 0.0
            if percent >= 90:
                evaluation = 'ممتاز'
            elif percent >= 80:
                evaluation = 'جيد جدًا'
            elif percent >= 70:
                evaluation = 'جيد'
            elif percent >= 60:
                evaluation = 'مقبول'
            else:
                evaluation = 'ضعيف'
            pass_status = 'ناجح' if score >= float(min_mark or 0) else 'راسب'

            # التحقق من وجود سجل سابق لنفس (الطالب، المادة، الامتحان)
            grade = Grade.query.filter_by(
                student_id=student_id,
                subject_id=exam.subject_id,
                exam_schedule_id=exam.id
            ).first()
            if not grade:
                grade = Grade(
                    student_id=student_id,
                    classroom_id=exam.classroom_id,
                    subject_id=exam.subject_id,
                    exam_schedule_id=exam.id,
                    teacher_id=exam.teacher_id or current_user.id,  # احتياط
                    score=score,
                    max_score=float(max_mark),
                    min_required=float(min_mark),
                    pass_status=pass_status,
                    evaluation=evaluation,
                )
                db.session.add(grade)
            else:
                grade.score = score
                grade.max_score = float(max_mark)
                grade.min_required = float(min_mark)
                grade.pass_status = pass_status
                grade.evaluation = evaluation
            saved += 1

        db.session.commit()
        return jsonify({'success': True, 'saved': saved, 'message': 'تم حفظ النتائج بنجاح'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@exam_bp.route('/results', methods=['GET'])
@login_required
def results_index():
    """عرض قائمة نتائج الامتحانات مع خيارات تصفية."""
    # قراءات التصفية من الاستعلام
    date_from_str = request.args.get('date_from')
    date_to_str = request.args.get('date_to')
    classroom_id = request.args.get('classroom_id', type=int)
    grade_val = request.args.get('grade')
    level_val = request.args.get('level')
    search_q = (request.args.get('q') or '').strip()
    sort_by = request.args.get('sort', 'exam_date_desc')

    q = ExamSchedule.query.filter(ExamSchedule.exam_type != 'جدول اختبار')

    # ضم الصف عند الحاجة للفلاتر الخاصة به
    join_classroom = False
    if grade_val or level_val or search_q:
        q = q.join(Classroom, ExamSchedule.classroom_id == Classroom.id)
        join_classroom = True

    # تصفية بالتاريخ (تاريخ الامتحان)
    try:
        if date_from_str:
            df = datetime.strptime(date_from_str, '%Y-%m-%d').date()
            q = q.filter(ExamSchedule.exam_date >= df)
        if date_to_str:
            dt = datetime.strptime(date_to_str, '%Y-%m-%d').date()
            q = q.filter(ExamSchedule.exam_date <= dt)
    except Exception:
        pass

    if classroom_id:
        q = q.filter(ExamSchedule.classroom_id == classroom_id)

    if grade_val:
        if not join_classroom:
            q = q.join(Classroom, ExamSchedule.classroom_id == Classroom.id)
            join_classroom = True
        q = q.filter(Classroom.grade == grade_val)

    if level_val:
        if not join_classroom:
            q = q.join(Classroom, ExamSchedule.classroom_id == Classroom.id)
            join_classroom = True
        # في نموذج Classroom المستوى موجود بالحقل type
        q = q.filter(Classroom.type == level_val)

    # البحث النصي (اسم الامتحان + اسم الفصل + المادة)
    if search_q:
        q = q.join(Subject, ExamSchedule.subject_id == Subject.id)
        q = q.filter(or_(
            ExamSchedule.name.ilike(f"%{search_q}%"),
            Classroom.name.ilike(f"%{search_q}%"),
            Subject.name.ilike(f"%{search_q}%")
        ))

    # الترتيب الأولي على مستوى قاعدة البيانات (تاريخ/اسم/فصل)
    if sort_by == 'name_asc':
        q = q.order_by(ExamSchedule.name.asc())
    elif sort_by == 'name_desc':
        q = q.order_by(ExamSchedule.name.desc())
    elif sort_by == 'classroom_asc':
        q = q.order_by(Classroom.name.asc() if join_classroom else ExamSchedule.classroom_id.asc())
    elif sort_by == 'classroom_desc':
        q = q.order_by(Classroom.name.desc() if join_classroom else ExamSchedule.classroom_id.desc())
    elif sort_by == 'exam_date_asc':
        q = q.order_by(ExamSchedule.exam_date.asc(), ExamSchedule.id.asc())
    else:  # exam_date_desc
        q = q.order_by(ExamSchedule.exam_date.desc(), ExamSchedule.id.desc())
    exams = q.all()

    # حساب نسب النجاح/الرسوب لكل امتحان
    results = []
    for exam in exams:
        grades = Grade.query.filter_by(exam_schedule_id=exam.id).all()
        total = len(grades)
        if total == 0:
            # تخطّ الامتحانات التي لا تحتوي أي درجات لكي يظهر تنبيه عدم وجود نتائج
            continue
        pass_count = 0
        for g in grades:
            # نستخدم pass_status إن وجد وإلا نقارن بالحد الأدنى
            status = getattr(g, 'pass_status', None)
            if status is None:
                try:
                    status = 'ناجح' if (g.score is not None and float(g.score) >= float(exam.min_mark or 0)) else 'راسب'
                except Exception:
                    status = 'راسب'
            if status == 'ناجح':
                pass_count += 1
        fail_count = max(0, total - pass_count)
        pass_pct = round((pass_count / total) * 100, 2)
        fail_pct = round((fail_count / total) * 100, 2)

        results.append({
            'exam': exam,
            'pass_pct': pass_pct,
            'fail_pct': fail_pct,
            'total': total,
        })

    # بيانات الفلاتر
    classrooms = Classroom.query.order_by(Classroom.name.asc()).all()
    grades_list = sorted({str(c.grade) for c in classrooms if getattr(c, 'grade', None) not in (None, '')})
    levels_list = sorted({str(c.type) for c in classrooms if getattr(c, 'type', None) not in (None, '')})

    return render_template(
        'exam/results_index.html',
        results=results,
        classrooms=classrooms,
        grades_list=grades_list,
        levels_list=levels_list,
        q=search_q,
        sort=sort_by,
    )

@exam_bp.route('/tests_results', methods=['GET'])
@login_required
def tests_results_index():
    """عرض قائمة نتائج الاختبارات (من نوع جدول اختبار) مع خيارات تصفية."""
    date_from_str = request.args.get('date_from')
    date_to_str = request.args.get('date_to')
    classroom_id = request.args.get('classroom_id', type=int)
    grade_val = request.args.get('grade')
    level_val = request.args.get('level')
    # إصلاح: تعريف متغيرات البحث والفرز قبل الاستخدام
    search_q = (request.args.get('q') or '').strip()
    sort_by = request.args.get('sort', 'exam_date_desc')

    q = ExamSchedule.query.filter(ExamSchedule.exam_type == 'جدول اختبار')

    join_classroom = False
    if grade_val or level_val or search_q:
        q = q.join(Classroom, ExamSchedule.classroom_id == Classroom.id)
        join_classroom = True

    try:
        if date_from_str:
            df = datetime.strptime(date_from_str, '%Y-%m-%d').date()
            q = q.filter(ExamSchedule.exam_date >= df)
        if date_to_str:
            dt = datetime.strptime(date_to_str, '%Y-%m-%d').date()
            q = q.filter(ExamSchedule.exam_date <= dt)
    except Exception:
        pass

    if classroom_id:
        q = q.filter(ExamSchedule.classroom_id == classroom_id)

    if grade_val:
        if not join_classroom:
            q = q.join(Classroom, ExamSchedule.classroom_id == Classroom.id)
            join_classroom = True
        q = q.filter(Classroom.grade == grade_val)

    if level_val:
        if not join_classroom:
            q = q.join(Classroom, ExamSchedule.classroom_id == Classroom.id)
            join_classroom = True
        q = q.filter(Classroom.type == level_val)

    if search_q:
        q = q.join(Subject, ExamSchedule.subject_id == Subject.id)
        q = q.filter(or_(
            ExamSchedule.name.ilike(f"%{search_q}%"),
            Classroom.name.ilike(f"%{search_q}%"),
            Subject.name.ilike(f"%{search_q}%")
        ))

    if sort_by == 'name_asc':
        q = q.order_by(ExamSchedule.name.asc())
    elif sort_by == 'name_desc':
        q = q.order_by(ExamSchedule.name.desc())
    elif sort_by == 'classroom_asc':
        q = q.order_by(Classroom.name.asc() if join_classroom else ExamSchedule.classroom_id.asc())
    elif sort_by == 'classroom_desc':
        q = q.order_by(Classroom.name.desc() if join_classroom else ExamSchedule.classroom_id.desc())
    elif sort_by == 'exam_date_asc':
        q = q.order_by(ExamSchedule.exam_date.asc(), ExamSchedule.id.asc())
    else:
        q = q.order_by(ExamSchedule.exam_date.desc(), ExamSchedule.id.desc())
    exams = q.all()

    results = []
    for exam in exams:
        grades = Grade.query.filter_by(exam_schedule_id=exam.id).all()
        total = len(grades)
        if total == 0:
            continue
        pass_count = 0
        for g in grades:
            status = getattr(g, 'pass_status', None)
            if status is None:
                try:
                    status = 'ناجح' if (g.score is not None and float(g.score) >= float(exam.min_mark or 0)) else 'راسب'
                except Exception:
                    status = 'راسب'
            if status == 'ناجح':
                pass_count += 1
        fail_count = max(0, total - pass_count)
        pass_pct = round((pass_count / total) * 100, 2)
        fail_pct = round((fail_count / total) * 100, 2)

        results.append({
            'exam': exam,
            'pass_pct': pass_pct,
            'fail_pct': fail_pct,
            'total': total,
        })

    classrooms = Classroom.query.order_by(Classroom.name.asc()).all()
    grades_list = sorted({str(c.grade) for c in classrooms if getattr(c, 'grade', None) not in (None, '')})
    levels_list = sorted({str(c.type) for c in classrooms if getattr(c, 'type', None) not in (None, '')})

    return render_template(
        'exam/tests_results_index.html',
        results=results,
        classrooms=classrooms,
        grades_list=grades_list,
        levels_list=levels_list,
        q=search_q,
        sort=sort_by,
    )


@exam_bp.route('/tests_results/<int:exam_id>', methods=['GET'])
@login_required
def view_test_result(exam_id: int):
    """صفحة تفاصيل نتيجة اختبار محدد (exam_type='جدول اختبار')."""
    exam = ExamSchedule.query.get_or_404(exam_id)
    # تأكد أنه اختبار
    if getattr(exam, 'exam_type', '') != 'جدول اختبار':
        # يمكن إعادة التوجيه إلى عرض الامتحان العادي إذا لم يكن اختبارًا
        return redirect(url_for('exam.view_exam', exam_id=exam.id))

    grades = Grade.query.filter_by(exam_schedule_id=exam.id).all()
    total = len(grades)
    pass_count = 0
    excellent_count = 0
    min_mark = float(exam.min_mark or 0)
    max_mark = float(exam.max_mark or 100)
    rows = []
    for g in grades:
        # احسب النجاح/الرسوب
        status = getattr(g, 'pass_status', None)
        if status is None:
            try:
                status = 'ناجح' if (g.score is not None and float(g.score) >= min_mark) else 'راسب'
            except Exception:
                status = 'راسب'
        if status == 'ناجح':
            pass_count += 1
        # المتفوقون: >= 90% من الدرجة العظمى أو تقييم "ممتاز"
        is_excellent = False
        try:
            if g.score is not None and max_mark > 0 and (float(g.score) / max_mark) >= 0.9:
                is_excellent = True
        except Exception:
            is_excellent = False
        eval_text = getattr(g, 'evaluation', '') or ''
        if not is_excellent and eval_text.strip() == 'ممتاز':
            is_excellent = True
        if is_excellent:
            excellent_count += 1
        # اجلب الطالب
        student = Student.query.get(getattr(g, 'student_id', None))
        # جهّز اسم الطالب كسلسلة نصية لتجنّب استخدام hasattr داخل Jinja
        sname = '-'
        if student is not None:
            # الموديل الحالي يوفّر name، وبعض القوالب القديمة قد تعتمد full_name
            sname = getattr(student, 'name', None) or getattr(student, 'full_name', None) or '-'
        rows.append({
            'student': student,
            'student_name': sname,
            'score': g.score,
            'status': status,
            'evaluation': eval_text or '-',
        })

    fail_count = max(0, total - pass_count)
    pass_pct = round((pass_count / total) * 100, 2) if total else 0.0
    fail_pct = round((fail_count / total) * 100, 2) if total else 0.0

    # معلومات المادة والمدرس
    subject = Subject.query.get(getattr(exam, 'subject_id', None))
    teacher = None
    try:
        from app.models.teacher import Teacher
        teacher = Teacher.query.get(getattr(exam, 'teacher_id', None))
    except Exception:
        teacher = None

    return render_template(
        'exam/test_result_view.html',
        exam=exam,
        rows=rows,
        total=total,
        pass_count=pass_count,
        fail_count=fail_count,
        pass_pct=pass_pct,
        fail_pct=fail_pct,
        excellent_count=excellent_count,
        subject=subject,
        teacher=teacher,
    )


@exam_bp.route('/tests_results/<int:exam_id>/scan', methods=['GET'])
@login_required
def scan_test_result(exam_id: int):
    exam = ExamSchedule.query.get_or_404(exam_id)
    if getattr(exam, 'exam_type', '') != 'جدول اختبار':
        return redirect(url_for('exam.view_exam', exam_id=exam.id))
    return render_template('exam/test_result_scan.html', exam=exam)


@exam_bp.route('/api/tests_results/<int:exam_id>/student_result_by_token', methods=['GET'])
@login_required
def api_test_result_by_token(exam_id: int):
    token = (request.args.get('token') or '').strip()
    if not token:
        return jsonify({'ok': False, 'error': 'token required'}), 400
    try:
        secret = current_app.config.get('SECRET_KEY', 'dev-secret')
        s = URLSafeTimedSerializer(secret, salt='student-verify')
        data = s.loads(token, max_age=60*60*24*365)  # سنة
        sid = int(data.get('sid'))
    except (BadSignature, SignatureExpired, Exception):
        return jsonify({'ok': False, 'error': 'invalid_token'}), 400

    exam = ExamSchedule.query.get_or_404(exam_id)
    grade = Grade.query.filter_by(exam_schedule_id=exam.id, student_id=sid).first()
    if not grade:
        return jsonify({'ok': False, 'error': 'no_result_for_student'}), 404

    subject = Subject.query.get(getattr(exam, 'subject_id', None))
    teacher = Teacher.query.get(getattr(exam, 'teacher_id', None))
    student = Student.query.get(sid)

    # تقييم الحالة
    min_mark = float(exam.min_mark or 0)
    status = getattr(grade, 'pass_status', None)
    if status is None:
        try:
            status = 'ناجح' if (grade.score is not None and float(grade.score) >= min_mark) else 'راسب'
        except Exception:
            status = 'راسب'

    return jsonify({
        'ok': True,
        'exam': {
            'id': exam.id,
            'name': exam.name,
            'date': (exam.exam_date.isoformat() if exam.exam_date else None),
        },
        'subject': {'id': subject.id if subject else None, 'name': subject.name if subject else None},
        'classroom': {'id': exam.classroom_id, 'name': (Classroom.query.get(exam.classroom_id).name if exam.classroom_id else None)},
        'teacher': {'id': teacher.id if teacher else None, 'name': teacher.full_name if teacher else None},
        'student': {'id': student.id if student else None, 'name': (student.full_name if hasattr(student, 'full_name') else getattr(student, 'name', None))},
        'result': {
            'score': grade.score,
            'evaluation': grade.evaluation,
            'status': status,
        }
    })

@exam_bp.route('/delete/<int:exam_id>', methods=['POST'])
@login_required
def delete_exam(exam_id):
    """حذف جدول امتحان"""
    exam = ExamSchedule.query.get_or_404(exam_id)
    
    try:
        # تسجيل الحذف في السجل
        log_exam_change(exam.id, 'حذف', exam.to_dict(), {}, current_user.id)
        
        db.session.delete(exam)
        db.session.commit()
        
        flash('تم حذف جدول الامتحان بنجاح', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'حدث خطأ: {str(e)}', 'error')
    
    return redirect(url_for('exam.exam_list'))

@exam_bp.route('/calendar')
@login_required
def calendar():
    """عرض الامتحانات في تقويم"""
    # الحصول على الشهر والسنة من الطلب
    month = request.args.get('month', date.today().month, type=int)
    year = request.args.get('year', date.today().year, type=int)
    
    # الحصول على امتحانات الشهر
    from calendar import monthrange
    start_date = date(year, month, 1)
    end_date = date(year, month, monthrange(year, month)[1])
    
    exams = ExamSchedule.query.filter(
        and_(
            ExamSchedule.exam_date >= start_date,
            ExamSchedule.exam_date <= end_date
        )
    ).order_by(ExamSchedule.exam_date, ExamSchedule.start_time).all()
    
    # تحويل الامتحانات إلى قواميس للـ JSON
    exams_dict = [exam.to_dict() for exam in exams]
    
    return render_template('exam/calendar.html',
                         exams=exams_dict,
                         current_month=month,
                         current_year=year)

@exam_bp.route('/calendar/data')
@login_required
def calendar_data():
    """إرجاع بيانات الامتحانات كـ JSON للتحديث الديناميكي"""
    # الحصول على الشهر والسنة من الطلب
    month = request.args.get('month', date.today().month, type=int)
    year = request.args.get('year', date.today().year, type=int)
    
    # الحصول على امتحانات الشهر
    from calendar import monthrange
    start_date = date(year, month, 1)
    end_date = date(year, month, monthrange(year, month)[1])
    
    exams = ExamSchedule.query.filter(
        and_(
            ExamSchedule.exam_date >= start_date,
            ExamSchedule.exam_date <= end_date
        )
    ).order_by(ExamSchedule.exam_date, ExamSchedule.start_time).all()
    
    # تحويل الامتحانات إلى قواميس مع الحالة الديناميكية
    exams_dict = []
    for exam in exams:
        exam_dict = exam.to_dict()
        # إضافة الحالة الديناميكية
        exam_dict['dynamic_status'] = exam.calculate_dynamic_status()
        exam_dict['status'] = exam_dict['dynamic_status']  # استخدام الحالة الديناميكية
        exams_dict.append(exam_dict)
    
    return jsonify(exams_dict)

@exam_bp.route('/update_status', methods=['POST'])
@login_required
def update_status():
    """تحديث سريع لحالة الامتحان"""
    try:
        data = request.get_json()
        exam_id = data.get('exam_id')
        new_status = data.get('status')
        
        exam = ExamSchedule.query.get_or_404(exam_id)
        old_status = exam.status
        
        # حفظ البيانات القديمة
        old_data = exam.to_dict()
        
        # تحديث الحالة
        exam.status = new_status
        exam.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        # تسجيل التغيير
        log_exam_change(exam.id, 'تغيير الحالة', old_data, exam.to_dict(), current_user.id)
        
        return jsonify({
            'success': True,
            'message': f'تم تغيير الحالة من {old_status} إلى {new_status}',
            'exam': exam.to_dict(),
            'old_status': old_status,
            'new_status': new_status
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'حدث خطأ: {str(e)}'
        }), 500

# دوال مساعدة
def check_conflicts(classroom_id, teacher_id, exam_date, start_time, end_time, exclude_id=None):
    """التحقق من التعارضات في الجداول"""
    conflicts = []
    
    # التحقق من تعارض الفصل
    classroom_conflict = ExamSchedule.query.filter(
        ExamSchedule.classroom_id == classroom_id,
        ExamSchedule.exam_date == exam_date,
        ExamSchedule.status != 'ملغي',
        or_(
            and_(ExamSchedule.start_time <= start_time, ExamSchedule.end_time > start_time),
            and_(ExamSchedule.start_time < end_time, ExamSchedule.end_time >= end_time),
            and_(ExamSchedule.start_time >= start_time, ExamSchedule.end_time <= end_time)
        )
    )
    
    if exclude_id:
        classroom_conflict = classroom_conflict.filter(ExamSchedule.id != exclude_id)
    
    if classroom_conflict.first():
        conflicts.append('الفصل محجوز في نفس الوقت')
    
    # التحقق من تعارض المدرس
    teacher_conflict = ExamSchedule.query.filter(
        ExamSchedule.teacher_id == teacher_id,
        ExamSchedule.exam_date == exam_date,
        ExamSchedule.status != 'ملغي',
        or_(
            and_(ExamSchedule.start_time <= start_time, ExamSchedule.end_time > start_time),
            and_(ExamSchedule.start_time < end_time, ExamSchedule.end_time >= end_time),
            and_(ExamSchedule.start_time >= start_time, ExamSchedule.end_time <= end_time)
        )
    )
    
    if exclude_id:
        teacher_conflict = teacher_conflict.filter(ExamSchedule.id != exclude_id)
    
    if teacher_conflict.first():
        conflicts.append('المدرس لديه امتحان آخر في نفس الوقت')
    
    return ', '.join(conflicts) if conflicts else None

def log_exam_change(exam_id, action, old_data, new_data, user_id):
    """تسجيل التغييرات في السجل"""
    history = ExamScheduleHistory(
        exam_schedule_id=exam_id,
        action=action,
        old_data=old_data,
        new_data=new_data,
        changed_by=user_id
    )
    db.session.add(history)
    db.session.commit()
