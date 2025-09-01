from app import create_app, db
from app.models.classroom import Classroom
from app.models.subject import Subject
from app.models.teacher import Teacher

MIDDLE_SUBJECTS = [
    "اللغة العربية",
    "اللغة الإنجليزية",
    "الرياضيات",
    "العلوم",
    "الدراسات الاجتماعية",
    "الحاسوب",
    "التربية الإسلامية",
    "التربية البدنية",
]


def ensure_subject(name: str) -> Subject:
    s = Subject.query.filter_by(name=name).first()
    if not s:
        s = Subject(name=name)
        db.session.add(s)
        db.session.flush()
    return s


def random_choice_teacher(teachers):
    import random
    return random.choice(teachers)


def assign_subjects_to_middle_classes():
    teachers = Teacher.query.filter_by(is_active=True).all()
    if not teachers:
        print("[ASSIGN] لا يوجد مدرّسون فعّالون.")
        return

    subject_objs = {name: ensure_subject(name) for name in MIDDLE_SUBJECTS}

    classes = Classroom.query.filter_by(type="متوسط").all()
    created_links = 0

    for c in classes:
        for name, subj in subject_objs.items():
            if subj not in c.subjects:
                c.subjects.add(subj)
                created_links += 1

            t = random_choice_teacher(teachers)
            if t not in subj.teachers:
                subj.teachers.add(t)

        c.subjects_count = len(c.subjects)

    db.session.commit()
    print(f"[ASSIGN] Done. Middle classes={len(classes)}, new class-subject links={created_links}")


def main():
    app = create_app()
    with app.app_context():
        assign_subjects_to_middle_classes()


if __name__ == "__main__":
    main()
