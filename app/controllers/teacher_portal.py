from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Teacher, Student, Classroom, Subject, ExamSchedule, Attendance, Grade, Message, TeacherNotification
from app.models.timetable import Timetable
from app.models.teacher_attendance import TeacherAttendance
from app.models.employee_salary import EmployeeSalary
from app.models.salary_payment import SalaryPayment
from app.models.teacher_advance import TeacherAdvance
from app.models.teacher_bonus import TeacherBonus
from datetime import date, datetime, timedelta
import time
import json
import re
import os
from werkzeug.utils import secure_filename
from app.utils.decorators import teacher_required as teacher_only

teacher_portal_bp = Blueprint('teacher_portal', __name__, url_prefix='/teacher')

@teacher_portal_bp.before_request
def _ensure_clean_session():
    """يضمن تنظيف أي معاملة فاشلة قبل معالجة طلبات بوابة المدرّس.

    في بعض الحالات، قد تترك استثناءات سابقة جلسة SQLAlchemy في حالة "aborted",
    مما يؤدي إلى ProgrammingError عند أي عملية لاحقة (حتى أثناء render_template
    عندما يحاول Jinja الوصول إلى current_user). هذه الدالة تقوم بعمل rollback
    في بداية كل طلب خاص ببوابة المدرّس لضمان جلسة نظيفة.
    """
    try:
        db.session.rollback()
    except Exception:
        pass

@teacher_portal_bp.teardown_request
def _cleanup_session_on_teardown(exc):
    # في نهاية الطلب، إذا وُجد استثناء، نعيد الجلسة لحالة نظيفة
    try:
        if exc is not None:
            db.session.rollback()
    except Exception:
        pass

def get_current_teacher() -> Teacher | None:
    # الربط بالبريد أولاً
    t = Teacher.query.filter(Teacher.email == current_user.email).first()
    if t:
        return t
    # محاولة من اسم المستخدم teacher{number}
    m = re.match(r'^teacher(\w+)$', current_user.username or '')
    if m:
        return Teacher.query.filter(Teacher.teacher_number == m.group(1)).first()
    return None


# مساعد آمن لجلب مواد المدرّس يشمل العلاقات المباشرة وmany-to-many
def _get_subjects_for_teacher(teacher: Teacher):
    from app import db as _db
    subjects_m2m = set()
    # محاولة قراءة علاقة many-to-many مع معالجة حالة transaction aborted
    try:
        subjects_m2m = set(list(teacher.subjects or []))
    except Exception:
        try:
            _db.session.rollback()
        except Exception:
            pass
        try:
            subjects_m2m = set(list(teacher.subjects or []))
        except Exception:
            subjects_m2m = set()

    return list(subjects_m2m)


def _safe_query(run_fn):
    """يشغّل استعلاماً مع محاولة تلقائية لإصلاح حالة المعاملة (rollback) ثم إعادة المحاولة مرة واحدة."""
    try:
        return run_fn()
    except Exception:
        try:
            db.session.rollback()
        except Exception:
            pass
        return run_fn()


@teacher_portal_bp.route('/')
@teacher_only
def dashboard():
    teacher = get_current_teacher()
    if not teacher:
        flash('تعذّر تحديد حساب المدرس المرتبط بهذا المستخدم', 'danger')
        return redirect(url_for('main.home'))

    # تجميع ملخص بسيط
    # يشمل المواد المرتبطة عبر many-to-many وكذلك المواد التي تحمل teacher_id مباشرة
    subjects = _get_subjects_for_teacher(teacher)
    classrooms = set()
    for s in subjects:
        for c in (getattr(s, 'classrooms', []) or []):
            classrooms.add(c)
    classrooms = list(classrooms)

    # اليوم
    today = date.today()
    try:
        upcoming_exams = _safe_query(lambda: ExamSchedule.query.filter(
            ExamSchedule.teacher_id == teacher.id,
            ExamSchedule.exam_date >= today
        ).order_by(ExamSchedule.exam_date.asc()).limit(5).all())
    except Exception:
        upcoming_exams = []

    # حسابات مالية (محفظة): صياغة متناسقة مع صفحة المحاسبة accounting()
    # تهيئة آمنة لقيم افتراضية لضمان عدم وقوع NameError في أي مسار تنفيذي
    auto_deduct_now = 0.0
    remaining_after_auto = 0.0
    available_balance_after_advances = 0.0

    total_paid = float(teacher.get_total_paid())  # معلوماتي فقط إن احتجنا عرضه
    total_bonuses = float(teacher.get_total_bonuses())
    total_advances = float(teacher.get_total_advances() or 0)
    remaining_advances = float(teacher.get_remaining_advances())
    total_added = float(teacher.get_total_added_salary())
    # الرصيد المتاح الخام قبل الخصم
    available_balance = max(0.0, (total_added + total_bonuses))
    # الخصم الفوري من السلفيات بحسب المتاح
    auto_deduct_now = min(available_balance, remaining_advances)
    # السلف المتبقي بعد الخصم الفوري
    remaining_after_auto = max(0.0, remaining_advances - auto_deduct_now)
    # الرصيد المتاح بعد خصم السلفيات
    available_balance_after_advances = max(0.0, available_balance - auto_deduct_now)

    # نسب الحضور لآخر 30 يوماً
    start_day = today - timedelta(days=29)
    # نسبة حضور المدرس تُقاس بعدد الأيام التي سجّل فيها حضوراً لأي فصل
    teacher_days_with_attendance = db.session.query(db.func.count(db.func.distinct(Attendance.day))).filter(
        Attendance.teacher_id == teacher.id,
        Attendance.day >= start_day,
        Attendance.day <= today
    ).scalar() or 0
    teacher_attendance_pct = round((teacher_days_with_attendance / 30) * 100, 1)

    # نسبة حضور الطلاب في مواد وفصول المدرس خلال نفس المدة
    total_att_recs = db.session.query(db.func.count(Attendance.id)).filter(
        Attendance.teacher_id == teacher.id,
        Attendance.day >= start_day,
        Attendance.day <= today
    ).scalar() or 0
    present_att_recs = db.session.query(db.func.count(Attendance.id)).filter(
        Attendance.teacher_id == teacher.id,
        Attendance.day >= start_day,
        Attendance.day <= today,
        Attendance.status == 'present'
    ).scalar() or 0
    students_attendance_pct = round(((present_att_recs / total_att_recs) * 100), 1) if total_att_recs else 0.0

    return render_template(
        'teacher/dashboard.html',
        teacher=teacher,
        subjects=subjects,
        classrooms=classrooms,
        upcoming_exams=upcoming_exams,
        wallet={
            'total_paid': total_paid,
            'total_bonuses': total_bonuses,
            'total_advances': total_advances,
            'available_balance': available_balance,
            'available_after_advances': available_balance_after_advances,
            'remaining_advances': remaining_advances,
            'remaining_after_auto': remaining_after_auto,
            'auto_deduct_now': auto_deduct_now,
            'total_added': total_added,
        },
        metrics={
            'teacher_attendance_pct': teacher_attendance_pct,
            'students_attendance_pct': students_attendance_pct,
            'window_days': 30,
        }
    )


