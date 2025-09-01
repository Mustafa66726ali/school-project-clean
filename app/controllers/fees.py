from flask import Blueprint, request, jsonify
from app.models import Student
from app import db

fees_bp = Blueprint('fees', __name__)

@fees_bp.route('/admin/student/<int:student_id>/pay_fees', methods=['POST'])
def pay_fees(student_id):
    from app.models.financial import StudentFee  # استيراد الموديل المطلوب هنا لتجنب مشاكل الاستيراد الدائري
    from datetime import datetime
    data = request.get_json()
    # يُدخل المستخدم المبلغ بوحدة ألف جنيه (مثال: 50 => 50 ألف = 50000 جنيه)
    amount_k = float(data.get('amount', 0))
    amount = amount_k * 1000.0
    description = data.get('description', '')
    fee_type = data.get('fee_type', 'رسوم دراسية')
    student = Student.query.get_or_404(student_id)
    if amount <= 0:
        return jsonify({'success': False, 'message': 'المبلغ غير صالح'}), 400
    # تحديث مبلغ الرسوم
    student.fees_amount = (student.fees_amount or 0) + amount
    # رسوم الفصل
    class_fee = student.class_fee or 0
    # تحديث المتبقي
    student.remaining_fee = max(class_fee - (student.fees_amount or 0), 0)
    # النسبة المدفوعة
    if class_fee > 0:
        student.paid_percent = round((student.fees_amount or 0) / class_fee * 100, 2)
    else:
        student.paid_percent = 0
    # حالة السداد
    if (student.fees_amount or 0) >= class_fee and class_fee > 0:
        student.fees_paid = True
        student.fees_amount = class_fee  # لا تتجاوز الرسوم
        student.remaining_fee = 0
        student.paid_percent = 100
    else:
        student.fees_paid = False
    # إنشاء سجل دفع جديد في جدول StudentFee
    fee_record = StudentFee(
        student_id=student.id,
        amount=amount,
        is_paid=True,
        payment_date=datetime.now(),
        fee_type=fee_type,
        description=description
    )
    db.session.add(fee_record)
    # توليد إيصال جديد
    from app.models.financial import Receipt
    from flask_login import current_user
    now = datetime.now()
    school_name = "مدرسة المستقبل النموذجية"
    signature = current_user.username if hasattr(current_user, 'username') else 'الإدارة'
    receipt_number = f"R-{now.strftime('%Y%m%d-%H%M%S')}-{student.id}"
    receipt = Receipt(
        student_id=student.id,
        student_name=student.name,
        classroom_name=student.classroom.name if student.classroom else '',
        amount=amount,
        total_paid=student.fees_amount,
        total_fees=class_fee,
        remaining_amount=student.remaining_fee,
        receipt_number=receipt_number,
        payment_date=now,
        school_name=school_name,
        signature=signature
    )
    db.session.add(receipt)
    db.session.commit()
    return jsonify({
        'success': True,
        'fees_amount': student.fees_amount,
        'remaining_fee': student.remaining_fee,
        'paid_percent': student.paid_percent,
        'unpaid_percent': 100 - student.paid_percent,
        'fees_paid': student.fees_paid,
        'receipt_id': receipt.id
    })
