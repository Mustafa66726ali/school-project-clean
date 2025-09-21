from flask import Blueprint, render_template, request, make_response, url_for, jsonify, abort
import logging
from flask_login import login_required
from app.controllers.admin_controller import admin_required
from app import db
from datetime import datetime, timedelta

# ملاحظة: سنستورد النماذج داخل الدوال لتجنّب الاستيراد الحلقي

reports_bp = Blueprint('reports', __name__, url_prefix='/admin/reports')


def _subjects_data(q: str | None, min_classes: int | None):
    """يحضر بيانات تقرير المواد (rows + summary) وفق الفلاتر."""
    from app.models.subject import Subject
    q = (q or '').strip()

    query = Subject.query
    if q:
        query = query.filter(Subject.name.ilike(f'%{q}%'))

    subjects = query.all()

    rows = []
    total_classes = 0
    total_teachers = 0
    for s in subjects:
        class_cnt = len(getattr(s, 'classrooms', []))
        teacher_cnt = len(getattr(s, 'teachers', []))
        if min_classes is not None and class_cnt < min_classes:
            continue
        rows.append({
            'id': s.id,
            'name': s.name,
            'class_count': class_cnt,
            'teacher_count': teacher_cnt,
        })
        total_classes += class_cnt
        total_teachers += teacher_cnt

    summary = {
        'subjects_count': len(rows),
        'total_classes': total_classes,
        'total_teachers': total_teachers,
    }
    return rows, summary


@reports_bp.route('/')
@admin_required
def index():
    # اجلب بيانات حقيقية للوحة التحكم لعرضها فوراً في الصفحة
    try:
        data = _dashboard_data()
    except Exception:
        logging.exception("فشل تجهيز بيانات لوحة التقارير")
        data = None
    return render_template('admin/reports/index.html', dash=data)


# صفحة معاينة عامة لعرض أي تقرير PDF داخل التطبيق مع أزرار طباعة/تنزيل
@reports_bp.route('/preview')
@admin_required
def preview():
    title = request.args.get('title', 'معاينة التقرير')
    pdf = request.args.get('pdf')
    if not pdf:
        abort(400, description='missing pdf url')
    # نمرر رابط الـ PDF كما هو ليُعرض داخل iframe
    return render_template('admin/reports/preview.html', title=title, pdf_url=pdf)


# ====== أدوات توليد الرسوم للـ PDF باستخدام Plotly + Kaleido ======
def _mpl_colors():
    return ['#4e54c8','#8f94fb','#26c6da','#ffb300','#66bb6a','#ef5350','#ab47bc','#5c6bc0','#43a047','#ef6c00']


def _render_chart_png(fig_maker):
    """ينشئ صورة للرسم عبر Plotly وKaleido ويعيد data URI.
    fig_maker: دالة لا تستقبل وسيطات وتعيد كائن Figure لِـ Plotly.
    """
    try:
        import base64
        import urllib.parse as _urlparse
        import plotly.io as pio  # type: ignore
        fig = fig_maker()
        # محاولة توليد PNG أولاً
        try:
            png_bytes = pio.to_image(fig, format='png', scale=2)
            b64 = base64.b64encode(png_bytes).decode('ascii')
            return f"data:image/png;base64,{b64}"
        except Exception:
            logging.exception("Plotly: فشل توليد PNG، سيتم المحاولة بصيغة SVG")
            try:
                svg_bytes = pio.to_image(fig, format='svg', scale=1)
                svg_text = svg_bytes.decode('utf-8')
                data = _urlparse.quote(svg_text)
                return f"data:image/svg+xml;charset=utf-8,{data}"
            except Exception:
                logging.exception("Plotly: فشل فولباك SVG أيضاً")
                return None
    except Exception:
        logging.exception("فشل عام في روتين توليد الرسم البياني (Plotly)")
        return None


def _mk_bar_plotly(labels, values, colors, title):
    import plotly.graph_objects as go  # type: ignore
    fig = go.Figure(data=[go.Bar(x=labels, y=values, marker_color=colors)])
    fig.update_layout(
        title=title,
        template='plotly_white',
        margin=dict(l=20, r=20, t=40, b=20),
        xaxis_tickangle=-30,
        height=320,
    )
    fig.update_xaxes(tickfont=dict(size=10))
    fig.update_yaxes(tickfont=dict(size=10))
    return fig


def _mk_pie_plotly(labels, values, colors, title):
    import plotly.graph_objects as go  # type: ignore
    if sum(values) <= 0:
        values = [1]
        labels = ['لا بيانات']
        colors = ['#cccccc']
    fig = go.Figure(data=[go.Pie(labels=labels, values=values, marker=dict(colors=colors), hole=0.35, textinfo='percent+label')])
    fig.update_layout(title=title, template='plotly_white', margin=dict(l=20, r=20, t=40, b=20), height=360)
    return fig


