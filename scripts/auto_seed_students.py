import random
import string
from datetime import date

from app import create_app, db
from app.models.classroom import Classroom
from app.models.student import Student

ARABIC_FIRST_NAMES = [
    "آدم", "أحمد", "إسماعيل", "أيمن", "أنس", "باسل", "حسن", "حسين", "حسام",
    "خالد", "رامي", "زيد", "سالم", "سامي", "سيف", "شهاب", "عادل", "علي",
    "عمر", "فارس", "كريم", "مالك", "مازن", "محمد", "مصطفى", "مروان", "نادِر",
    "يوسف", "يزن", "ياسر"
]
ARABIC_LAST_NAMES = [
    "الأنصاري", "العتيبي", "القحطاني", "التميمي", "الحسني", "البدري", "الزيدي",
    "السيد", "المهدي", "العباسي", "الشريف", "النجار", "الزهراني", "المبارك",
]

PHONE_PREFIXES = ["091", "092", "093", "094", "095"]


def rand_name():
    return f"{random.choice(ARABIC_FIRST_NAMES)} {random.choice(ARABIC_LAST_NAMES)}"


def rand_phone():
    return f"{random.choice(PHONE_PREFIXES)}{''.join(random.choices(string.digits, k=7))}"


def age_for_classroom(c: Classroom) -> int:
    # تقدير أعمار حسب المرحلة والصف
    base = 6 if c.type == "ابتدائي" else 13
    # خريطة الصف بالعربية إلى أرقام تقريبية
    order = {
        "الأول": 0, "الثاني": 1, "الثالث": 2, "الرابع": 3, "الخامس": 4, "السادس": 5,
        "السابع": 6, "الثامن": 7, "التاسع": 8, "العاشر": 9,
        "الحادي عشر": 10, "الحادية عشر": 10, "الثاني عشر": 11,
        "الثالث عشر": 12, "الثالثة عشر": 12, "الرابع عشر": 13, "الرابعة عشر": 13,
    }
    inc = order.get(c.grade, 0)
    guess = base + inc
    return max(5, min(20, guess + random.randint(-1, 1)))


def fees_profile(class_fee: int):
    # توزيع: 40% مسدد بالكامل، 40% متبقي متوسط، 20% دفع جزئي يسير
    r = random.random()
    fee = float(class_fee)
    if r < 0.4:
        paid = fee
    elif r < 0.8:
        paid = fee * random.uniform(0.3, 0.7)
    else:
        paid = fee * random.uniform(0.05, 0.2)

    paid = round(paid, 2)
    remaining = round(max(0.0, fee - paid), 2)
    paid_percent = round((paid / fee) * 100.0, 2) if fee > 0 else 0.0
    fees_paid_flag = remaining == 0.0
    return paid, remaining, paid_percent, fees_paid_flag


def target_count_for_class(c: Classroom) -> int:
    lo = 30
    hi = 50
    cap = c.max_students if c.max_students and c.max_students > 0 else hi
    return max(0, min(cap, random.randint(lo, hi)))


def seed_students():
    classes = Classroom.query.order_by(Classroom.type, Classroom.grade, Classroom.name).all()
    total_created = 0
    total_updated_classes = 0

    for c in classes:
        # احسب الموجود
        current = Student.query.filter_by(classroom_id=c.id).count()
        target = target_count_for_class(c)
        to_add = max(0, target - current)
        if to_add == 0:
            # حدّث العداد لو لزم
            if c.student_count != current:
                c.student_count = current
                total_updated_classes += 1
            continue

        for _ in range(to_add):
            name = rand_name()
            age = age_for_classroom(c)
            guardian_phone = rand_phone()
            paid, remaining, paid_percent, paid_flag = fees_profile(c.fee)

            st = Student(
                name=name,
                age=age,
                address=None,
                guardian_phone=guardian_phone,
                classroom_id=c.id,
                fees_paid=paid_flag,
                fees_amount=paid,
                class_fee=c.fee,
                remaining_fee=remaining,
                paid_percent=paid_percent,
            )
            db.session.add(st)
            total_created += 1

        # حدّث student_count
        c.student_count = current + to_add

    db.session.commit()
    print(f"[STUDENTS] Done. Created={total_created}, classes_updated={total_updated_classes}")


def main():
    app = create_app()
    with app.app_context():
        seed_students()


if __name__ == "__main__":
    main()
