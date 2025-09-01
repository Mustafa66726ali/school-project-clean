import os
import json
from typing import List, Dict

from dotenv import load_dotenv

# Initialize Flask app and DB
from app import create_app, db
from app.models.classroom import Classroom

load_dotenv()

DATA_FILE = os.getenv("CLASSROOMS_JSON", os.path.join("data", "classrooms.json"))


def load_classrooms_payload() -> List[Dict]:
    if os.path.isfile(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError("JSON must be a list of classroom objects")
        return data
    else:
        print(f"[SEED] No data file found at {DATA_FILE}. Create it or set CLASSROOMS_JSON env var.")
        print("[SEED] Example file at data/classrooms.example.json")
        return []


def upsert_classrooms(items: List[Dict]):
    inserted = 0
    updated = 0

    for i, item in enumerate(items, start=1):
        name = item.get("name")
        ctype = item.get("type")
        grade = item.get("grade")
        fee = item.get("fee")
        max_students = item.get("max_students")
        student_count = item.get("student_count", 0)
        subjects_count = item.get("subjects_count", 0)

        if not all([name, ctype, grade]) or fee is None or max_students is None:
            print(f"[SEED] Skip #{i}: missing required fields (name, type, grade, fee, max_students)")
            continue

        cls = (
            Classroom.query.filter_by(name=name, type=ctype, grade=grade)
            .first()
        )

        if cls:
            # update relevant fields
            changed = False
            if cls.fee != fee:
                cls.fee = fee
                changed = True
            if cls.max_students != max_students:
                cls.max_students = max_students
                changed = True
            if cls.student_count != student_count:
                cls.student_count = student_count
                changed = True
            if cls.subjects_count != subjects_count:
                cls.subjects_count = subjects_count
                changed = True

            if changed:
                updated += 1
                print(f"[SEED] Updated: {name} / {ctype} / {grade}")
            else:
                print(f"[SEED] Unchanged: {name} / {ctype} / {grade}")
        else:
            cls = Classroom(
                name=name,
                type=ctype,
                grade=grade,
                fee=fee,
                max_students=max_students,
                student_count=student_count,
                subjects_count=subjects_count,
            )
            db.session.add(cls)
            inserted += 1
            print(f"[SEED] Inserted: {name} / {ctype} / {grade}")

    db.session.commit()
    print(f"[SEED] Done. Inserted={inserted}, Updated={updated}")


def main():
    app = create_app()
    with app.app_context():
        items = load_classrooms_payload()
        if not items:
            print("[SEED] No items to process.")
            return
        upsert_classrooms(items)


if __name__ == "__main__":
    main()
