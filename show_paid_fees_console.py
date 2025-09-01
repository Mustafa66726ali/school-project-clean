from app import create_app, db
from app.models.financial import StudentFee
from app.models.student import Student
from sqlalchemy import func

app = create_app()

with app.app_context():
    results = db.session.query(
    Student.name,
    func.coalesce(func.sum(StudentFee.amount), 0).label('paid_amount')
).outerjoin(StudentFee, (Student.id == StudentFee.student_id) & (StudentFee.is_paid == True))
results = results.group_by(Student.name).order_by(Student.name).all()
print('جدول الطلاب والمبالغ المدفوعة:')
for name, paid in results:
    print(f'- {name}: {int(paid)} جنيه')