def _build_finance_charts(summary, expenses_rows):
    colors = _mpl_colors()
    # بار: إيرادات مقابل مصروفات مستهلكة
    total_revenues = float(getattr(summary, 'total_revenues', 0.0) or 0.0)
    total_consumed = float(getattr(summary, 'total_consumed_balance', 0.0) or 0.0)
    bar = _render_chart_png(lambda: _mk_bar_plotly(['الإيرادات','المصروفات'], [total_revenues, total_consumed], [colors[8], colors[5]], 'إيرادات مقابل مصروفات'))
    # دونات/باي: توزيع المصروفات حسب الفئة
    by_cat = {}
    for e in expenses_rows:
        by_cat[e['category']] = by_cat.get(e['category'], 0.0) + float(e['amount'] or 0.0)
    labels = list(by_cat.keys())[:10]
    values = [by_cat[k] for k in labels]
    pie = _render_chart_png(lambda: _mk_pie_plotly(labels, values, colors[:max(3, len(labels))], 'توزيع المصروفات'))
    return { 'bar': bar, 'pie': pie }


def _build_teachers_charts(rows, summary):
    colors = _mpl_colors()
    # دونات: رواتب/حوافز/سلفيات
    labels = ['رواتب شهرية','حوافز','سلفيات']
    values = [summary['total_monthly_salaries'], summary['total_bonuses'], summary['total_advances']]
    pie = _render_chart_png(lambda: _mk_pie_plotly(labels, values, [colors[0],colors[2],colors[5]], 'تفصيل مالي'))
    # بار: عدد المواد لكل مدرس (أعلى 10)
    top = sorted(rows, key=lambda r: r.get('subjects_count',0), reverse=True)[:10]
    blabels = [r['name'] for r in top]
    bvalues = [r.get('subjects_count',0) for r in top]
    bar = _render_chart_png(lambda: _mk_bar_plotly(blabels, bvalues, [colors[i % len(colors)] for i in range(len(bvalues))], 'عدد المواد (أعلى 10)'))
    return { 'pie': pie, 'bar': bar }


def _build_students_charts(rows, summary):
    colors = _mpl_colors()
    labels = ['مدفوع','غير مدفوع']
    values = [summary.get('paid_count',0), summary.get('unpaid_count',0)]
    pie = _render_chart_png(lambda: _mk_pie_plotly(labels, values, [colors[8], colors[5]], 'حالة الرسوم'))
    return { 'pie': pie }


def _build_exams_charts(rows, summary):
    colors = _mpl_colors()
    counts = summary.get('status_counts', {})
    labels = list(counts.keys())
    values = [counts[k] for k in labels]
    pie = _render_chart_png(lambda: _mk_pie_plotly(labels, values, [colors[i % len(colors)] for i in range(len(values))], 'توزيع الحالات'))
    return { 'pie': pie }


def _build_timetables_charts(rows, summary):
    colors = _mpl_colors()
    # هيستوجرام لعدد الحصص
    buckets = {}
    for r in rows:
        k = int(r.get('periods_count') or 0)
        buckets[k] = buckets.get(k,0) + 1
    labels = sorted(buckets.keys())
    values = [buckets[k] for k in labels]
    bar = _render_chart_png(lambda: _mk_bar_plotly([str(k) for k in labels], values, [colors[2] for _ in values], 'توزيع عدد الحصص'))
    return { 'bar': bar }


def _build_classrooms_charts(rows, summary):
    colors = _mpl_colors()
    # بار: أعلى 10 فصول بعدد الطلاب
    top = sorted(rows, key=lambda r: r.get('student_count',0), reverse=True)[:10]
    labels = [r['name'] for r in top]
    values = [r.get('student_count',0) for r in top]
    bar = _render_chart_png(lambda: _mk_bar_plotly(labels, values, [colors[i % len(colors)] for i in range(len(values))], 'أعلى 10 فصول'))
    return { 'bar': bar }


# تم الاستغناء عن نسخ Matplotlib من الدوال أدناه لصالح Plotly