@teacher_portal_bp.route('/salaries')
@teacher_only
def salaries():
    """قائمة مرتبات المدرّس مع فلاتر ورسم بياني شهري."""
    teacher = get_current_teacher()
    if not teacher:
        flash('تعذّر تحديد حساب المدرس المرتبط بهذا المستخدم', 'danger')
        return redirect(url_for('main.home'))

    status = 'all'  # لا يوجد حالة هنا، فقط فلاتر الوقت
    month = (request.args.get('month') or '').strip()       # YYYY-MM
    start_date = (request.args.get('start_date') or '').strip()  # YYYY-MM-DD
    end_date = (request.args.get('end_date') or '').strip()      # YYYY-MM-DD

    q = EmployeeSalary.query.filter(
        EmployeeSalary.employee_type == 'teacher',
        EmployeeSalary.employee_id == teacher.id
    )

    # فلاتر التاريخ
    if month:
        try:
            y, m = map(int, month.split('-'))
            from datetime import date as _date
            start_m = _date(y, m, 1)
            if m == 12:
                end_m = _date(y + 1, 1, 1)
            else:
                end_m = _date(y, m + 1, 1)
            q = q.filter(EmployeeSalary.payment_date >= start_m, EmployeeSalary.payment_date < end_m)
        except Exception:
            pass
    if start_date:
        try:
            s = datetime.strptime(start_date, '%Y-%m-%d')
            q = q.filter(EmployeeSalary.payment_date >= s)
        except Exception:
            pass
    if end_date:
        try:
            e = datetime.strptime(end_date, '%Y-%m-%d')
            q = q.filter(EmployeeSalary.payment_date <= e)
        except Exception:
            pass

    salaries_list = q.order_by(EmployeeSalary.payment_date.desc()).all()

    # تجهيز صفوف العرض مع حالة الصرف الشهري
    def month_range(dt: datetime):
        start = datetime(dt.year, dt.month, 1)
        if dt.month == 12:
            end = datetime(dt.year + 1, 1, 1)
        else:
            end = datetime(dt.year, dt.month + 1, 1)
        return start, end

    salary_rows = []
    for s in salaries_list:
        pay_dt = s.payment_date or datetime.utcnow()
        m_start, m_end = month_range(pay_dt)
        # مجموع الدفعات داخل نفس الشهر لهذا المدرس
        paid_amount = db.session.query(db.func.coalesce(db.func.sum(SalaryPayment.amount), 0)) \
            .filter(
                SalaryPayment.teacher_id == teacher.id,
                SalaryPayment.payment_date >= m_start,
                SalaryPayment.payment_date < m_end,
            ).scalar() or 0
        net = float(s.net_salary or 0)
        paid = float(paid_amount or 0)
        remaining = max(0.0, net - paid)

        if paid <= 0:
            status_text = 'غير مصروف'
            status_color = 'green'
            status_value = None
        elif remaining > 0:
            status_text = f"المتبقي: {remaining:,.0f}"
            status_color = 'gray'
            status_value = remaining
        else:
            status_text = 'مصروف'
            status_color = 'red'
            status_value = 0

        salary_rows.append({
            'obj': s,
            'receipt_no': f"{s.id:06d}",
            'net_salary': net,
            'month_label': s.payment_date.strftime('%Y-%m') if s.payment_date else '',
            'status_text': status_text,
            'status_color': status_color,
            'status_value': status_value,
        })

    # تجهيز بيانات الرسم: سنة مختارة من فلتر الشهر أو السنة الحالية
    if month:
        try:
            selected_year = int(month.split('-')[0])
        except Exception:
            selected_year = datetime.today().year
    else:
        selected_year = datetime.today().year

    months_ar = ['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر']
    chart_labels = months_ar
    chart_values = [0] * 12

    # جمع صافي المرتب لكل شهر من السنة المختارة
    for s in EmployeeSalary.query.filter(
        EmployeeSalary.employee_type == 'teacher',
        EmployeeSalary.employee_id == teacher.id,
        db.extract('year', EmployeeSalary.payment_date) == selected_year
    ).all():
        m_idx = int(s.payment_date.strftime('%m')) - 1
        chart_values[m_idx] += float(s.net_salary or 0)

    return render_template(
        'teacher/salaries.html',
        teacher=teacher,
        salaries=salaries_list,
        salary_rows=salary_rows,
        filters={
            'status': status,
            'month': month,
            'start_date': start_date,
            'end_date': end_date,
        },
        chart_labels=chart_labels,
        chart_values=chart_values,
    )


@teacher_portal_bp.route('/salaries/<int:salary_id>/receipt')
@teacher_only
def salary_receipt(salary_id: int):
    """إيصال مرتب قابل للطباعة للمدرّس الحالي."""
    teacher = get_current_teacher()
    if not teacher:
        flash('تعذّر تحديد حساب المدرس المرتبط بهذا المستخدم', 'danger')
        return redirect(url_for('main.home'))

    sal = EmployeeSalary.query.get_or_404(salary_id)
    # تحقق من ملكية المرتب
    if not (sal.employee_type == 'teacher' and sal.employee_id == teacher.id):
        flash('ليست لديك صلاحية لعرض هذا الإيصال', 'danger')
        return redirect(url_for('teacher_portal.salaries'))

    # تجهيز نصوص مساعدة
    receipt_no = f"{sal.id:06d}"
    month_label = sal.payment_date.strftime('%Y-%m') if sal.payment_date else ''
    status_label = 'مصروف'

    return render_template(
        'teacher/salary_receipt.html',
        teacher=teacher,
        salary=sal,
        receipt_no=receipt_no,
        month_label=month_label,
        status_label=status_label,
    )
@teacher_portal_bp.route('/advances')
@teacher_only
def advances():
    """قائمة سلفيات المدرّس مع فلاتر ورسم بياني شهري."""
    teacher = get_current_teacher()
    if not teacher:
        flash('تعذّر تحديد حساب المدرس المرتبط بهذا المستخدم', 'danger')
        return redirect(url_for('main.home'))

    # فلاتر
    status = (request.args.get('status') or 'all').lower()  # all|paid|unpaid
    month = (request.args.get('month') or '').strip()       # بصيغة YYYY-MM
    start_date = (request.args.get('start_date') or '').strip()  # YYYY-MM-DD
    end_date = (request.args.get('end_date') or '').strip()      # YYYY-MM-DD

    q = TeacherAdvance.query.filter(TeacherAdvance.teacher_id == teacher.id)

    # فلتر الحالة
    if status == 'paid':
        q = q.filter(TeacherAdvance.is_fully_deducted == True)
    elif status == 'unpaid':
        q = q.filter(TeacherAdvance.is_fully_deducted == False)

    # فلتر الشهر المحدد YYYY-MM
    from datetime import datetime as dt
    month_start = None
    month_end = None
    if month:
        try:
            month_start = dt.strptime(month + '-01', '%Y-%m-%d')
            # حساب نهاية الشهر التالية
            if month_start.month == 12:
                month_end = month_start.replace(year=month_start.year + 1, month=1, day=1)
            else:
                month_end = month_start.replace(month=month_start.month + 1, day=1)
            q = q.filter(TeacherAdvance.advance_date >= month_start, TeacherAdvance.advance_date < month_end)
        except Exception:
            month_start = None
            month_end = None

    # فلتر مجال التاريخ
    if start_date:
        try:
            sd = dt.strptime(start_date, '%Y-%m-%d')
            q = q.filter(TeacherAdvance.advance_date >= sd)
        except Exception:
            pass
    if end_date:
        try:
            ed = dt.strptime(end_date, '%Y-%m-%d')
            # نضيف يوم واحد لاستخدام < في الاستعلام
            ed_plus = ed + timedelta(days=1)
            q = q.filter(TeacherAdvance.advance_date < ed_plus)
        except Exception:
            pass

    advances_list = q.order_by(TeacherAdvance.advance_date.desc()).all()

    # تجميع شهري للرسم البياني (آخر 12 شهرًا من النتائج أو من اليوم إن لا نتائج)
    from collections import OrderedDict
    monthly_totals = {}
    for adv in advances_list:
        key = adv.advance_date.strftime('%Y-%m')
        monthly_totals[key] = monthly_totals.get(key, 0.0) + float(adv.amount)

    # إذا لا توجد بيانات، جهّز 6 أشهر فارغة لتظهر المحاور بشكل جيد
    if not monthly_totals:
        base = date.today().replace(day=1)
        for i in range(5, -1, -1):
            y = base.year
            m = base.month - i
            while m <= 0:
                m += 12
                y -= 1
            key = f"{y:04d}-{m:02d}"
            monthly_totals[key] = 0.0

    # تجهيز الرسم: شهور السنة من يناير إلى ديسمبر لسنة مختارة
    # اختيار السنة: من فلتر month إن وُجد وإلا السنة الحالية
    try:
        selected_year = int(month.split('-')[0]) if month else date.today().year
    except Exception:
        selected_year = date.today().year

    arabic_months = [
        'يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو',
        'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'
    ]

    # جمع مبالغ السنة المختارة مع احترام فلتر الحالة فقط (لتغطية كل الشهور)
    chart_values_map = {m: 0.0 for m in range(1, 13)}
    q_chart = TeacherAdvance.query.filter(TeacherAdvance.teacher_id == teacher.id)
    q_chart = q_chart.filter(
        (TeacherAdvance.advance_date >= date(selected_year, 1, 1)) &
        (TeacherAdvance.advance_date < date(selected_year + 1, 1, 1))
    )
    if status == 'paid':
        q_chart = q_chart.filter(TeacherAdvance.is_fully_deducted == True)
    elif status == 'unpaid':
        q_chart = q_chart.filter((TeacherAdvance.is_fully_deducted == False) | (TeacherAdvance.is_fully_deducted.is_(None)))

    for adv in q_chart.all():
        m = adv.advance_date.month if adv.advance_date else None
        if m:
            chart_values_map[m] = chart_values_map.get(m, 0.0) + float(adv.amount or 0.0)

    chart_labels = arabic_months
    chart_values = [chart_values_map[m] for m in range(1, 13)]

    return render_template(
        'teacher/advances.html',
        teacher=teacher,
        advances=advances_list,
        filters={
            'status': status,
            'month': month,
            'start_date': start_date,
            'end_date': end_date,
        },
        chart_labels=chart_labels,
        chart_values=chart_values,
    )


