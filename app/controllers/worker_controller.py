from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask import current_app
from app import db
from app.models import Worker
from flask_login import login_required, current_user
from datetime import datetime
from werkzeug.utils import secure_filename
from PIL import Image
import io
import os
import time
from app.models.school_settings import SchoolSettings
from datetime import timedelta

bp = Blueprint('workers', __name__, url_prefix='/workers')

@bp.route('/')
@login_required
def index():
    if current_user.role != 'admin':
        flash('غير مصرح لك بالدخول لهذه الصفحة', 'danger')
        return redirect(url_for('main.home'))
    sel_branch = (request.args.get('branch_id') or '').strip()
    q = Worker.query
    if sel_branch:
        try:
            q = q.filter(Worker.branch_id == int(sel_branch))
        except Exception:
            pass
    workers = q.order_by(Worker.id.desc()).all()
    # فروع للفلترة
    from app.models import Branch
    branches = Branch.query.order_by(Branch.name.asc()).all()
    return render_template('workers/index_standalone.html', workers=workers, branches=branches, selected_branch=sel_branch)

@bp.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    if current_user.role != 'admin':
        flash('غير مصرح لك بالدخول لهذه الصفحة', 'danger')
        return redirect(url_for('workers.index'))
    if request.method == 'POST':
        # رقم العامل يُولد تلقائيًا 8 خانات، لا نعتمد على إدخال النموذج
        worker_number = None
        full_name = request.form.get('full_name')
        job_title = request.form.get('job_title')
        contract_type = request.form.get('contract_type')
        monthly_salary = request.form.get('monthly_salary')
        phone = request.form.get('phone')
        email = request.form.get('email')
        hire_date = request.form.get('hire_date')
        is_active = request.form.get('is_active', '1') == '1'

        # معالجة رفع الصورة (مطلوبة عند الإضافة)
        file = request.files.get('photo')
        if not file or not getattr(file, 'filename', '').strip():
            flash('صورة العامل مطلوبة.', 'danger')
            # إعادة ملء الحقول
            temp_worker = Worker(
                worker_number=worker_number,
                full_name=full_name,
                job_title=job_title,
                contract_type=contract_type,
                monthly_salary=monthly_salary,
                phone=phone,
                email=email,
                hire_date=datetime.strptime(hire_date, '%Y-%m-%d') if hire_date else None,
                is_active=is_active
            )

        filename = secure_filename(file.filename)
        _, ext = os.path.splitext(filename)
        allowed = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
        ext = ext.lower()
        if ext not in allowed:
            flash('صيغة الصورة غير مسموحة. الصيغ المسموحة: JPG, PNG, GIF, WEBP', 'danger')
            temp_worker = Worker(
                worker_number=worker_number,
                full_name=full_name,
                job_title=job_title,
                contract_type=contract_type,
                monthly_salary=monthly_salary,
                phone=phone,
                email=email,
                hire_date=datetime.strptime(hire_date, '%Y-%m-%d') if hire_date else None,
                is_active=is_active
            )
            return render_template('workers/add_standalone.html', worker=temp_worker)

        # جاهز للحفظ
        worker = Worker(
            worker_number='',
            full_name=full_name,
            job_title=job_title,
            contract_type=contract_type,
            monthly_salary=monthly_salary,
            phone=phone,
            email=email,
            hire_date=datetime.strptime(hire_date, '%Y-%m-%d') if hire_date else None,
            is_active=is_active
        )
        db.session.add(worker)
        db.session.flush()

        # توليد رقم عامل فريد مكون من 8 خانات بناءً على المعرف
        worker.worker_number = f"{worker.id:08d}"

        upload_dir = os.path.join(current_app.root_path, 'static', 'uploads', 'workers')
        os.makedirs(upload_dir, exist_ok=True)
        unique = f"w_{worker.id}_{int(time.time())}"
        # نخزن كـ WEBP مضغوط لتخفيف الحجم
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
            flash('تعذّر معالجة صورة العامل. يرجى اختيار ملف صورة صالح', 'danger')
            return render_template('workers/add_standalone.html', worker=None)
        worker.photo_filename = os.path.join('uploads', 'workers', final_name).replace('\\', '/')

        db.session.commit()
        flash('تمت إضافة العامل بنجاح', 'success')
        return redirect(url_for('workers.index'))
    return render_template('workers/add_standalone.html', worker=None)

@bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    if current_user.role != 'admin':
        flash('غير مصرح لك بالدخول لهذه الصفحة', 'danger')
        return redirect(url_for('workers.index'))
    worker = Worker.query.get_or_404(id)
    if request.method == 'POST':
        worker.full_name = request.form.get('full_name')
        worker.job_title = request.form.get('job_title')
        worker.contract_type = request.form.get('contract_type')
        worker.monthly_salary = request.form.get('monthly_salary')
        worker.phone = request.form.get('phone')
        worker.email = request.form.get('email')
        hire_date = request.form.get('hire_date')
        worker.hire_date = datetime.strptime(hire_date, '%Y-%m-%d') if hire_date else None
        # لا تغيّر الحالة إن لم تُرسل من النموذج
        if 'is_active' in request.form:
            worker.is_active = request.form.get('is_active', '1') == '1'

        # إزالة الصورة عند الطلب
        if request.form.get('remove_photo'):
            try:
                if worker.photo_filename:
                    old_abs = os.path.join(current_app.root_path, 'static', worker.photo_filename)
                    if os.path.isfile(old_abs):
                        os.remove(old_abs)
                worker.photo_filename = None
            except Exception:
                pass

        # استبدال/إضافة صورة جديدة
        file = request.files.get('photo')
        if file and getattr(file, 'filename', '').strip():
            filename = secure_filename(file.filename)
            _, ext = os.path.splitext(filename)
            allowed = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
            ext = ext.lower()
            if ext not in allowed:
                db.session.rollback()
                flash('صيغة الصورة غير مسموحة. الصيغ المسموحة: JPG, PNG, GIF, WEBP', 'danger')
                return render_template('workers/edit_standalone.html', worker=worker)

            try:
                if worker.photo_filename:
                    old_abs = os.path.join(current_app.root_path, 'static', worker.photo_filename)
                    if os.path.isfile(old_abs):
                        os.remove(old_abs)
            except Exception:
                pass

            upload_dir = os.path.join(current_app.root_path, 'static', 'uploads', 'workers')
            os.makedirs(upload_dir, exist_ok=True)
            unique = f"w_{worker.id}_{int(time.time())}"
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
                flash('تعذّر معالجة صورة العامل. يرجى اختيار ملف صورة صالح', 'danger')
                return render_template('workers/edit_standalone.html', worker=worker)
            worker.photo_filename = os.path.join('uploads', 'workers', final_name).replace('\\', '/')
        db.session.commit()
        flash('تم تحديث بيانات العامل بنجاح', 'success')
        return redirect(url_for('workers.index'))
    return render_template('workers/edit_standalone.html', worker=worker)

@bp.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    if current_user.role != 'admin':
        flash('غير مصرح لك بالدخول لهذه الصفحة', 'danger')
        return redirect(url_for('workers.index'))
    worker = Worker.query.get_or_404(id)
    db.session.delete(worker)
    db.session.commit()
    flash('تم حذف العامل بنجاح', 'success')
    return redirect(url_for('workers.index'))

@bp.route('/view/<int:id>')
@login_required
def view(id):
    if current_user.role != 'admin':
        flash('غير مصرح لك بالدخول لهذه الصفحة', 'danger')
        return redirect(url_for('workers.index'))
    worker = Worker.query.get_or_404(id)
    # سياق مالي للعرض: آخر سلفة، قائمة السلفيات، إجماليات، الميزانية
    from sqlalchemy import func
    from app.models.worker_finance import WorkerAdvance, WorkerBonus, WorkerSalaryPayment, SchoolBudget
    from app.models.employee_salary import EmployeeSalary
    advances = WorkerAdvance.query.filter_by(worker_id=worker.id).order_by(WorkerAdvance.given_at.desc()).all()
    last_advance = advances[0] if advances else None
    total_salaries = db.session.query(func.coalesce(func.sum(WorkerSalaryPayment.net_paid), 0)).filter(WorkerSalaryPayment.worker_id==worker.id).scalar() or 0
    total_bonuses = db.session.query(func.coalesce(func.sum(WorkerBonus.amount), 0)).filter(WorkerBonus.worker_id==worker.id).scalar() or 0
    total_advances = db.session.query(func.coalesce(func.sum(WorkerAdvance.amount), 0)).filter(WorkerAdvance.worker_id==worker.id).scalar() or 0
    outstanding_advances = db.session.query(func.coalesce(func.sum(WorkerAdvance.amount), 0)).filter(WorkerAdvance.worker_id==worker.id, WorkerAdvance.settled==False).scalar() or 0
    budget = None
    try:
        budget = SchoolBudget.get_single()
    except Exception:
        budget = None
    def fmt_thousands(n: float) -> str:
        v = float(n or 0) / 1000.0
        if abs(v - int(v)) < 1e-9:
            s = f"{int(v)}"
        else:
            s = f"{v:.1f}"
        return f"{s} ألف"
    def fmt_pounds(n: float) -> str:
        try:
            val = int(round(float(n or 0)))
        except Exception:
            val = 0
        return f"{val:,} جنيه"

    # إجمالي المرتبات المضافة للعامل (من EmployeeSalary) بالجنيه
    total_added_for_worker_raw = db.session.query(func.coalesce(func.sum(EmployeeSalary.net_salary), 0)).filter(
        EmployeeSalary.employee_type == 'worker', EmployeeSalary.employee_id == worker.id
    ).scalar() or 0.0
    total_added_for_worker = float(total_added_for_worker_raw) / 1000.0  # مخزّن ×1000

    # طرح ما تم صرفه فعليًا من مدفوعات الرواتب للعامل
    total_worker_paid = db.session.query(func.coalesce(func.sum(WorkerSalaryPayment.net_paid), 0)).filter(
        WorkerSalaryPayment.worker_id==worker.id
    ).scalar() or 0.0
    # الرصيد المتاح للعامل = المرتبات المضافة - متبقي السلفيات - المصروف فعليًا
    worker_available = max(0.0, total_added_for_worker - float(outstanding_advances or 0.0) - float(total_worker_paid or 0.0))

    budget_amount = float(budget.available_amount) if budget else 0.0
    return render_template(
        'workers/view_standalone.html',
        worker=worker,
        advances=advances,
        last_advance=last_advance,
        total_salaries=float(total_salaries),
        total_bonuses=float(total_bonuses),
        total_advances=float(total_advances),
        outstanding_advances=float(outstanding_advances),
        budget_available=budget_amount,
        budget_available_fmt=fmt_thousands(budget_amount),
        worker_available_fmt=fmt_thousands(worker_available),
        worker_available_pounds_fmt=fmt_pounds(worker_available),
        total_salaries_fmt=fmt_thousands(total_salaries),
        total_bonuses_fmt=fmt_thousands(total_bonuses),
        total_advances_fmt=fmt_thousands(total_advances),
        outstanding_advances_fmt=fmt_thousands(outstanding_advances),
    )

