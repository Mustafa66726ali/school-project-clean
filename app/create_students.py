from app import create_app, db
from app.models.student import Student
import random

app = create_app()

FIRST_NAMES = ["أحمد", "محمد", "علي", "خالد", "سلمان", "يوسف", "سعيد", "حسن", "عبدالله", "فهد"]
MIDDLE_NAMES = ["سالم", "محمود", "سعيد", "عبدالرحمن", "حسن", "عبدالله", "سليمان", "صالح", "سعد", "جميل"]
LAST_NAMES = ["الأنصاري", "العنزي", "الشريف", "التميمي", "الدوسري", "الغامدي", "العتيبي", "الحربي", "المالكي", "القحطاني"]
FATHER_NAMES = ["سالم", "محمود", "سعيد", "عبدالرحمن", "حسن", "عبدالله", "سليمان", "صالح", "سعد", "جميل"]

with app.app_context():
    for i in range(1, 51):
        name = f"{random.choice(FIRST_NAMES)} {random.choice(MIDDLE_NAMES)} {random.choice(FATHER_NAMES)} {random.choice(LAST_NAMES)}"
        guardian_phone = f"05{random.randint(10000000, 99999999)}"
        classroom = None
        fees_paid = random.choice([True, False])
        student = Student(name=name, classroom=classroom, fees_paid=fees_paid)
        db.session.add(student)
    db.session.commit()
    print('50 test students added successfully!')