@teacher_portal_bp.route('/advances/<int:advance_id>')
@teacher_only
def advance_detail(advance_id: int):
    """صفحة تفاصيل سلفة محددة للمدرّس الحالي."""
    teacher = get_current_teacher()
    if not teacher:
        flash('تعذّر تحديد حساب المدرس المرتبط بهذا المستخدم', 'danger')
        return redirect(url_for('main.home'))

    adv = TeacherAdvance.query.get_or_404(advance_id)
    if adv.teacher_id != teacher.id:
        flash('ليست لديك صلاحية لعرض هذه السلفة', 'danger')
        return redirect(url_for('teacher_portal.advances'))

    deducted = float(adv.get_deducted_amount()) if hasattr(adv, 'get_deducted_amount') else (float(adv.amount or 0) - float(adv.remaining_amount or 0))
    status_label = 'مسددة' if adv.is_fully_deducted else 'غير مسددة'

    return render_template(
        'teacher/advance_detail.html',
        teacher=teacher,
        advance=adv,
        deducted=deducted,
        status_label=status_label,
    )


@teacher_portal_bp.route('/bonuses')
@teacher_only
def bonuses():
    """قائمة حوافز المدرّس مع فلاتر ورسم بياني شهري."""
    teacher = get_current_teacher()
    if not teacher:
        flash('تعذّر تحديد حساب المدرس المرتبط بهذا المستخدم', 'danger')
        return redirect(url_for('main.home'))

    # فلاتر الزمن
    month = (request.args.get('month') or '').strip()       # YYYY-MM
    start_date = (request.args.get('start_date') or '').strip()  # YYYY-MM-DD
    end_date = (request.args.get('end_date') or '').strip()      # YYYY-MM-DD

    q = TeacherBonus.query.filter(TeacherBonus.teacher_id == teacher.id)

    # فلتر الشهر المحدد YYYY-MM
    from datetime import datetime as dt
    if month:
        try:
            m_start = dt.strptime(month + '-01', '%Y-%m-%d')
            if m_start.month == 12:
                m_end = m_start.replace(year=m_start.year + 1, month=1, day=1)
            else:
                m_end = m_start.replace(month=m_start.month + 1, day=1)
            q = q.filter(TeacherBonus.bonus_date >= m_start, TeacherBonus.bonus_date < m_end)
        except Exception:
            pass

    # فلتر مجال التاريخ
    if start_date:
        try:
            sd = datetime.strptime(start_date, '%Y-%m-%d')
            q = q.filter(TeacherBonus.bonus_date >= sd)
        except Exception:
            pass
    if end_date:
        try:
            ed = datetime.strptime(end_date, '%Y-%m-%d')
            ed_plus = ed + timedelta(days=1)
            q = q.filter(TeacherBonus.bonus_date < ed_plus)
        except Exception:
            pass

    bonuses_list = q.order_by(TeacherBonus.bonus_date.desc()).all()

    # تجهيز بيانات الرسم السنوي حسب السنة المختارة (من فلتر الشهر أو الحالية)
    try:
        selected_year = int(month.split('-')[0]) if month else date.today().year
    except Exception:
        selected_year = date.today().year

    arabic_months = ['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر']
    chart_labels = arabic_months
    chart_values_map = {m: 0.0 for m in range(1, 13)}

    q_chart = TeacherBonus.query.filter(TeacherBonus.teacher_id == teacher.id)
    q_chart = q_chart.filter(
        (TeacherBonus.bonus_date >= date(selected_year, 1, 1)) &
        (TeacherBonus.bonus_date < date(selected_year + 1, 1, 1))
    )
    for b in q_chart.all():
        m = b.bonus_date.month if b.bonus_date else None
        if m:
            chart_values_map[m] = chart_values_map.get(m, 0.0) + float(b.amount or 0.0)

    chart_values = [chart_values_map[m] for m in range(1, 13)]

    return render_template(
        'teacher/bonuses.html',
        teacher=teacher,
        bonuses=bonuses_list,
        filters={
            'month': month,
            'start_date': start_date,
            'end_date': end_date,
        },
        chart_labels=chart_labels,
        chart_values=chart_values,
    )

