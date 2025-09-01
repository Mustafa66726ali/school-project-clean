from flask import Blueprint, render_template, request, redirect, url_for, flash
from app import db
from app.models import Worker
from flask_login import login_required, current_user
from datetime import datetime

bp = Blueprint('workers', __name__, url_prefix='/workers')

@bp.route('/')
@login_required
def index():
    if current_user.role != 'admin':
        flash('غير مصرح لك بالدخول لهذه الصفحة', 'danger')
        return redirect(url_for('main.home'))
    workers = Worker.query.order_by(Worker.id.desc()).all()
    return render_template('workers/index.html', workers=workers)

@bp.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    if current_user.role != 'admin':
        flash('غير مصرح لك بالدخول لهذه الصفحة', 'danger')
        return redirect(url_for('workers.index'))
    if request.method == 'POST':
        worker_number = request.form.get('worker_number')
        full_name = request.form.get('full_name')
        job_title = request.form.get('job_title')
        contract_type = request.form.get('contract_type')
        monthly_salary = request.form.get('monthly_salary')
        phone = request.form.get('phone')
        email = request.form.get('email')
        hire_date = request.form.get('hire_date')
        is_active = request.form.get('is_active', '1') == '1'
        worker = Worker(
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
        db.session.add(worker)
        db.session.commit()
        flash('تمت إضافة العامل بنجاح', 'success')
        return redirect(url_for('workers.index'))
    return render_template('workers/add_edit.html', worker=None)

@bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    if current_user.role != 'admin':
        flash('غير مصرح لك بالدخول لهذه الصفحة', 'danger')
        return redirect(url_for('workers.index'))
    worker = Worker.query.get_or_404(id)
    if request.method == 'POST':
        worker.worker_number = request.form.get('worker_number')
        worker.full_name = request.form.get('full_name')
        worker.job_title = request.form.get('job_title')
        worker.contract_type = request.form.get('contract_type')
        worker.monthly_salary = request.form.get('monthly_salary')
        worker.phone = request.form.get('phone')
        worker.email = request.form.get('email')
        hire_date = request.form.get('hire_date')
        worker.hire_date = datetime.strptime(hire_date, '%Y-%m-%d') if hire_date else None
        worker.is_active = request.form.get('is_active', '1') == '1'
        db.session.commit()
        flash('تم تحديث بيانات العامل بنجاح', 'success')
        return redirect(url_for('workers.index'))
    return render_template('workers/add_edit.html', worker=worker)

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
    return render_template('workers/view.html', worker=worker)