# ===================== النظام المالي للعمال =====================
def _budget_adjust(db, amount, ref_type, ref_id=None, note=None):
    """يعدّل ميزانية المدرسة ويضيف قيدًا في دفتر القيود."""
    from app.models.worker_finance import SchoolBudget, BudgetLedger
    budget = SchoolBudget.get_single()
    budget.available_amount = (budget.available_amount or 0) + amount
    db.session.add(BudgetLedger(ref_type=ref_type, ref_id=ref_id, amount=amount, note=note))
    db.session.commit()
    return budget.available_amount

@bp.route('/bonus', methods=['POST'])
@login_required
def add_bonus():
    if current_user.role != 'admin':
        flash('غير مصرح', 'danger')
        return redirect(url_for('workers.index'))
    try:
        from app.models.worker_finance import WorkerBonus
        wid = int(request.form.get('worker_id'))
        # إدخال المبلغ يكون بوحدة الألف جنيه -> نضرب ×1000
        amount = float(request.form.get('amount') or 0) * 1000.0
        reason = (request.form.get('reason') or '').strip()
        if amount <= 0:
            flash('قيمة الحافز غير صحيحة', 'warning')
            return redirect(url_for('workers.view', id=wid))
        b = WorkerBonus(worker_id=wid, amount=amount, reason=reason)
        db.session.add(b)
        db.session.commit()
        # خصم من الميزانية (الحوافز تصرف من المتاح)
        _budget_adjust(db, -amount, 'bonus', b.id, f'Bonus for worker {wid}')
        flash('تم إضافة الحافز وتم الخصم من الميزانية', 'success')
    except Exception as e:
        db.session.rollback()
        flash('خطأ: ' + str(e), 'danger')
    return redirect(url_for('workers.view', id=wid))