@teacher_portal_bp.route('/accounting')
@teacher_only
def accounting():
    teacher = get_current_teacher()
    if not teacher:
        flash('تعذّر تحديد حساب المدرس المرتبط بهذا المستخدم', 'danger')
        return redirect(url_for('main.home'))

    # تجميعة المحفظة بالمنطق المطلوب:
    # الرصيد المتاح الخام = (المرتبات المضافة + الحوافز)
    # يتم تسديد السلف مباشرة من الرصيد المتاح إن وُجد، ونظهر المتبقي بعد التسوية.
    total_paid = float(teacher.get_total_paid())  # معلوماتي فقط
    total_bonuses = float(teacher.get_total_bonuses())
    # إجمالي السلفيات (مسددة وغير مسددة): نجمع عبر بايثون مباشرة لضمان قراءة القيم كما هي
    _advances = TeacherAdvance.query.filter(TeacherAdvance.teacher_id == teacher.id).all()
    total_advances = float(sum(float(a.amount or 0) for a in _advances))
    # مسار احتياطي مؤقت: إن كان المجموع 0 رغم وجود سجلات، اجمع remaining_amount (يدل على مشكلة بيانات في amount)
    if total_advances == 0.0 and _advances:
        total_from_remaining = float(sum(float(a.remaining_amount or 0) for a in _advances))
        if total_from_remaining > 0.0:
            total_advances = total_from_remaining
    try:
        # لوج تشخيصي مؤقت يساعد على اكتشاف سبب الصفر رغم وجود سجلات
        sample_vals = [(adv.id, float(adv.amount or 0), float(adv.remaining_amount or 0)) for adv in _advances[:3]]
        print(f"[accounting] teacher_id={teacher.id} advances_count={len(_advances)} sample_amounts(amount,remaining)={sample_vals} total_advances={total_advances}")
    except Exception:
        pass
    remaining_advances = float(teacher.get_remaining_advances())

    total_added = float(teacher.get_total_added_salary())
    # الرصيد المتاح الخام قبل الخصم
    available_balance = max(0.0, (total_added + total_bonuses))
    # مقدار الخصم الفوري من السلفيات بحسب المتاح
    auto_deduct_now = min(available_balance, remaining_advances)
    # السلفيات المتبقية بعد التسوية الفورية
    remaining_after_auto = max(0.0, remaining_advances - auto_deduct_now)
    # الرصيد المتاح بعد خصم السلفيات
    available_balance_after_advances = max(0.0, available_balance - auto_deduct_now)

    # إحصاءات بسيطة قد تُستخدم للرسوم
    today = date.today()
    start_day = today - timedelta(days=29)
    teacher_days_with_attendance = db.session.query(db.func.count(db.func.distinct(Attendance.day))).filter(
        Attendance.teacher_id == teacher.id,
        Attendance.day >= start_day,
        Attendance.day <= today
    ).scalar() or 0
    teacher_attendance_pct = round((teacher_days_with_attendance / 30) * 100, 1)

    # إحصاءات للأعداد لاستخدامها في الرسم البياني القطبي
    salaries_count = EmployeeSalary.query.filter_by(employee_type='teacher', employee_id=teacher.id).count()
    advances_count = TeacherAdvance.query.filter_by(teacher_id=teacher.id).count()
    bonuses_count = TeacherBonus.query.filter_by(teacher_id=teacher.id).count()

    # آخر العمليات بمنطق الأقرب للآن (أقل فرق زمني مع الوقت الحالي)
    now = datetime.utcnow()

    def _as_dt(d):
        # يحوّل date إلى datetime عند منتصف الليل، ويعيد datetime كما هو
        if d is None:
            return None
        if isinstance(d, datetime):
            return d
        try:
            # قد يكون d من نوع date
            return datetime(d.year, d.month, d.day)
        except Exception:
            return None

    def _nearest(records, get_date, get_amount, get_id):
        # يصفي السجلات التي تملك تاريخًا صالحًا، ويختار الأقل فرقًا زمنيًا مع الآن
        candidates = []
        for r in records:
            dt = _as_dt(get_date(r))
            if dt is None:
                continue
            candidates.append((abs(now - dt), dt, float(get_amount(r) or 0), get_id(r)))
        if not candidates:
            return None, 0.0, None
        candidates.sort(key=lambda x: x[0])
        _, dt, amt, rid = candidates[0]
        return dt, amt, rid

    # المر تب: نجمع من SalaryPayment و EmployeeSalary ثم نختار الأقرب للآن
    sal_payments = SalaryPayment.query.filter_by(teacher_id=teacher.id).all()
    emp_salaries = EmployeeSalary.query.filter_by(employee_type='teacher', employee_id=teacher.id).all()

    # نبني قائمة موحّدة مع مُحوّلات get_* المناسبة لكل نوع
    sal_dt, sal_amt, sal_id = _nearest(
        # ندمج النوعين في قائمة واحدة عبر تغليف بسيط
        [("sp", sp) for sp in sal_payments] + [("es", es) for es in emp_salaries],
        get_date=lambda t: (t[1].payment_date if t[0] == "sp" else t[1].payment_date),
        get_amount=lambda t: (t[1].amount if t[0] == "sp" else t[1].net_salary),
        get_id=lambda t: t[1].id,
    )

    # السلفيات: الأقرب عبر advance_date
    adv_list = TeacherAdvance.query.filter_by(teacher_id=teacher.id).all()
    adv_dt, adv_amt, adv_id = _nearest(
        adv_list,
        get_date=lambda a: a.advance_date,
        get_amount=lambda a: a.amount,
        get_id=lambda a: a.id,
    )

    # الحوافز: الأقرب عبر bonus_date
    bon_list = TeacherBonus.query.filter_by(teacher_id=teacher.id).all()
    bon_dt, bon_amt, bon_id = _nearest(
        bon_list,
        get_date=lambda b: b.bonus_date,
        get_amount=lambda b: b.amount,
        get_id=lambda b: b.id,
    )

    latest_ops = {
        'salary': {
            'id': sal_id,
            'amount': float(sal_amt or 0),
            'date': sal_dt,
        },
        'advance': {
            'id': adv_id,
            'amount': float(adv_amt or 0),
            'date': adv_dt,
        },
        'bonus': {
            'id': bon_id,
            'amount': float(bon_amt or 0),
            'date': bon_dt,
        },
    }

    return render_template(
        'teacher/accounting.html',
        teacher=teacher,
        wallet={
            'total_paid': total_paid,
            'total_bonuses': total_bonuses,
            'total_advances': total_advances,
            'available_balance': available_balance,
            'available_after_advances': available_balance_after_advances,
            'remaining_advances': remaining_advances,
            'total_added': total_added,
        },
        metrics={
            'teacher_attendance_pct': teacher_attendance_pct,
            'window_days': 30,
        },
        stats={
            'salaries_count': salaries_count,
            'advances_count': advances_count,
            'bonuses_count': bonuses_count,
        },
        latest_ops=latest_ops
    )

@teacher_portal_bp.route('/classes')
@teacher_only
def classes():
    teacher = get_current_teacher()
    if not teacher:
        flash('تعذّر تحديد حساب المدرس المرتبط بهذا المستخدم', 'danger')
        return redirect(url_for('teacher_portal.dashboard'))

    # الفصول المرتبطة بمواد المدرس
    classes_map = {}
    _subjects_all = _get_subjects_for_teacher(teacher)
    for s in _subjects_all:
        for c in (getattr(s, 'classrooms', []) or []):
            classes_map.setdefault(c.id, {'classroom': c, 'subjects': set()})['subjects'].add(s)

    # تعزيز: في حال عدم وجود روابط كافية عبر المواد، نعتمد على جداول الامتحانات لاستنتاج الفصول والمواد
    try:
        scheds = _safe_query(lambda: ExamSchedule.query.filter_by(teacher_id=teacher.id).all())
    except Exception:
        scheds = []
    if scheds:
        # جمع فصول ومواد من جداول الامتحانات
        for ex in scheds:
            try:
                c = Classroom.query.get(ex.classroom_id) if ex.classroom_id else None
                s = Subject.query.get(ex.subject_id) if ex.subject_id else None
            except Exception:
                c = None
                s = None
            if c is None:
                continue
            entry = classes_map.setdefault(c.id, {'classroom': c, 'subjects': set()})
            if s is not None:
                entry['subjects'].add(s)

    # تحويل المجموعات إلى قوائم
    classes_list = [{
        'classroom': v['classroom'],
        'subjects': list(v['subjects'])
    } for v in classes_map.values()]

    return render_template('teacher/classes.html', classes_list=classes_list)


@teacher_portal_bp.route('/timetables')
@teacher_only
def timetables():
    """صفحة الجداول الدراسية للمدرّس مع إمكانية اختيار الفصل.
    يتم تمييز المواد الخاصة بالمدرّس بلون مميز داخل الشبكة.
    """
    teacher = get_current_teacher()
    if not teacher:
        flash('تعذّر تحديد حساب المدرس المرتبط بهذا المستخدم', 'danger')
        return redirect(url_for('main.home'))

    # مواد وفصول المدرّس
    subjects = _get_subjects_for_teacher(teacher)
    teacher_subject_ids = {str(s.id) for s in subjects}
    classrooms = []
    for s in subjects:
        for c in (getattr(s, 'classrooms', []) or []):
            if c not in classrooms:
                classrooms.append(c)

    # اختيار الفصل
    classroom_id = request.args.get('classroom_id', type=int)
    selected_classroom = None
    if classrooms:
        if classroom_id:
            selected_classroom = next((c for c in classrooms if c.id == classroom_id), classrooms[0])
        else:
            selected_classroom = classrooms[0]

    # تحميل أحدث جدول للفصل المختار
    schedule = {}
    period_times = {}
    subject_map = {}
    if selected_classroom:
        tt = Timetable.query.filter_by(classroom_id=selected_classroom.id).order_by(Timetable.created_at.desc()).first()
        if tt:
            try:
                schedule = json.loads(tt.schedule) if tt.schedule else {}
            except Exception:
                schedule = {}
            try:
                period_times = json.loads(tt.period_times) if tt.period_times else {}
            except Exception:
                period_times = {}
        # خريطة معرف→اسم للمواد الموجودة في الفصل لتسريع العرض
        subject_map = {str(s.id): s.name for s in (selected_classroom.subjects or [])}

    return render_template(
        'teacher/timetables.html',
        teacher=teacher,
        classrooms=classrooms,
        selected_classroom=selected_classroom,
        schedule=schedule,
        period_times=period_times,
        subject_map=subject_map,
        teacher_subject_ids=list(teacher_subject_ids),
    )

