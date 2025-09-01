from app import create_app, db
from app.models.classroom import Classroom
from app.models.subject import Subject
from app.models.teacher import Teacher

PRIMARY_SUBJECTS = [
    "اللغة العربية",
    "الرياضيات",
    "العلوم",
    "الدراسات الاجتماعية",
    "اللغة الإنجليزية",
    "التربية الإسلامية",
]


def ensure_subject(name: str) -> Subject:
    s = Subject.query.filter_by(name=name).first()
    if not s:
        s = Subject(name=name)
        db.session.add(s)
        db.session.flush()  # للحصول على id بسرعة
    return s


def assign_subjects_to_primary_classes():
    teachers = Teacher.query.filter_by(is_active=True).all()
    if not teachers:
        print("[ASSIGN] لا يوجد مدرّسون فعّالون.")
        return

    # حضّر كائنات المواد
    subject_objs = {name: ensure_subject(name) for name in PRIMARY_SUBJECTS}

    classes = Classroom.query.filter_by(type="ابتدائي").all()
    created_links = 0

    for c in classes:
        # أضف المواد الستة للفصل (بدون تكرار)
        for name, subj in subject_objs.items():
            if subj not in c.subjects:
                c.subjects.add(subj)
                created_links += 1

            # عيّن معلّمًا عشوائيًا لهذه المادة (على مستوى المادة)
            t = random_choice_teacher(teachers)
            if t not in subj.teachers:
                subj.teachers.add(t)

        # حدّث العدّاد
        c.subjects_count = len(c.subjects)

    db.session.commit()
    print(f"[ASSIGN] Done. Primary classes={len(classes)}, new class-subject links={created_links}")


def random_choice_teacher(teachers):
    # اختيار متوازن قليلاً: جرّب معلّم بدرجة تدريس قريبة من الصف
    import random
    return random.choice(teachers)


def main():
    app = create_app()
    with app.app_context():
        assign_subjects_to_primary_classes()


if __name__ == "__main__":
    main()