# بيانات لوحة التحكم الإحصائية
def _dashboard_data():
    """إعداد بيانات إحصائية حقيقية للوحة التحكم.
    يتم التجميع في بايثون لتجنب اختلافات دوال SQL بين المحركات.
    """
    from app.models.financial import Receipt, Expense
    from app.models.student import Student
    from app.models.classroom import Classroom
    from app.models.teacher_bonus import TeacherBonus
    from app.models.teacher_advance import TeacherAdvance

    now = datetime.utcnow()
    # بداية الشهر الحالية مع إرجاع 11 شهرًا للخلف (إجمالي 12)
    this_month_start = datetime(now.year, now.month, 1)
    months = []
    month_keys = []
    # مفاتيح بصيغة YYYY-MM للثبات
    for i in range(11, -1, -1):
        m = this_month_start - timedelta(days=30 * i)
        key = f"{m.year:04d}-{m.month:02d}"
        month_keys.append(key)
        # تسميات عربية مختصرة
        ar_months = ['ينا', 'فبر', 'مار', 'أبر', 'ماي', 'يون', 'يول', 'أغس', 'سبت', 'أكت', 'نوف', 'ديس']
        months.append(ar_months[m.month - 1])

    # تحضير مجاميع شهرية
    rev_by_month = {k: 0.0 for k in month_keys}
    exp_by_month = {k: 0.0 for k in month_keys}

    earliest = datetime.strptime(month_keys[0] + '-01', '%Y-%m-%d')

    # إيرادات من الإيصالات
    receipts = (
        db.session.query(Receipt)
        .filter(Receipt.payment_date >= earliest)
        .all()
    )
    for r in receipts:
        if not r.payment_date:
            continue
        key = f"{r.payment_date.year:04d}-{r.payment_date.month:02d}"
        if key in rev_by_month:
            rev_by_month[key] += float(r.amount or 0.0)

    # مصروفات
    expenses = (
        db.session.query(Expense)
        .filter(Expense.expense_date >= earliest)
        .all()
    )
    for e in expenses:
        if not e.expense_date:
            continue
        key = f"{e.expense_date.year:04d}-{e.expense_date.month:02d}"
        if key in exp_by_month:
            exp_by_month[key] += float(e.amount or 0.0)

    rev_series = [round(rev_by_month[k], 2) for k in month_keys]
    exp_series = [round(exp_by_month[k], 2) for k in month_keys]

    # توزيع الطلاب حسب نوع الفصل
    students = db.session.query(Student).all()
    distribution = {}
    for s in students:
        try:
            ctype = getattr(s.classroom, 'type', None)  # ابتدائي/متوسط/...
        except Exception:
            ctype = None
        ctype = ctype or 'غير محدد'
        distribution[ctype] = distribution.get(ctype, 0) + 1
    dist_labels = list(distribution.keys())
    dist_values = [distribution[k] for k in dist_labels]

    # حوافز/سلفيات آخر 6 أشهر
    def last_n_month_keys(n):
        keys = []
        base = this_month_start
        for i in range(n - 1, -1, -1):
            m = base - timedelta(days=30 * i)
            keys.append(f"{m.year:04d}-{m.month:02d}")
        labels = [months[-n + idx] for idx in range(n)] if len(months) >= n else keys
        return keys, labels

    k6, m6_labels = last_n_month_keys(6)
    bonus_by_month = {k: 0.0 for k in k6}
    adv_by_month = {k: 0.0 for k in k6}
    earliest6 = datetime.strptime(k6[0] + '-01', '%Y-%m-%d')

    bonuses = (
        db.session.query(TeacherBonus)
        .filter(TeacherBonus.bonus_date >= earliest6)
        .all()
    )
    for b in bonuses:
        key = f"{b.bonus_date.year:04d}-{b.bonus_date.month:02d}"
        if key in bonus_by_month:
            bonus_by_month[key] += float(b.amount or 0.0)

    advances = (
        db.session.query(TeacherAdvance)
        .filter(TeacherAdvance.advance_date >= earliest6)
        .all()
    )
    for a in advances:
        key = f"{a.advance_date.year:04d}-{a.advance_date.month:02d}"
        if key in adv_by_month:
            adv_by_month[key] += float(a.amount or 0.0)

    bonus_series = [round(bonus_by_month[k], 2) for k in k6]
    adv_series = [round(adv_by_month[k], 2) for k in k6]

    # إشغال الفصول
    classes = db.session.query(Classroom).all()
    occupancy = []
    for c in classes:
        max_s = int(getattr(c, 'max_students', 0) or 0)
        cur_s = int(getattr(c, 'student_count', 0) or 0)
        pct = round((cur_s / max_s * 100.0), 2) if max_s > 0 else 0.0
        occupancy.append((getattr(c, 'name', f'فصل {c.id}') or f'فصل {c.id}', pct))
    # نأخذ حتى 8 عناصر لعرض واضح
    occ_labels = [x[0] for x in occupancy[:8]]
    occ_values = [x[1] for x in occupancy[:8]]

    # KPIs
    try:
        from app.models.financial import FinancialSummary
        available_balance = float(FinancialSummary.get_available_balance())
    except Exception:
        available_balance = float(sum(rev_series) - sum(exp_series))

    return {
        'revenue_expense': {
            'months': months,
            'revenues': rev_series,
            'expenses': exp_series,
        },
        'students_distribution': {
            'labels': dist_labels,
            'values': dist_values,
        },
        'bonuses_advances': {
            'months': m6_labels,
            'bonuses': bonus_series,
            'advances': adv_series,
        },
        'classrooms_occupancy': {
            'labels': occ_labels,
            'values': occ_values,
        },
        'kpis': {
            'total_revenues_12m': round(sum(rev_series), 2),
            'total_expenses_12m': round(sum(exp_series), 2),
            'available_balance': round(available_balance, 2),
            'students_count': len(students),
        }
    }


@reports_bp.route('/dashboard.json')
@admin_required
def dashboard_json():
    data = _dashboard_data()
    return jsonify(data)


@reports_bp.route('/subjects')
@admin_required
def subjects_report():
    # فلاتر بسيطة عبر الـ query params
    q = request.args.get('q', '', type=str)
    min_classes = request.args.get('min_classes', type=int)
    rows, summary = _subjects_data(q, min_classes)

    return render_template('admin/reports/subjects.html', rows=rows, summary=summary, q=q, min_classes=min_classes)