@teacher_portal_bp.route('/attendance/manage')
@teacher_only
def attendance_manage():
    """لوحة إدارة الحضور للمدرّس: بطاقات نسب وفلاتر وجدول ومودال تفاصيل طالب."""
    teacher = get_current_teacher()
    if not teacher:
        flash('تعذّر تحديد حساب المدرس المرتبط بهذا المستخدم', 'danger')
        return redirect(url_for('main.home'))

    # مواد المدرس
    subjects = _get_subjects_for_teacher(teacher)
    subject_ids = [s.id for s in subjects]

    # فلاتر
    subject_id = request.args.get('subject_id', type=int)
    day_str = request.args.get('day')
    q = (request.args.get('q') or '').strip()
    classroom_id = request.args.get('classroom_id', type=int)
    status = (request.args.get('status') or '').strip().lower()  # present|absent|late|''

    # نطاقات الوقت
    today = date.today()
    start_of_week = today - timedelta(days=today.weekday())  # الاثنين بداية الأسبوع
    start_of_month = today.replace(day=1)

    base_q = Attendance.query.filter(Attendance.teacher_id == teacher.id)
    if subject_ids:
        base_q = base_q.filter(Attendance.subject_id.in_(subject_ids))
    if subject_id:
        base_q = base_q.filter(Attendance.subject_id == subject_id)
    if classroom_id:
        base_q = base_q.filter(Attendance.classroom_id == classroom_id)
    if status in ('present','absent','late'):
        base_q = base_q.filter(Attendance.status == status)
    if day_str:
        try:
            d = datetime.strptime(day_str, '%Y-%m-%d').date()
            base_q = base_q.filter(Attendance.day == d)
        except Exception:
            pass
    if q:
        # تصفية بالاسم عبر join الطالب
        base_q = base_q.join(Student).filter(Student.name.ilike(f"%{q}%"))

    # السجلات للعرض
    records = base_q.order_by(Attendance.day.desc(), Attendance.created_at.desc()).limit(500).all()

    # حساب النسب
    def calc_ratio(query):
        total = query.count()
        if total == 0:
            return 0
        present = query.filter(Attendance.status == 'present').count()
        return round((present / total) * 100)

    q_all = Attendance.query.filter(Attendance.teacher_id == teacher.id)
    if subject_ids:
        q_all = q_all.filter(Attendance.subject_id.in_(subject_ids))
    if classroom_id:
        q_all = q_all.filter(Attendance.classroom_id == classroom_id)
    if status in ('present','absent','late'):
        q_all = q_all.filter(Attendance.status == status)
    all_ratio = calc_ratio(q_all)

    q_today = q_all.filter(Attendance.day == today)
    today_ratio = calc_ratio(q_today)

    q_week = q_all.filter(Attendance.day >= start_of_week)
    week_ratio = calc_ratio(q_week)

    q_month = q_all.filter(Attendance.day >= start_of_month)
    month_ratio = calc_ratio(q_month)

    # بيانات إضافية للقالب
    # فصول المدرس: من علاقة مواد المدرس -> فصول المادة
    classrooms = []
    seen_cids = set()
    for s in subjects:
        for c in getattr(s, 'classrooms', []) or []:
            if c.id not in seen_cids:
                classrooms.append(c)
                seen_cids.add(c.id)

    # إعداد بيانات الرسوم البيانية
    # 1) حسب المادة: نسبة إجمالية + ثلاثة أعمدة حاضر/غائب/متأخر
    per_subject_labels = [s.name for s in subjects]
    per_subject_overall = []
    per_subject_present = []
    per_subject_absent = []
    per_subject_late = []
    for s in subjects:
        qsub = q_all.filter(Attendance.subject_id == s.id)
        total = qsub.count()
        if total == 0:
            per_subject_overall.append(0)
            per_subject_present.append(0)
            per_subject_absent.append(0)
            per_subject_late.append(0)
        else:
            p = qsub.filter(Attendance.status == 'present').count()
            a = qsub.filter(Attendance.status == 'absent').count()
            l = qsub.filter(Attendance.status == 'late').count()
            per_subject_overall.append(round(p * 100 / total))
            per_subject_present.append(round(p * 100 / total))
            per_subject_absent.append(round(a * 100 / total))
            per_subject_late.append(round(l * 100 / total))

    # 2) حسب شهور السنة الحالية
    start_of_year = today.replace(month=1, day=1)
    months_labels = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '10', '11', '12']
    months_values = []
    for m in range(1, 13):
        m_start = today.replace(month=m, day=1)
        # نهاية الشهر: الشهر التالي - يوم
        if m == 12:
            from datetime import date as _date
            m_end = _date(today.year, 12, 31)
        else:
            from datetime import date as _date
            m_end = _date(today.year, m + 1, 1) - timedelta(days=1)
        qm = q_all.filter(Attendance.day >= m_start, Attendance.day <= m_end)
        total = qm.count()
        if total == 0:
            months_values.append(0)
        else:
            p = qm.filter(Attendance.status == 'present').count()
            months_values.append(round(p * 100 / total))

    # 3) حسب أيام الأسبوع (الاثنين=0 ... الأحد=6 وفق date.weekday) نعرض بالعربية
    weekdays_map = {0: 'الاثنين', 1: 'الثلاثاء', 2: 'الأربعاء', 3: 'الخميس', 4: 'الجمعة', 5: 'السبت', 6: 'الأحد'}
    weekdays_labels = [weekdays_map[i] for i in range(0,7)]
    weekdays_values = []
    for i in range(0,7):
        qw = q_all.filter(db.extract('dow', Attendance.day) == (i+1) % 7)  # PostgreSQL: 0=الأحد
        total = qw.count()
        if total == 0:
            weekdays_values.append(0)
        else:
            p = qw.filter(Attendance.status == 'present').count()
            weekdays_values.append(round(p * 100 / total))

    return render_template(
        'teacher/attendance_manage.html',
        teacher=teacher,
        subjects=subjects,
        subject_id=subject_id,
        day=day_str or today.strftime('%Y-%m-%d'),
        classroom_id=classroom_id,
        status=status,
        q=q,
        records=records,
        stats={
            'all': all_ratio,
            'today': today_ratio,
            'week': week_ratio,
            'month': month_ratio,
        },
        classrooms=classrooms,
        charts={
            'per_subject': {
                'labels': per_subject_labels,
                'overall': per_subject_overall,
                'present': per_subject_present,
                'absent': per_subject_absent,
                'late': per_subject_late,
            },
            'months': {
                'labels': months_labels,
                'values': months_values,
            },
            'weekdays': {
                'labels': weekdays_labels,
                'values': weekdays_values,
            },
        },
    )

@teacher_portal_bp.route('/attendance/manage/export/csv')
@teacher_only
def attendance_manage_export_csv():
    teacher = get_current_teacher()
    if not teacher:
        flash('تعذّر تحديد حساب المدرس المرتبط بهذا المستخدم', 'danger')
        return redirect(url_for('main.home'))
    subjects = _get_subjects_for_teacher(teacher)
    subject_ids = [s.id for s in subjects]
    subject_id = request.args.get('subject_id', type=int)
    day_str = request.args.get('day')
    q = (request.args.get('q') or '').strip()
    classroom_id = request.args.get('classroom_id', type=int)
    status = (request.args.get('status') or '').strip().lower()

    base_q = Attendance.query.filter(Attendance.teacher_id == teacher.id)
    if subject_ids:
        base_q = base_q.filter(Attendance.subject_id.in_(subject_ids))
    if subject_id:
        base_q = base_q.filter(Attendance.subject_id == subject_id)
    if classroom_id:
        base_q = base_q.filter(Attendance.classroom_id == classroom_id)
    if day_str:
        try:
            d = datetime.strptime(day_str, '%Y-%m-%d').date()
            base_q = base_q.filter(Attendance.day == d)
        except Exception:
            pass
    if status in ('present','absent','late'):
        base_q = base_q.filter(Attendance.status == status)
    if q:
        base_q = base_q.join(Student).filter(Student.name.ilike(f"%{q}%"))

    rows = base_q.order_by(Attendance.day.desc(), Attendance.created_at.desc()).all()
    # Build CSV
    import csv
    from io import StringIO
    si = StringIO()
    writer = csv.writer(si)
    writer.writerow(['Student','Subject','Status','Time','Period','Weekday','Date','Classroom'])
    for r in rows:
        writer.writerow([
            getattr(r.student, 'name', ''),
            getattr(r.subject, 'name', ''),
            r.status,
            (r.created_at.strftime('%H:%M') if getattr(r, 'created_at', None) else ''),
            '',
            (r.day.strftime('%A') if getattr(r, 'day', None) else ''),
            (r.day.strftime('%Y-%m-%d') if getattr(r, 'day', None) else ''),
            getattr(r.classroom, 'name', ''),
        ])
    from flask import Response
    filename = 'attendance_export.csv'
    return Response(
        si.getvalue(),
        mimetype='text/csv; charset=utf-8',
        headers={'Content-Disposition': f'attachment; filename={filename}'}
    )

