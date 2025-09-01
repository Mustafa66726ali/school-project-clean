import sys
import io
from app import create_app, db
from app.models.teacher import Teacher
from datetime import datetime

# Set console encoding to UTF-8
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

def create_test_teacher():
    app = create_app()
    with app.app_context():
        # Create a test teacher
        teacher = Teacher(
            teacher_number="T001",
            full_name="أحمد محمد",
            academic_degree="الأولى",
            contract_type="عامين",
            phone="+966501234567",
            email="ahmed@example.com",
            address="الرياض، المملكة العربية السعودية",
            hire_date=datetime.utcnow(),
            is_active=True
        )
        
        try:
            db.session.add(teacher)
            db.session.commit()
            print("تمت إضافة مدرس تجريبي بنجاح!")
            print(f"رقم المدرس: {teacher.teacher_number}")
            print(f"الاسم: {teacher.full_name}")
        except Exception as e:
            db.session.rollback()
            print(f"حدث خطأ أثناء إضافة المدرس: {str(e)}")

if __name__ == "__main__":
    create_test_teacher()