@bp.route('/reports')
@login_required
def workers_reports():
    if current_user.role != 'admin':
        flash('غير مصرح', 'danger')
        return redirect(url_for('workers.index'))
    from sqlalchemy import func
    from app.models.worker_finance import WorkerSalaryPayment, WorkerAdvance, WorkerBonus, SchoolBudget, BudgetLedger
    # ملخصات إجمالية
    total_salaries = db.session.query(func.coalesce(func.sum(WorkerSalaryPayment.net_paid), 0)).scalar() or 0
    total_bonuses = db.session.query(func.coalesce(func.sum(WorkerBonus.amount), 0)).scalar() or 0
    total_advances = db.session.query(func.coalesce(func.sum(WorkerAdvance.amount), 0)).scalar() or 0
    outstanding_adv = db.session.query(func.coalesce(func.sum(WorkerAdvance.amount), 0)).filter(WorkerAdvance.settled==False).scalar() or 0
    budget_row = None
    try:
        from app.models.worker_finance import SchoolBudget
        budget_row = SchoolBudget.get_single()
    except Exception:
        pass
    # بيانات زمنية شهرية للرواتب والحوافز
    salaries_by_month = db.session.query(func.date_trunc('month', WorkerSalaryPayment.paid_at).label('m'), func.sum(WorkerSalaryPayment.net_paid)).group_by('m').order_by('m').all()
    bonuses_by_month = db.session.query(func.date_trunc('month', WorkerBonus.given_at).label('m'), func.sum(WorkerBonus.amount)).group_by('m').order_by('m').all()
    advances_by_month = db.session.query(func.date_trunc('month', WorkerAdvance.given_at).label('m'), func.sum(WorkerAdvance.amount)).group_by('m').order_by('m').all()
    # تحويل إلى قوائم قابلة للعرض
    def to_js(series):
        return [{'m': (row[0].strftime('%Y-%m') if row[0] else ''), 'v': float(row[1] or 0)} for row in series]
    return render_template('workers/reports_standalone.html',
                           total_salaries=float(total_salaries),
                           total_bonuses=float(total_bonuses),
                           total_advances=float(total_advances),
                           outstanding_advances=float(outstanding_adv),
                           budget=float(budget_row.available_amount) if budget_row else 0.0,
                           salaries_series=to_js(salaries_by_month),
                           bonuses_series=to_js(bonuses_by_month),
                           advances_series=to_js(advances_by_month))

@bp.route('/advance', methods=['POST'])
@login_required
def add_advance():
    if current_user.role != 'admin':
        flash('غير مصرح', 'danger')
        return redirect(url_for('workers.index'))
    try:
        from app.models.worker_finance import WorkerAdvance
        wid = int(request.form.get('worker_id'))
        amount = float(request.form.get('amount') or 0)
        note = (request.form.get('note') or '').strip()
        if amount <= 0:
            flash('قيمة السلفة غير صحيحة', 'warning')
            return redirect(url_for('workers.view', id=wid))
        adv = WorkerAdvance(worker_id=wid, amount=amount, note=note)
        db.session.add(adv)
        db.session.commit()
        # مبدئيًا لا نخصم السلفة من الميزانية إلا بطلبكم؛ أخبروني إن أردتم خصمها فورًا.
        flash('تم تسجيل السلفة (بدون خصم من الميزانية)', 'success')
    except Exception as e:
        db.session.rollback()
        flash('خطأ: ' + str(e), 'danger')
    return redirect(url_for('workers.view', id=wid))

@bp.route('/pay-salary', methods=['POST'])
@login_required
def pay_salary():
    if current_user.role != 'admin':
        flash('غير مصرح', 'danger')
        return redirect(url_for('workers.index'))
    try:
        from app.models.worker_finance import WorkerSalaryPayment, WorkerAdvance
        # تحقق من دورة الصرف
        settings = SchoolSettings.get_or_create()
        days = int(settings.payroll_cycle_days) if settings and settings.payroll_cycle_days else None
        if days and settings.payroll_last_distributed_at:
            next_due = settings.payroll_last_distributed_at + timedelta(days=days)
            if datetime.utcnow() < next_due:
                flash('لا يمكن صرف المرتب قبل حلول موعد دورة الصرف المحددة في الإعدادات', 'warning')
                return redirect(url_for('workers.view', id=int(request.form.get('worker_id'))))
        wid = int(request.form.get('worker_id'))
        # إدخال الراتب بوحدة الألف جنيه
        base_salary = float(request.form.get('base_salary') or 0) * 1000.0
        note = (request.form.get('note') or '').strip()
        if base_salary <= 0:
            flash('الراتب الأساسي غير صحيح', 'warning')
            return redirect(url_for('workers.view', id=wid))

        # لا تخصم السلف من الراتب (حسب طلبك)، ولا تُسوى تلقائيًا
        adv_total = 0.0
        net = base_salary

        pay = WorkerSalaryPayment(worker_id=wid, base_salary=base_salary, advances_deducted=adv_total, bonuses_added=0, net_paid=net, note=note)
        # تحقق من الرصيد المتاح أولاً قبل الحفظ
        from app.models.worker_finance import SchoolBudget
        budget = SchoolBudget.get_single()
        if float(budget.available_amount or 0) < net:
            flash('الرصيد المتاح غير كافٍ لصرف هذا الراتب', 'warning')
            return redirect(url_for('workers.view', id=wid))
        # سجل عملية الخصم ثم خزّن الدفعة
        db.session.add(pay)
        db.session.flush()
        _budget_adjust(db, -net, 'salary', pay.id, f'Salary for worker {wid}')
        flash(f'تم دفع الراتب (صافي {net:,.2f}) وتم الخصم من الميزانية', 'success')
    except Exception as e:
        db.session.rollback()
        flash('خطأ: ' + str(e), 'danger')
    return redirect(url_for('workers.view', id=wid))