@teacher_portal_bp.route('/attendance/manage/export/pdf')
@teacher_only
def attendance_manage_export_pdf():
    teacher = get_current_teacher()
    if not teacher:
        flash('تعذّر تحديد حساب المدرس المرتبط بهذا المستخدم', 'danger')
        return redirect(url_for('main.home'))
    subjects = _get_subjects_for_teacher(teacher)
    subject_ids = [s.id for s in subjects]
    subject_id = request.args.get('subject_id', type=int)
    day_str = request.args.get('day')
    q = (request.args.get('q') or '').strip()
    classroom_id = request.args.get('classroom_id', type=int)
    status = (request.args.get('status') or '').strip().lower()

    base_q = Attendance.query.filter(Attendance.teacher_id == teacher.id)
    if subject_ids:
        base_q = base_q.filter(Attendance.subject_id.in_(subject_ids))
    if subject_id:
        base_q = base_q.filter(Attendance.subject_id == subject_id)
    if classroom_id:
        base_q = base_q.filter(Attendance.classroom_id == classroom_id)
    if day_str:
        try:
            d = datetime.strptime(day_str, '%Y-%m-%d').date()
            base_q = base_q.filter(Attendance.day == d)
        except Exception:
            pass
    if status in ('present','absent','late'):
        base_q = base_q.filter(Attendance.status == status)
    if q:
        base_q = base_q.join(Student).filter(Student.name.ilike(f"%{q}%"))

    rows = base_q.order_by(Attendance.day.desc(), Attendance.created_at.desc()).all()

    # Render a simple HTML and convert to PDF via WeasyPrint
    from flask import render_template_string
    html = render_template_string(
        '''<html dir="rtl"><head><meta charset="utf-8"><style>
        body{font-family: DejaVu Sans, Arial, sans-serif}
        table{width:100%; border-collapse: collapse}
        th,td{border:1px solid #ddd; padding:6px; font-size:12px}
        th{background:#eef}
        </style></head><body>
        <h3>تقرير الحضور</h3>
        <table>
          <thead><tr>
            <th>الطالب</th><th>المادة</th><th>الحالة</th><th>الوقت</th><th>الحصة</th><th>اليوم</th><th>التاريخ</th><th>الفصل</th>
          </tr></thead>
          <tbody>
            {% for r in rows %}
              <tr>
                <td>{{ r.student.name if r.student else '' }}</td>
                <td>{{ r.subject.name if r.subject else '' }}</td>
                <td>{{ r.status }}</td>
                <td>{{ r.created_at.strftime('%H:%M') if r.created_at else '' }}</td>
                <td></td>
                <td>{{ r.day.strftime('%A') if r.day else '' }}</td>
                <td>{{ r.day.strftime('%Y-%m-%d') if r.day else '' }}</td>
                <td>{{ r.classroom.name if r.classroom else '' }}</td>
              </tr>
            {% endfor %}
          </tbody>
        </table>
        </body></html>''', rows=rows)
    from weasyprint import HTML
    pdf = HTML(string=html).write_pdf()
    from flask import Response
    return Response(pdf, mimetype='application/pdf', headers={'Content-Disposition': 'attachment; filename=attendance_export.pdf'})

@teacher_portal_bp.route('/teacher/api/attendance/student_stats')
@teacher_only
def api_student_stats():
    """API يُعيد إحصاءات حضور طالب محدد لدى هذا المدرّس لمواده فقط."""
    teacher = get_current_teacher()
    if not teacher:
        return jsonify({'ok': False, 'error': 'no-teacher'}), 400
    student_id = request.args.get('student_id', type=int)
    if not student_id:
        return jsonify({'ok': False, 'error': 'missing-student'}), 400
    subjects = _get_subjects_for_teacher(teacher)
    subject_ids = [s.id for s in subjects]
    if not subject_ids:
        return jsonify({'ok': True, 'data': {}})

    today = date.today()
    start_of_month = today.replace(day=1)
    start_of_year = today.replace(month=1, day=1)

    def pct(q):
        total = q.count()
        if total == 0:
            return 0
        present = q.filter(Attendance.status == 'present').count()
        return round(present * 100 / total)

    q_base = Attendance.query.filter(
        Attendance.teacher_id == teacher.id,
        Attendance.student_id == student_id,
        Attendance.subject_id.in_(subject_ids),
    )
    overall = pct(q_base)
    monthly = pct(q_base.filter(Attendance.day >= start_of_month))
    yearly = pct(q_base.filter(Attendance.day >= start_of_year))

    # لكل مادة
    per_subject = []
    for s in subjects:
        qb = q_base.filter(Attendance.subject_id == s.id)
        per_subject.append({
            'subject_id': s.id,
            'subject_name': s.name,
            'overall': pct(qb),
            'monthly': pct(qb.filter(Attendance.day >= start_of_month)),
            'yearly': pct(qb.filter(Attendance.day >= start_of_year)),
        })

    return jsonify({'ok': True, 'data': {
        'overall': overall,
        'monthly': monthly,
        'yearly': yearly,
        'per_subject': per_subject,
    }})


@teacher_portal_bp.route('/attendance', methods=['GET', 'POST'])
@teacher_only
def attendance():
    teacher = get_current_teacher()
    if not teacher:
        flash('تعذّر تحديد حساب المدرس المرتبط بهذا المستخدم', 'danger')
        return redirect(url_for('teacher_portal.dashboard'))

    # إعداد قوائم الفصول والمواد الخاصة بالمدرس (بشكل آمن)
    subjects = _get_subjects_for_teacher(teacher)
    classrooms = set()
    for s in subjects:
        for c in (getattr(s, 'classrooms', []) or []):
            classrooms.add(c)
    classrooms = list(classrooms)

    if request.method == 'POST':
        classroom_id = int(request.form.get('classroom_id'))
        subject_id = int(request.form.get('subject_id'))
        day_str = request.form.get('day') or date.today().strftime('%Y-%m-%d')
        day = datetime.strptime(day_str, '%Y-%m-%d').date()

        # تحقّق أنّ الفصل مرتبط بالمادة والمدرس يدرّسها
        subject_ids = [s.id for s in subjects]
        if subject_id not in subject_ids:
            flash('المادة غير مرتبطة بحسابك', 'danger')
            return redirect(url_for('teacher_portal.attendance'))

        classroom = Classroom.query.get_or_404(classroom_id)
        if subject_id not in [s.id for s in classroom.subjects]:
            flash('المادة غير مرتبطة بهذا الفصل', 'danger')
            return redirect(url_for('teacher_portal.attendance'))

        # قراءة حالات الحضور لكل طالب
        students = Student.query.filter_by(classroom_id=classroom_id).all()
        for st in students:
            status = request.form.get(f'status_{st.id}', 'present')
            notes = request.form.get(f'notes_{st.id}', '')
            # upsert
            rec = Attendance.query.filter_by(student_id=st.id, subject_id=subject_id, day=day).first()
            if not rec:
                rec = Attendance(student_id=st.id, classroom_id=classroom_id, subject_id=subject_id, teacher_id=teacher.id, day=day)
                db.session.add(rec)
            rec.status = status
            rec.notes = notes or None
        # حفظ حضور المدرس (upsert)
        tch = TeacherAttendance.query.filter_by(teacher_id=teacher.id, subject_id=subject_id, day=day).first()
        if not tch:
            tch = TeacherAttendance(teacher_id=teacher.id, classroom_id=classroom_id, subject_id=subject_id, day=day)
            db.session.add(tch)
        # الحالة الافتراضية للمدرس "present"
        tch.status = 'present'
        # تأكد من ربط الفصل المختار
        tch.classroom_id = classroom_id

        db.session.commit()
        flash('تم حفظ الحضور بنجاح', 'success')
        return redirect(url_for('teacher_portal.attendance', classroom_id=classroom_id, subject_id=subject_id, day=day.strftime('%Y-%m-%d')))

    # GET
    classroom_id = request.args.get('classroom_id', type=int)
    subject_id = request.args.get('subject_id', type=int)
    day = request.args.get('day') or date.today().strftime('%Y-%m-%d')

    students = []
    records = {}
    if classroom_id and subject_id:
        students = Student.query.filter_by(classroom_id=classroom_id).all()
        for rec in Attendance.query.filter_by(subject_id=subject_id, day=datetime.strptime(day, '%Y-%m-%d').date()).all():
            records[rec.student_id] = rec

    return render_template('teacher/attendance.html', subjects=subjects, classrooms=classrooms, students=students, records=records, classroom_id=classroom_id, subject_id=subject_id, day=day)


