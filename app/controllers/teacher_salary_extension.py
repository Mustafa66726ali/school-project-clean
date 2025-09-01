from flask import jsonify
from flask_login import login_required, current_user
from app.models.teacher import Teacher
from app.models.employee_salary import EmployeeSalary
from app.models.teacher_advance import TeacherAdvance
from app import db
from datetime import datetime, date

def salary_info(id):
    """الحصول على معلومات المرتب للمدرس"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'غير مصرح لك بعرض معلومات المرتبات'}), 403
    
    teacher = Teacher.query.get_or_404(id)
    
    try:
        # حساب المدة منذ آخر مرتب أو التعيين
        last_salary = EmployeeSalary.query.filter_by(
            employee_id=teacher.id,
            employee_type='مدرس'
        ).order_by(EmployeeSalary.payment_date.desc()).first()
        
        if last_salary:
            # حساب المدة منذ آخر مرتب
            last_payment_date = last_salary.payment_date.date()
            days_since_last_payment = (date.today() - last_payment_date).days
            reference_date = last_payment_date
            reference_text = f"منذ آخر مرتب ({last_payment_date.strftime('%Y-%m-%d')})"
        else:
            # حساب المدة منذ التعيين
            hire_date = teacher.hire_date
            days_since_hire = (date.today() - hire_date).days
            days_since_last_payment = days_since_hire
            reference_date = hire_date
            reference_text = f"منذ التعيين ({hire_date.strftime('%Y-%m-%d')})"
        
        # حساب السلفيات المتبقية
        remaining_advances = teacher.get_remaining_advances()
        
        # حساب المرتب الأساسي
        base_salary = float(teacher.monthly_salary) if teacher.monthly_salary else 0
        
        # حساب صافي المرتب بعد خصم السلفيات
        net_salary = max(0, base_salary - remaining_advances)
        
        return jsonify({
            'success': True,
            'teacher_name': teacher.full_name,
            'academic_degree': teacher.academic_degree,
            'base_salary': base_salary,
            'remaining_advances': remaining_advances,
            'net_salary': net_salary,
            'days_since_last_payment': days_since_last_payment,
            'reference_text': reference_text,
            'has_advances': remaining_advances > 0
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'حدث خطأ: {str(e)}'})

def pay_new_salary(id):
    """دفع مرتب جديد مع خصم السلفيات تلقائياً"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'غير مصرح لك بدفع المرتبات'}), 403
    
    teacher = Teacher.query.get_or_404(id)
    
    try:
        # التحقق من وجود مرتب أساسي
        if not teacher.monthly_salary or teacher.monthly_salary <= 0:
            return jsonify({'success': False, 'message': 'لم يتم تحديد المرتب الأساسي للمدرس'})
        
        base_salary = float(teacher.monthly_salary)
        
        # حساب السلفيات المتبقية
        remaining_advances = teacher.get_remaining_advances()
        
        # خصم السلفيات تلقائياً
        deductions_made = teacher.auto_deduct_advances(base_salary)
        
        # حساب صافي المرتب
        total_deductions = sum(d['deduction_amount'] for d in deductions_made)
        net_salary = base_salary - total_deductions
        
        # إنشاء سجل المرتب الجديد
        new_salary = EmployeeSalary(
            employee_name=teacher.full_name,
            employee_type='مدرس',
            employee_id=teacher.id,
            base_salary=base_salary,
            advances_deducted=total_deductions,
            net_salary=net_salary,
            payment_date=datetime.now(),
            notes=f"تم دفع المرتب مع خصم {len(deductions_made)} سلفة/سلفيات" if deductions_made else "تم دفع المرتب بدون خصومات",
            created_by=current_user.id
        )
        
        db.session.add(new_salary)
        db.session.commit()
        
        # تحضير تفاصيل الخصومات
        deduction_details = []
        for deduction in deductions_made:
            advance = TeacherAdvance.query.get(deduction['advance_id'])
            deduction_details.append({
                'advance_date': advance.advance_date.strftime('%Y-%m-%d'),
                'original_amount': float(advance.amount),
                'deduction_amount': deduction['deduction_amount'],
                'remaining_amount': deduction['remaining_amount']
            })
        
        return jsonify({
            'success': True,
            'message': f'تم دفع المرتب بنجاح. صافي المبلغ: {net_salary:,.0f} ألف ج.س',
            'salary_id': new_salary.id,
            'base_salary': base_salary,
            'total_deductions': total_deductions,
            'net_salary': net_salary,
            'deductions_count': len(deductions_made),
            'deduction_details': deduction_details,
            'payment_date': new_salary.payment_date.strftime('%Y-%m-%d %H:%M:%S'),
            'new_remaining_advances': teacher.get_remaining_advances()
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'حدث خطأ: {str(e)}'})