@reports_bp.route('/subjects.csv')
@admin_required
def subjects_report_csv():
    import csv
    from io import StringIO

    q = request.args.get('q', '', type=str)
    min_classes = request.args.get('min_classes', type=int)
    rows, _ = _subjects_data(q, min_classes)

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'الاسم', 'عدد الفصول', 'عدد المدرسين'])
    for r in rows:
        writer.writerow([r['id'], r['name'], r['class_count'], r['teacher_count']])

    resp = make_response(output.getvalue())
    resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
    resp.headers['Content-Disposition'] = 'attachment; filename=subjects_report.csv'
    return resp


@reports_bp.route('/subjects.pdf')
@admin_required
def subjects_report_pdf():
    # محاولة توليد PDF عبر WeasyPrint إن توفرت، وإلا إرجاع HTML كبديل
    q = request.args.get('q', '', type=str)
    min_classes = request.args.get('min_classes', type=int)
    rows, summary = _subjects_data(q, min_classes)
    charts = {}
    try:
        charts = _build_subjects_charts(rows, summary)
    except Exception:
        charts = {}
    html = render_template('admin/reports/subjects_pdf.html',
                           rows=rows,
                           summary=summary,
                           charts=charts,
                           source_url=url_for('reports.subjects_report', _external=False,
                                              q=q or None, min_classes=min_classes),
                           generated_at=datetime.utcnow().strftime('%Y-%m-%d %H:%M'))
    try:
        from weasyprint import HTML  # type: ignore
        pdf = HTML(string=html, base_url=request.host_url).write_pdf()
        resp = make_response(pdf)
        resp.headers['Content-Type'] = 'application/pdf'
        disp = 'attachment' if request.args.get('dl') == '1' else 'inline'
        resp.headers['Content-Disposition'] = f"{disp}; filename=subjects_report.pdf"
        return resp
    except Exception:
        # بديل آمن في حال عدم توفر مكتبة PDF
        fallback = make_response(html)
        fallback.headers['Content-Type'] = 'text/html; charset=utf-8'
        return fallback


def _build_subjects_charts(rows, summary):
    colors = _mpl_colors()
    # بار: أعلى 10 مواد بعدد الفصول
    top = sorted(rows, key=lambda r: r.get('class_count',0), reverse=True)[:10]
    blabels = [r['name'] for r in top]
    bvalues = [r.get('class_count',0) for r in top]
    bar = _render_chart_png(lambda: _mk_bar_plotly(blabels, bvalues, [colors[i % len(colors)] for i in range(len(bvalues))], 'مواد ذات أكثر فصول'))
    # باي: توزيع المدرسين عبر المواد (حسب عدد المدرسين لكل مادة)
    labels = [r['name'] for r in rows[:10]]
    values = [r.get('teacher_count',0) for r in rows[:10]]
    pie = _render_chart_png(lambda: _mk_pie_plotly(labels, values, [colors[i % len(colors)] for i in range(len(values))], 'توزيع المدرسين حسب المواد'))
    return { 'bar': bar, 'pie': pie }


# تقارير المدرسين
def _teachers_data(q: str | None, contract_type: str | None):
    from app.models.teacher import Teacher
    q = (q or '').strip()
    contract_type = (contract_type or '').strip()

    query = Teacher.query
    if q:
        query = query.filter(Teacher.full_name.ilike(f'%{q}%'))
    if contract_type:
        query = query.filter(Teacher.contract_type == contract_type)

    teachers = query.all()
    rows = []
    total_salary = 0.0
    total_bonuses = 0.0
    total_advances = 0.0
    total_remaining_advances = 0.0
    for t in teachers:
        subjects_cnt = len(getattr(t, 'subjects', []))
        salary = float(t.monthly_salary) if getattr(t, 'monthly_salary', None) else 0.0
        total_salary += salary
        # استخدام دوال الرصيد المتاحة
        try:
            available_balance = float(t.get_available_balance_after_advances())
        except Exception:
            available_balance = 0.0
        # حوافز وسلفيات
        try:
            bonuses_sum = float(t.get_total_bonuses())
        except Exception:
            bonuses_sum = 0.0
        try:
            advances_sum = float(t.get_total_advances())
        except Exception:
            advances_sum = 0.0
        try:
            remaining_adv = float(t.get_remaining_advances())
        except Exception:
            remaining_adv = 0.0
        total_bonuses += bonuses_sum
        total_advances += advances_sum
        total_remaining_advances += remaining_adv
        rows.append({
            'id': t.id,
            'name': t.full_name,
            'contract_type': t.contract_type,
            'monthly_salary': salary,
            'subjects_count': subjects_cnt,
            'available_balance': available_balance,
            'bonuses_total': bonuses_sum,
            'advances_total': advances_sum,
            'remaining_advances': remaining_adv,
        })
    summary = {
        'teachers_count': len(rows),
        'total_monthly_salaries': total_salary,
        'total_bonuses': total_bonuses,
        'total_advances': total_advances,
        'total_remaining_advances': total_remaining_advances,
    }
    return rows, summary