@teacher_portal_bp.route('/grades', methods=['GET', 'POST'])
@teacher_only
def grades():
    teacher = get_current_teacher()
    if not teacher:
        flash('تعذّر تحديد حساب المدرس المرتبط بهذا المستخدم', 'danger')
        return redirect(url_for('teacher_portal.dashboard'))

    subjects = _get_subjects_for_teacher(teacher)
    classrooms = set()
    for s in subjects:
        for c in (getattr(s, 'classrooms', []) or []):
            classrooms.add(c)
    classrooms = list(classrooms)

    if request.method == 'POST':
        classroom_id = int(request.form.get('classroom_id'))
        subject_id = int(request.form.get('subject_id'))
        exam_id = request.form.get('exam_id', type=int)

        # التحقق من حالة الامتحان لقفل الدرجات
        exam = None
        if exam_id:
            exam = ExamSchedule.query.get(exam_id)
            if not exam or exam.teacher_id != teacher.id or exam.subject_id != subject_id or exam.classroom_id != classroom_id:
                flash('بيانات الامتحان غير صحيحة لهذه العملية', 'danger')
                return redirect(url_for('teacher_portal.grades', classroom_id=classroom_id, subject_id=subject_id, exam_id=exam_id))
            # منع التعديل في الحالات غير المسموح بها
            if exam.dynamic_status not in ['مجدول', 'اليوم']:
                # في حال منتهي، قفل تلقائي للسجلات
                if exam.dynamic_status == 'منتهي':
                    locked_any = False
                    for g in Grade.query.filter_by(exam_schedule_id=exam_id, subject_id=subject_id, classroom_id=classroom_id).all():
                        if not g.locked_at:
                            g.locked_at = datetime.utcnow()
                            locked_any = True
                    if locked_any:
                        db.session.commit()
                flash('لا يمكن تعديل الدرجات بعد بدء/انتهاء/إلغاء الامتحان', 'warning')
                return redirect(url_for('teacher_portal.grades', classroom_id=classroom_id, subject_id=subject_id, exam_id=exam_id))

        students = Student.query.filter_by(classroom_id=classroom_id).all()
        for st in students:
            score_val = request.form.get(f'score_{st.id}')
            max_score_val = request.form.get(f'max_{st.id}', '100')
            if score_val is None or score_val == '':
                continue
            try:
                score = float(score_val)
                max_score = float(max_score_val)
            except ValueError:
                continue
            rec = Grade.query.filter_by(student_id=st.id, subject_id=subject_id, exam_schedule_id=exam_id).first()
            if not rec:
                rec = Grade(student_id=st.id, classroom_id=classroom_id, subject_id=subject_id, exam_schedule_id=exam_id, teacher_id=teacher.id)
                db.session.add(rec)
            if rec.locked_at:
                continue  # لا تعديل على المقفلة
            rec.score = score
            rec.max_score = max_score
        db.session.commit()
        flash('تم حفظ الدرجات بنجاح', 'success')
        return redirect(url_for('teacher_portal.grades', classroom_id=classroom_id, subject_id=subject_id, exam_id=exam_id))

    classroom_id = request.args.get('classroom_id', type=int)
    subject_id = request.args.get('subject_id', type=int)
    exam_id = request.args.get('exam_id', type=int)

    students = []
    exams = []
    grades_map = {}

    if subject_id:
        exams = ExamSchedule.query.filter_by(subject_id=subject_id, teacher_id=teacher.id).order_by(ExamSchedule.exam_date.desc()).all()
    if classroom_id and subject_id:
        students = Student.query.filter_by(classroom_id=classroom_id).all()
        for g in Grade.query.filter_by(subject_id=subject_id, classroom_id=classroom_id).all():
            grades_map[(g.student_id, g.exam_schedule_id)] = g

    # قفل تلقائي للدرجات عند انتهاء الامتحان (في العرض)
    if exam_id:
        exam = ExamSchedule.query.get(exam_id)
        if exam and exam.teacher_id == (get_current_teacher().id if get_current_teacher() else None) and exam.dynamic_status == 'منتهي':
            locked_any = False
            for g in Grade.query.filter_by(exam_schedule_id=exam_id, subject_id=subject_id, classroom_id=classroom_id).all():
                if not g.locked_at:
                    g.locked_at = datetime.utcnow()
                    locked_any = True
            if locked_any:
                db.session.commit()

    return render_template('teacher/grades.html', subjects=subjects, classrooms=classrooms, students=students, exams=exams, grades_map=grades_map, classroom_id=classroom_id, subject_id=subject_id, exam_id=exam_id)


@teacher_portal_bp.route('/messages', methods=['GET', 'POST'])
@teacher_only
def messages():
    if request.method == 'POST':
        body = (request.form.get('body') or '').strip()
        if not body:
            flash('يرجى كتابة محتوى الرسالة', 'danger')
            return redirect(url_for('teacher_portal.messages'))

        # معالجة المرفق (صورة أو PDF)
        attach_marker = ''
        file = request.files.get('attachment')
        if file and file.filename:
            filename = secure_filename(file.filename)
            ext = (os.path.splitext(filename)[1] or '').lower()
            allowed = {'.png', '.jpg', '.jpeg', '.gif', '.pdf'}
            if ext not in allowed:
                flash('نوع الملف غير مدعوم. المسموح: صور أو PDF', 'danger')
                return redirect(url_for('teacher_portal.messages'))
            # مسار الحفظ داخل static ليتاح عبر url_for('static', ...)
            static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')
            upload_dir = os.path.join(static_dir, 'uploads', 'messages')
            os.makedirs(upload_dir, exist_ok=True)
            # تفادي التصادم بإضافة طابع زمني
            ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
            safe_name = f"{ts}_{filename}"
            save_path = os.path.join(upload_dir, safe_name)
            file.save(save_path)
            # رابط الوصول عبر static
            attachment_url = url_for('static', filename=f'uploads/messages/{safe_name}')
            attach_marker = f"\nATTACHMENT: {attachment_url}\n"

        # توليد عنوان تلقائي (لا نعرضه في الواجهة، لكنه مطلوب في قاعدة البيانات)
        auto_subject = (body[:60] + '…') if len(body) > 60 else (body or 'بدون عنوان')

        msg = Message(
            sender_user_id=current_user.id,
            to_role='admin',
            subject=auto_subject,
            body=body + attach_marker
        )
        db.session.add(msg)
        db.session.commit()
        flash('تم إرسال رسالتك إلى الإدارة', 'success')
        return redirect(url_for('teacher_portal.messages'))
    sent = Message.query.filter_by(sender_user_id=current_user.id).order_by(Message.created_at.desc()).all()
    return render_template('teacher/messages.html', sent=sent)

