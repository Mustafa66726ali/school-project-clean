import random
import string
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from app import create_app, db
from app.models.teacher import Teacher

# إعدادات التوزيع
DEGREES_PLAN = [
    ("دبلوم", 6),
    ("بكالوريوس", 9),
    ("ماجستير", 6),
    ("دكتوراه", 4),
]  # المجموع = 25

CONTRACT_TYPES = ["دائم", "مؤقت", "جزئي"]

# مدى الرواتب حسب الدرجة العلمية (أرقام صحيحة)
SALARY_RANGES = {
    "دبلوم": (150, 300),
    "بكالوريوس": (250, 400),
    "ماجستير": (350, 600),
    "دكتوراه": (500, 700),
}

# درجات التدريس (من الأولى إلى الرابعة عشر) وسنضمن 1-2 لكل درجة بقدر الإمكان ضمن 25 مدرس
TEACHING_GRADES = [
    "الأولى", "الثانية", "الثالثة", "الرابعة", "الخامسة", "السادسة",
    "السابعة", "الثامنة", "التاسعة", "العاشرة", "الحادية عشر", "الثانية عشر",
    "الثالثة عشر", "الرابعة عشر"
]

ARABIC_FIRST_NAMES = [
    "أحمد", "محمد", "علي", "حسن", "محمود", "يوسف", "إبراهيم", "عبدالله",
    "عمر", "خالد", "مصطفى", "طال" , "ليث", "رامي", "باسل", "حسام",
]
ARABIC_LAST_NAMES = [
    "الأنصاري", "العتيبي", "القحطاني", "التميمي", "الحسني", "البدري", "الزيدي",
    "السيد", "المهدي", "العباسي", "الشريف", "النجار", "الزهراني",
]

DOMAIN = "example.com"


def rand_salary_for_degree(degree: str) -> Decimal:
    lo, hi = SALARY_RANGES[degree]
    # مولد برقمين عشريين
    value = Decimal(random.uniform(lo, hi)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return value


def generate_unique_teacher_number(existing_numbers: set, idx: int) -> str:
    # رقم بصيغة TYYYYMMDD-XXXXX
    today = date.today().strftime("%Y%m%d")
    while True:
        suffix = ''.join(random.choices(string.digits, k=5))
        tnum = f"T{today}-{suffix}"
        if tnum not in existing_numbers:
            existing_numbers.add(tnum)
            return tnum


def generate_unique_email(existing_emails: set, base_name: str) -> str:
    base = base_name.replace(" ", ".").replace("'", "").lower()
    while True:
        suffix = ''.join(random.choices(string.digits, k=3))
        email = f"{base}.{suffix}@{DOMAIN}"
        if email not in existing_emails:
            existing_emails.add(email)
            return email


def pick_random_name() -> str:
    return f"{random.choice(ARABIC_FIRST_NAMES)} {random.choice(ARABIC_LAST_NAMES)}"


def main():
    app = create_app()
    with app.app_context():
        existing_numbers = set(x[0] for x in db.session.query(Teacher.teacher_number).all())
        existing_emails = set(x[0] for x in db.session.query(Teacher.email).all() if x[0])

        created = 0
        updated = 0

        # توزيع درجات التدريس: 1-2 لكل درجة حتى نغطي 25 مدرس تقريبًا
        grade_slots = []
        remaining = sum(count for _, count in DEGREES_PLAN)
        for g in TEACHING_GRADES:
            if remaining <= 0:
                break
            # أعطِ 2 ما أمكن وإلا 1
            take = 2 if remaining >= 2 else 1
            grade_slots.extend([g] * take)
            remaining -= take
        random.shuffle(grade_slots)

        slots_iter = iter(grade_slots)

        for degree, count in DEGREES_PLAN:
            for _ in range(count):
                full_name = pick_random_name()
                teacher_number = generate_unique_teacher_number(existing_numbers, created + updated)
                email = generate_unique_email(existing_emails, full_name)
                contract_type = random.choice(CONTRACT_TYPES)
                monthly_salary = rand_salary_for_degree(degree)
                try:
                    teaching_grade = next(slots_iter)
                except StopIteration:
                    teaching_grade = random.choice(TEACHING_GRADES)

                # upsert by email (أولوية) ثم teacher_number
                t = Teacher.query.filter_by(email=email).first()
                if not t:
                    t = Teacher.query.filter_by(teacher_number=teacher_number).first()

                if t:
                    t.full_name = full_name
                    t.academic_degree = degree
                    t.teaching_grade = teaching_grade
                    t.contract_type = contract_type
                    t.monthly_salary = monthly_salary
                    t.is_active = True
                    updated += 1
                else:
                    t = Teacher(
                        teacher_number=teacher_number,
                        full_name=full_name,
                        academic_degree=degree,
                        teaching_grade=teaching_grade,
                        contract_type=contract_type,
                        monthly_salary=monthly_salary,
                        email=email,
                        is_active=True,
                    )
                    db.session.add(t)
                    created += 1

        db.session.commit()
        print(f"[TEACHERS] Done. Created={created}, Updated={updated}")


if __name__ == "__main__":
    main()