@reports_bp.route('/teachers')
@admin_required
def teachers_report():
    q = request.args.get('q', '', type=str)
    contract_type = request.args.get('contract_type', '', type=str)
    rows, summary = _teachers_data(q, contract_type)
    return render_template('admin/reports/teachers.html', rows=rows, summary=summary, q=q, contract_type=contract_type)


@reports_bp.route('/teachers.csv')
@admin_required
def teachers_report_csv():
    import csv
    from io import StringIO
    q = request.args.get('q', '', type=str)
    contract_type = request.args.get('contract_type', '', type=str)
    rows, _ = _teachers_data(q, contract_type)
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'الاسم', 'نوع العقد', 'الراتب الشهري', 'عدد المواد', 'إجمالي الحوافز', 'إجمالي السلفيات', 'السلفيات المتبقية', 'الرصيد المتاح'])
    for r in rows:
        writer.writerow([r['id'], r['name'], r['contract_type'], r['monthly_salary'], r['subjects_count'], r['bonuses_total'], r['advances_total'], r['remaining_advances'], r['available_balance']])
    resp = make_response(output.getvalue())
    resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
    resp.headers['Content-Disposition'] = 'attachment; filename=teachers_report.csv'
    return resp


@reports_bp.route('/teachers.pdf')
@admin_required
def teachers_report_pdf():
    q = request.args.get('q', '', type=str)
    contract_type = request.args.get('contract_type', '', type=str)
    rows, summary = _teachers_data(q, contract_type)
    charts = {}
    try:
        charts = _build_teachers_charts(rows, summary)
    except Exception:
        charts = {}
    html = render_template('admin/reports/teachers_pdf.html', rows=rows, summary=summary, charts=charts)
    try:
        from weasyprint import HTML  # type: ignore
        pdf = HTML(string=html, base_url=request.host_url).write_pdf()
        resp = make_response(pdf)
        resp.headers['Content-Type'] = 'application/pdf'
        disp = 'attachment' if request.args.get('dl') == '1' else 'inline'
        resp.headers['Content-Disposition'] = f"{disp}; filename=teachers_report.pdf"
        return resp
    except Exception:
        fallback = make_response(html)
        fallback.headers['Content-Type'] = 'text/html; charset=utf-8'
        return fallback


# تقارير الطلاب
def _students_data(q: str | None, fees_status: str | None):
    from app.models.student import Student
    q = (q or '').strip()
    fees_status = (fees_status or '').strip()  # paid/unpaid/all

    query = Student.query
    if q:
        query = query.filter(Student.name.ilike(f'%{q}%'))
    if fees_status == 'paid':
        query = query.filter(Student.fees_paid == True)
    elif fees_status == 'unpaid':
        query = query.filter(Student.fees_paid == False)

    students = query.all()
    rows = []
    paid_count = 0
    unpaid_count = 0
    total_fees = 0.0
    total_remaining = 0.0
    for s in students:
        paid = bool(getattr(s, 'fees_paid', False))
        if paid:
            paid_count += 1
        else:
            unpaid_count += 1
        fees_amount = float(getattr(s, 'fees_amount', 0.0) or 0.0)
        remaining = float(getattr(s, 'remaining_fee', 0.0) or 0.0)
        total_fees += fees_amount
        total_remaining += remaining
        rows.append({
            'id': s.id,
            'name': s.name,
            'classroom_id': s.classroom_id,
            'fees_paid': paid,
            'fees_amount': fees_amount,
            'remaining_fee': remaining,
        })
    summary = {
        'students_count': len(rows),
        'paid_count': paid_count,
        'unpaid_count': unpaid_count,
        'total_fees': total_fees,
        'total_remaining': total_remaining,
    }
    return rows, summary


@reports_bp.route('/students')
@admin_required
def students_report():
    q = request.args.get('q', '', type=str)
    fees_status = request.args.get('fees_status', 'all', type=str)
    rows, summary = _students_data(q, fees_status)
    return render_template('admin/reports/students.html', rows=rows, summary=summary, q=q, fees_status=fees_status)


@reports_bp.route('/students.csv')
@admin_required
def students_report_csv():
    import csv
    from io import StringIO
    q = request.args.get('q', '', type=str)
    fees_status = request.args.get('fees_status', 'all', type=str)
    rows, _ = _students_data(q, fees_status)
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'الاسم', 'الفصل', 'الرسوم مدفوعة', 'إجمالي الرسوم', 'المتبقي'])
    for r in rows:
        writer.writerow([r['id'], r['name'], r['classroom_id'], 'نعم' if r['fees_paid'] else 'لا', r['fees_amount'], r['remaining_fee']])
    resp = make_response(output.getvalue())
    resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
    resp.headers['Content-Disposition'] = 'attachment; filename=students_report.csv'
    return resp


