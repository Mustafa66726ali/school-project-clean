from flask import Blueprint, jsonify
from flask_login import login_required
from app.models.teacher import Teacher
from app.models.employee_salary import EmployeeSalary
from app.models.teacher_advance import TeacherAdvance
from app import db
from datetime import datetime

# إنشاء Blueprint للمرتبات
salary_bp = Blueprint('teacher_salary', __name__, url_prefix='/teachers')

@salary_bp.route('/salary_info/<int:id>', methods=['GET'])
@login_required
def salary_info(id):
    """جلب معلومات المرتب للمدرس"""
    try:
        teacher = Teacher.query.get_or_404(id)
        
        # حساب المدة منذ آخر مرتب
        last_salary = EmployeeSalary.query.filter_by(
            employee_id=id,
            employee_type='teacher'
        ).order_by(EmployeeSalary.payment_date.desc()).first()
        
        if last_salary:
            days_since_last = (datetime.now().date() - last_salary.payment_date.date()).days
        else:
            days_since_last = (datetime.now().date() - teacher.hire_date).days
        
        # حساب السلفيات المتبقية
        unpaid_advances = TeacherAdvance.query.filter_by(
            teacher_id=id,
            is_fully_deducted=False
        ).all()
        
        total_advances = sum(advance.remaining_amount for advance in unpaid_advances)
        net_salary = teacher.monthly_salary - total_advances
        
        return jsonify({
            'success': True,
            'teacher_name': teacher.name,
            'degree': teacher.degree,
            'monthly_salary': teacher.monthly_salary,
            'days_since_last': days_since_last,
            'total_advances': total_advances,
            'net_salary': max(0, net_salary),
            'advances': [{
                'id': adv.id,
                'amount': adv.amount,
                'remaining': adv.remaining_amount,
                'date': adv.advance_date.strftime('%Y-%m-%d')
            } for adv in unpaid_advances]
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'حدث خطأ: {str(e)}'})


@salary_bp.route('/pay_new_salary/<int:id>', methods=['POST'])
@login_required
def pay_new_salary(id):
    """دفع مرتب جديد للمدرس"""
    try:
        teacher = Teacher.query.get_or_404(id)
        
        # حساب السلفيات المتبقية
        unpaid_advances = TeacherAdvance.query.filter_by(
            teacher_id=id,
            is_fully_deducted=False
        ).all()
        
        total_advances = sum(advance.remaining_amount for advance in unpaid_advances)
        net_salary = teacher.monthly_salary - total_advances
        
        if net_salary <= 0:
            return jsonify({
                'success': False, 
                'message': 'لا يمكن دفع المرتب لأن السلفيات تغطي المبلغ كاملاً'
            })
        
        # إنشاء سجل المرتب الجديد
        from flask_login import current_user
        new_salary = EmployeeSalary(
            employee_id=id,
            employee_name=teacher.name,
            employee_type='teacher',
            base_salary=teacher.monthly_salary,
            advances_deducted=total_advances,
            net_salary=net_salary,
            payment_date=datetime.now(),
            created_by=current_user.id
        )
        
        db.session.add(new_salary)
        
        # تحديث السلفيات لتصبح مسددة بالكامل
        for advance in unpaid_advances:
            advance.is_fully_deducted = True
            advance.remaining_amount = 0
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'تم دفع المرتب بنجاح',
            'salary_id': new_salary.id,
            'net_amount': net_salary,
            'advances_deducted': total_advances
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'حدث خطأ: {str(e)}'})