@teacher_portal_bp.route('/api/messages/thread')
@teacher_only
def api_messages_thread_teacher():
    """واجهة API للمدرس تعرض المحادثة بينه وبين الإدارة. تدعم since=ISO8601."""
    from datetime import datetime
    since = request.args.get('since')
    try:
        since_dt = datetime.fromisoformat(since) if since else None
    except Exception:
        since_dt = None

    # رسائل صادرة من المدرس إلى الإدارة OR ردود الإدارة إلى هذا المدرس
    q = Message.query.filter(
        (
            (Message.sender_user_id == current_user.id) & (Message.to_role == 'admin')
        ) |
        (
            (Message.to_role == 'teacher') & (Message.recipient_user_id == current_user.id)
        )
    )
    if since_dt is not None:
        q = q.filter(Message.created_at > since_dt)
    q = q.order_by(Message.created_at.asc())
    rows = q.all()

    # تعليم ردود الإدارة إلى هذا المدرس كمقروءة عند الجلب
    any_updated = False
    for m in rows:
        if (m.to_role == 'teacher') and (m.recipient_user_id == current_user.id) and (not m.is_read):
            m.is_read = True
            m.read_at = datetime.utcnow()
            any_updated = True
    if any_updated:
        db.session.commit()

    def serialize(m):
        body = m.body or ''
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

@teacher_portal_bp.route('/api/messages/unread_count')
@teacher_only
def api_unread_count():
    """عدد ردود الإدارة التي لم يقرأها هذا المدرس بعد."""
    cnt = Message.query.filter(
        (Message.to_role == 'teacher') &
        (Message.recipient_user_id == current_user.id) &
        (Message.is_read == False)
    ).count()
    return jsonify({'unread_count': cnt})

# ===== إشعارات المدرّس (TeacherNotification) =====
@teacher_portal_bp.route('/api/notifications/list')
@teacher_only
def api_notifications_list():
    """إرجاع أحدث إشعارات المدرّس الحالي (افتراضي 10)."""
    limit = request.args.get('limit', default=10, type=int)
    rows = TeacherNotification.query.filter_by(recipient_user_id=current_user.id) \
        .order_by(TeacherNotification.created_at.desc()) \
        .limit(max(1, min(limit, 50))).all()
    return jsonify({'notifications': [r.to_dict() for r in rows]})

@teacher_portal_bp.route('/api/notifications/unread_count')
@teacher_only
def api_notifications_unread_count():
    c = db.session.query(db.func.count(TeacherNotification.id)) \
        .filter_by(recipient_user_id=current_user.id, is_read=False).scalar() or 0
    return jsonify({'unread': int(c)})

# بث إشعارات فورية عبر Server-Sent Events (SSE)
@teacher_portal_bp.route('/api/notifications/stream')
@teacher_only
def api_notifications_stream():
    """قناة SSE تبث إشعارات TeacherNotification الجديدة للمدرّس الحالي.

    تنسيق الإرسال: event: notification + data: JSON {title, body, url, id, created_at}
    """
    def event_stream(start_from: datetime | None):
        last_dt = start_from or datetime.utcnow()
        # حلقة قصيرة العمر لتجنب إبقاء الاتصال مفتوحًا للأبد (يعاد الاتصال تلقائياً من EventSource)
        end_at = time.time() + 55  # ~55 ثانية
        while time.time() < end_at:
            # جلب جديدة منذ آخر طابع زمني
            rows = TeacherNotification.query \
                .filter(TeacherNotification.recipient_user_id == current_user.id) \
                .filter(TeacherNotification.created_at > last_dt) \
                .order_by(TeacherNotification.created_at.asc()) \
                .all()
            for r in rows:
                payload = {
                    'id': r.id,
                    'title': r.title,
                    'body': r.body,
                    'url': r.url,
                    'created_at': r.created_at.isoformat() if r.created_at else None,
                }
                yield f"event: notification\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
                if r.created_at:
                    last_dt = r.created_at
            # نبض للحفاظ على الاتصال حيًا
            yield "event: ping\ndata: {}\n\n"
            time.sleep(3)

    # تحديد نقطة البداية من بارام منذ أو الآن
    since = request.args.get('since')
    try:
        since_dt = datetime.fromisoformat(since) if since else None
    except Exception:
        since_dt = None

    from flask import Response
    headers = {
        'Content-Type': 'text/event-stream; charset=utf-8',
        'Cache-Control': 'no-cache',
        'X-Accel-Buffering': 'no',  # لتعطيل البفرينغ في بعض الخوادم
    }
    return Response(event_stream(since_dt), headers=headers)

@teacher_portal_bp.route('/api/notifications/mark_read/<int:nid>', methods=['POST'])
@teacher_only
def api_notifications_mark_read(nid: int):
    n = TeacherNotification.query.get_or_404(nid)
    if n.recipient_user_id != current_user.id:
        return jsonify({'success': False, 'message': 'صلاحية غير كافية'}), 403
    n.is_read = True
    db.session.commit()
    return jsonify({'success': True})

@teacher_portal_bp.route('/api/messages/<int:message_id>/delete', methods=['POST'])
@teacher_only
def api_delete_message_teacher(message_id):
    """حذف رسالة من واجهة المدرّس بشرط أن يكون المرسل هو المستخدم الحالي (teacher).

    لا يُسمح للمدرّس بحذف رسائل الإدارة حفاظًا على السجل.
    """
    from app.models import Message
    m = Message.query.get_or_404(message_id)
    if m.sender_user_id != current_user.id:
        return jsonify({'ok': False, 'error': 'غير مسموح بحذف هذه الرسالة'}), 403
    try:
        db.session.delete(m)
        db.session.commit()
        return jsonify({'ok': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'ok': False, 'error': str(e)}), 500

@teacher_portal_bp.route('/api/messages/<int:message_id>/like', methods=['POST'])
@teacher_only
def api_like_message_teacher(message_id):
    """إرسال إعجاب (👍) كردّ فوري من المدرّس.

    المنطق:
    - إذا كانت الرسالة موجهة للإدارة (to_role='admin'): نرسل 👍 إلى الإدارة برسالة جديدة (to_role='admin', بلا recipient).
    - إذا كانت الرسالة من الإدارة إلى المدرّس (to_role='teacher' + recipient_user_id=current_user.id): نرسل 👍 كذلك إلى الإدارة.
    """
    from app.models import Message
    m = Message.query.get_or_404(message_id)
    # في الحالتين سنرسل إلى الإدارة كجهة مستهدفة
    try:
        like_msg = Message(
            sender_user_id=current_user.id,
            to_role='admin',
            subject='👍',
            body='👍'
        )
        db.session.add(like_msg)
        db.session.commit()
        return jsonify({'ok': True, 'message_id': like_msg.id})
    except Exception as e:
        db.session.rollback()
        return jsonify({'ok': False, 'error': str(e)}), 500


# تم حذف مسار صفحة حساب المدرّس بطلب صريح من العميل.


@teacher_portal_bp.route('/translator')
@teacher_only
def translator():
    # يمكن إعادة استخدام قالب الإدارة
    return render_template('admin/translator.html')

@teacher_portal_bp.route('/profile', methods=['GET', 'POST'])
@teacher_only
def profile():
    teacher = get_current_teacher()
    if not teacher:
        flash('تعذّر تحديد حساب المدرّس المرتبط بهذا المستخدم', 'danger')
        return redirect(url_for('teacher_portal.dashboard'))

    if request.method == 'POST':
        full_name = (request.form.get('full_name') or '').strip()
        phone = (request.form.get('phone') or '').strip()
        email = (request.form.get('email') or '').strip()
        password = (request.form.get('password') or '').strip()
        age_val = (request.form.get('age') or '').strip()

        # تحديث Teacher
        if full_name:
            teacher.full_name = full_name
        teacher.phone = phone or None
        # تحديث العمر إذا كان الحقل متاحاً في النموذج
        if hasattr(teacher, 'age'):
            try:
                teacher.age = int(age_val) if age_val else None
            except ValueError:
                flash('العمر يجب أن يكون رقمًا صحيحًا', 'warning')

        # تحديث User (البريد وكلمة السر)
        try:
            if email:
                current_user.email = email
            if password:
                current_user.set_password(password)
            db.session.commit()
            flash('تم تحديث بيانات الملف الشخصي بنجاح', 'success')
            return redirect(url_for('teacher_portal.profile'))
        except Exception as e:
            db.session.rollback()
            flash('حدث خطأ أثناء التحديث: ' + str(e), 'danger')

    return render_template('teacher/profile.html', teacher=teacher, user=current_user)