@reports_bp.route('/students.pdf')
@admin_required
def students_report_pdf():
    q = request.args.get('q', '', type=str)
    fees_status = request.args.get('fees_status', 'all', type=str)
    rows, summary = _students_data(q, fees_status)
    charts = {}
    try:
        charts = _build_students_charts(rows, summary)
    except Exception:
        charts = {}
    html = render_template('admin/reports/students_pdf.html', rows=rows, summary=summary, charts=charts)
    try:
        from weasyprint import HTML  # type: ignore
        pdf = HTML(string=html, base_url=request.host_url).write_pdf()
        resp = make_response(pdf)
        resp.headers['Content-Type'] = 'application/pdf'
        disp = 'attachment' if request.args.get('dl') == '1' else 'inline'
        resp.headers['Content-Disposition'] = f"{disp}; filename=students_report.pdf"
        return resp
    except Exception:
        fallback = make_response(html)
        fallback.headers['Content-Type'] = 'text/html; charset=utf-8'
        return fallback


# تقارير الامتحانات
def _exams_data(q: str | None, status: str | None):
    from app.models.exam_schedule import ExamSchedule
    q = (q or '').strip()
    status = (status or '').strip()

    query = ExamSchedule.query
    if q:
        query = query.filter(ExamSchedule.name.ilike(f'%{q}%'))

    exams = query.all()
    rows = []
    status_counts = {}
    for e in exams:
        st = e.dynamic_status
        if status and st != status:
            continue
        status_counts[st] = status_counts.get(st, 0) + 1
        rows.append({
            'id': e.id,
            'name': e.name,
            'subject': getattr(e.subject, 'name', ''),
            'classroom': getattr(e.classroom, 'name', ''),
            'teacher': getattr(e.teacher, 'full_name', ''),
            'exam_date': e.exam_date.strftime('%Y-%m-%d'),
            'start_time': e.start_time.strftime('%H:%M'),
            'end_time': e.end_time.strftime('%H:%M'),
            'status': st,
        })
    summary = {
        'exams_count': len(rows),
        'status_counts': status_counts,
    }
    return rows, summary


@reports_bp.route('/exams')
@admin_required
def exams_report():
    q = request.args.get('q', '', type=str)
    status = request.args.get('status', '', type=str)
    rows, summary = _exams_data(q, status)
    return render_template('admin/reports/exams.html', rows=rows, summary=summary, q=q, status=status)


@reports_bp.route('/exams.csv')
@admin_required
def exams_report_csv():
    import csv
    from io import StringIO
    q = request.args.get('q', '', type=str)
    status = request.args.get('status', '', type=str)
    rows, _ = _exams_data(q, status)
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'الاسم', 'المادة', 'الفصل', 'المدرس', 'تاريخ', 'بداية', 'نهاية', 'الحالة'])
    for r in rows:
        writer.writerow([r['id'], r['name'], r['subject'], r['classroom'], r['teacher'], r['exam_date'], r['start_time'], r['end_time'], r['status']])
    resp = make_response(output.getvalue())
    resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
    resp.headers['Content-Disposition'] = 'attachment; filename=exams_report.csv'
    return resp


@reports_bp.route('/exams.pdf')
@admin_required
def exams_report_pdf():
    q = request.args.get('q', '', type=str)
    status = request.args.get('status', '', type=str)
    rows, summary = _exams_data(q, status)
    charts = {}
    try:
        charts = _build_exams_charts(rows, summary)
    except Exception:
        charts = {}
    html = render_template('admin/reports/exams_pdf.html', rows=rows, summary=summary, charts=charts)
    try:
        from weasyprint import HTML  # type: ignore
        pdf = HTML(string=html, base_url=request.host_url).write_pdf()
        resp = make_response(pdf)
        resp.headers['Content-Type'] = 'application/pdf'
        disp = 'attachment' if request.args.get('dl') == '1' else 'inline'
        resp.headers['Content-Disposition'] = f"{disp}; filename=exams_report.pdf"
        return resp
    except Exception:
        fallback = make_response(html)
        fallback.headers['Content-Type'] = 'text/html; charset=utf-8'
        return fallback


# التقارير المالية
def _finance_data():
    from app.models.financial import FinancialSummary, Expense, StudentFee, Receipt
    summary = FinancialSummary.get_financial_summary()
    # آخر 50 مصروف
    recent_expenses = Expense.query.order_by(Expense.expense_date.desc()).limit(50).all()
    expenses_rows = [{
        'id': e.id,
        'name': e.name,
        'category': e.category,
        'amount': float(e.amount or 0.0),
        'date': e.expense_date.strftime('%Y-%m-%d') if e.expense_date else '',
    } for e in recent_expenses]
    # آخر 50 إيصال
    recent_receipts = Receipt.query.order_by(Receipt.payment_date.desc()).limit(50).all()
    receipts_rows = [{
        'id': r.id,
        'student_name': r.student_name,
        'classroom_name': r.classroom_name,
        'amount': float(r.amount or 0.0),
        'date': r.payment_date.strftime('%Y-%m-%d') if r.payment_date else '',
        'receipt_number': r.receipt_number,
    } for r in recent_receipts]
    return summary, expenses_rows, receipts_rows


