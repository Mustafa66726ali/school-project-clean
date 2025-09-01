# إضافة هذا الكود في نهاية ملف teacher_controller.py

# استيراد الوظائف الإضافية للمرتبات
from app.controllers.teacher_salary_extension import salary_info as get_salary_info, pay_new_salary as process_salary_payment

@teacher_bp.route('/salary_info/<int:id>', methods=['GET'])
@login_required
def salary_info(id):
    return get_salary_info(id)

@teacher_bp.route('/pay_new_salary/<int:id>', methods=['POST'])
@login_required
def pay_new_salary(id):
    return process_salary_payment(id)
