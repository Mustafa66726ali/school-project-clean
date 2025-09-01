import random
from app import create_app, db
from app.models.classroom import Classroom
from scripts.seed_classrooms import upsert_classrooms

PRIMARY_GRADES = ["الأول", "الثاني", "الثالث", "الرابع", "الخامس", "السادس"]
MIDDLE_GRADES = ["الأول", "الثاني", "الثالث", "الرابع"]
SECTIONS = ["أ", "ب"]


def build_payload():
    items = []
    # ابتدائي: 6 صفوف × 2 = 12 فصل
    for grade in PRIMARY_GRADES:
        for sec in SECTIONS:
            items.append({
                "name": f"{grade} {sec}",
                "type": "ابتدائي",
                "grade": grade,
                "fee": random.randint(250, 400),
                "max_students": 30,
                "student_count": 0,
                "subjects_count": 0,
            })
    # متوسط: 4 صفوف × 2 = 8 فصل
    for grade in MIDDLE_GRADES:
        for sec in SECTIONS:
            items.append({
                "name": f"{grade} {sec}",
                "type": "متوسط",
                "grade": grade,
                "fee": random.randint(350, 500),
                "max_students": 30,
                "student_count": 0,
                "subjects_count": 0,
            })
    return items


def main():
    app = create_app()
    with app.app_context():
        items = build_payload()
        upsert_classrooms(items)


if __name__ == "__main__":
    main()