@reports_bp.route('/finance')
@admin_required
def finance_report():
    summary, expenses_rows, receipts_rows = _finance_data()
    return render_template('admin/reports/finance.html', summary=summary, expenses_rows=expenses_rows, receipts_rows=receipts_rows)


@reports_bp.route('/finance.csv')
@admin_required
def finance_report_csv():
    import csv
    from io import StringIO
    summary, expenses_rows, receipts_rows = _finance_data()
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['نوع', 'المعرف', 'الوصف/الطالب', 'الفصل/الفئة', 'المبلغ', 'التاريخ', 'رقم الإيصال'])
    for e in expenses_rows:
        writer.writerow(['مصروف', e['id'], e['name'], e['category'], e['amount'], e['date'], ''])
    for r in receipts_rows:
        writer.writerow(['إيصال', r['id'], r['student_name'], r['classroom_name'], r['amount'], r['date'], r['receipt_number']])
    resp = make_response(output.getvalue())
    resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
    resp.headers['Content-Disposition'] = 'attachment; filename=finance_report.csv'
    return resp


@reports_bp.route('/finance.pdf')
@admin_required
def finance_report_pdf():
    summary, expenses_rows, receipts_rows = _finance_data()
    # إعداد صور الرسوم البيانية (بار: إيرادات مقابل مصروفات، ودونات: توزيع المصروفات حسب الفئة)
    charts = {}
    try:
        charts = _build_finance_charts(summary, expenses_rows)
    except Exception:
        charts = {}
    html = render_template('admin/reports/finance_pdf.html', summary=summary, expenses_rows=expenses_rows, receipts_rows=receipts_rows, charts=charts)
    try:
        from weasyprint import HTML  # type: ignore
        pdf = HTML(string=html, base_url=request.host_url).write_pdf()
        resp = make_response(pdf)
        resp.headers['Content-Type'] = 'application/pdf'
        disp = 'attachment' if request.args.get('dl') == '1' else 'inline'
        resp.headers['Content-Disposition'] = f"{disp}; filename=finance_report.pdf"
        return resp
    except Exception:
        fallback = make_response(html)
        fallback.headers['Content-Type'] = 'text/html; charset=utf-8'
        return fallback


# تقارير الفصول الدراسية
def _classrooms_data(q: str | None, ctype: str | None, grade: str | None, min_students: int | None, max_students: int | None):
    from app.models.classroom import Classroom
    q = (q or '').strip()
    ctype = (ctype or '').strip()
    grade = (grade or '').strip()

    query = Classroom.query
    if q:
        query = query.filter(Classroom.name.ilike(f'%{q}%'))
    if ctype:
        query = query.filter(Classroom.type == ctype)
    if grade:
        query = query.filter(Classroom.grade == grade)
    if min_students is not None:
        query = query.filter(Classroom.student_count >= min_students)
    if max_students is not None:
        query = query.filter(Classroom.student_count <= max_students)

    classes = query.all()
    rows = []
    total_students = 0
    total_subjects = 0
    for c in classes:
        subjects_cnt = int(getattr(c, 'subjects_count', 0) or 0)
        students_cnt = int(getattr(c, 'student_count', 0) or 0)
        total_students += students_cnt
        total_subjects += subjects_cnt
        timetables_cnt = len(getattr(c, 'timetables', []) or [])
        rows.append({
            'id': c.id,
            'name': c.name,
            'type': c.type,
            'grade': c.grade,
            'fee': float(getattr(c, 'fee', 0) or 0),
            'max_students': int(getattr(c, 'max_students', 0) or 0),
            'student_count': students_cnt,
            'subjects_count': subjects_cnt,
            'timetables_count': timetables_cnt,
        })
    summary = {
        'classrooms_count': len(rows),
        'total_students': total_students,
        'avg_students': (total_students / len(rows)) if rows else 0,
        'total_subjects_links': total_subjects,
    }
    return rows, summary


@reports_bp.route('/classrooms')
@admin_required
def classrooms_report():
    q = request.args.get('q', '', type=str)
    ctype = request.args.get('type', '', type=str)
    grade = request.args.get('grade', '', type=str)
    min_students = request.args.get('min_students', type=int)
    max_students = request.args.get('max_students', type=int)
    rows, summary = _classrooms_data(q, ctype, grade, min_students, max_students)
    return render_template('admin/reports/classrooms.html', rows=rows, summary=summary, q=q, type=ctype, grade=grade, min_students=min_students, max_students=max_students)


@reports_bp.route('/classrooms.csv')
@admin_required
def classrooms_report_csv():
    import csv
    from io import StringIO
    q = request.args.get('q', '', type=str)
    ctype = request.args.get('type', '', type=str)
    grade = request.args.get('grade', '', type=str)
    min_students = request.args.get('min_students', type=int)
    max_students = request.args.get('max_students', type=int)
    rows, _ = _classrooms_data(q, ctype, grade, min_students, max_students)
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'الاسم', 'النوع', 'الصف', 'الرسوم', 'السعة', 'عدد الطلاب', 'عدد المواد', 'عدد الجداول'])
    for r in rows:
        writer.writerow([r['id'], r['name'], r['type'], r['grade'], r['fee'], r['max_students'], r['student_count'], r['subjects_count'], r['timetables_count']])
    resp = make_response(output.getvalue())
    resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
    resp.headers['Content-Disposition'] = 'attachment; filename=classrooms_report.csv'
    return resp


