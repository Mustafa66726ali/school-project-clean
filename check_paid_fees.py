from app import create_app, db
from app.models.financial import StudentFee

app = create_app()

with app.app_context():
    paid_fees = StudentFee.query.filter_by(is_paid=True).all()
    with open('paid_fees_result.txt', 'w', encoding='utf-8') as f:
        if not paid_fees:
            f.write('لا توجد رسوم مدفوعة لأي طالب.\n')
        else:
            f.write('قائمة الرسوم المدفوعة:\n')
            for fee in paid_fees:
                f.write(f'طالب رقم {fee.student_id} - المبلغ: {fee.amount} - تاريخ الدفع: {fee.payment_date}\n')
            total = sum(fee.amount for fee in paid_fees)
            f.write(f'إجمالي الرسوم المدفوعة: {total}\n')