@reports_bp.route('/classrooms.pdf')
@admin_required
def classrooms_report_pdf():
    q = request.args.get('q', '', type=str)
    ctype = request.args.get('type', '', type=str)
    grade = request.args.get('grade', '', type=str)
    min_students = request.args.get('min_students', type=int)
    max_students = request.args.get('max_students', type=int)
    rows, summary = _classrooms_data(q, ctype, grade, min_students, max_students)
    charts = {}
    try:
        charts = _build_classrooms_charts(rows, summary)
    except Exception:
        charts = {}
    html = render_template('admin/reports/classrooms_pdf.html', rows=rows, summary=summary, charts=charts)
    try:
        from weasyprint import HTML  # type: ignore
        pdf = HTML(string=html, base_url=request.host_url).write_pdf()
        resp = make_response(pdf)
        resp.headers['Content-Type'] = 'application/pdf'
        disp = 'attachment' if request.args.get('dl') == '1' else 'inline'
        resp.headers['Content-Disposition'] = f"{disp}; filename=classrooms_report.pdf"
        return resp
    except Exception:
        fallback = make_response(html)
        fallback.headers['Content-Type'] = 'text/html; charset=utf-8'
        return fallback


# تقارير الجداول الدراسية
def _timetables_data(q: str | None, classroom_id: int | None):
    import json
    from app.models.timetable import Timetable
    from app.models.classroom import Classroom
    q = (q or '').strip()

    query = Timetable.query
    if q:
        query = query.filter(Timetable.name.ilike(f'%{q}%'))
    if classroom_id:
        query = query.filter(Timetable.classroom_id == classroom_id)

    tts = query.all()
    rows = []
    for t in tts:
        # حساب عدد الأيام والحصص إن وُجد JSON
        days_count = 0
        periods_count = 0
        try:
            sch = json.loads(t.schedule) if t.schedule else {}
            if isinstance(sch, dict):
                days_count = len(sch.keys())
                # افتراض: أول يوم يحتوي على قائمة حصص
                first_day = next(iter(sch.values())) if sch else []
                if isinstance(first_day, list):
                    periods_count = max(periods_count, len(first_day))
        except Exception:
            pass
        try:
            pts = json.loads(t.period_times) if t.period_times else []
            if isinstance(pts, list):
                periods_count = max(periods_count, len(pts))
        except Exception:
            pass
        rows.append({
            'id': t.id,
            'name': t.name,
            'classroom_id': t.classroom_id,
            'classroom_name': getattr(t.classroom, 'name', ''),
            'created_at': t.created_at.strftime('%Y-%m-%d %H:%M') if t.created_at else '',
            'days_count': days_count,
            'periods_count': periods_count,
        })
    summary = {
        'timetables_count': len(rows),
    }
    return rows, summary


@reports_bp.route('/timetables')
@admin_required
def timetables_report():
    q = request.args.get('q', '', type=str)
    classroom_id = request.args.get('classroom_id', type=int)
    rows, summary = _timetables_data(q, classroom_id)
    return render_template('admin/reports/timetables.html', rows=rows, summary=summary, q=q, classroom_id=classroom_id)


@reports_bp.route('/timetables.csv')
@admin_required
def timetables_report_csv():
    import csv
    from io import StringIO
    q = request.args.get('q', '', type=str)
    classroom_id = request.args.get('classroom_id', type=int)
    rows, _ = _timetables_data(q, classroom_id)
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'الاسم', 'الفصل', 'تاريخ الإنشاء', 'عدد الأيام', 'عدد الحصص'])
    for r in rows:
        writer.writerow([r['id'], r['name'], r['classroom_name'], r['created_at'], r['days_count'], r['periods_count']])
    resp = make_response(output.getvalue())
    resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
    resp.headers['Content-Disposition'] = 'attachment; filename=timetables_report.csv'
    return resp


@reports_bp.route('/timetables.pdf')
@admin_required
def timetables_report_pdf():
    q = request.args.get('q', '', type=str)
    classroom_id = request.args.get('classroom_id', type=int)
    rows, summary = _timetables_data(q, classroom_id)
    charts = {}
    try:
        charts = _build_timetables_charts(rows, summary)
    except Exception:
        charts = {}
    html = render_template('admin/reports/timetables_pdf.html', rows=rows, summary=summary, charts=charts)
    try:
        from weasyprint import HTML  # type: ignore
        pdf = HTML(string=html, base_url=request.host_url).write_pdf()
        resp = make_response(pdf)
        resp.headers['Content-Type'] = 'application/pdf'
        disp = 'attachment' if request.args.get('dl') == '1' else 'inline'
        resp.headers['Content-Disposition'] = f"{disp}; filename=timetables_report.pdf"
        return resp
    except Exception:
        fallback = make_response(html)
        fallback.headers['Content-Type'] = 'text/html; charset=utf-8'
        return fallback
