from __future__ import annotations

import argparse
import random
from typing import List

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
        db.session.flush()  # للحصول على id
    return s


def count_links() -> tuple[int, int]:
    """يرجع (عدد روابط الفصل-المادة, عدد روابط المدرس-المادة) بالتقريب عبر عدّ العلاقات."""
    # قد يكلّف، لكن كافٍ للتقرير
    class_subj_links = sum(len(c.subjects or []) for c in Classroom.query.all())
    teacher_subj_links = sum(len(s.teachers or []) for s in Subject.query.all())
    return class_subj_links, teacher_subj_links


def assign_for_classes(classes: List[Classroom], subject_names: List[str], teachers: List[Teacher], dry_run: bool) -> tuple[int, int]:
    """يربط المواد المحددة بكل فصل ويضمن وجود معلّم واحد على الأقل لكل مادة.
    يرجع (روابط فصل-مادة المضافة, روابط مدرس-مادة المضافة).
    """
    created_class_subject = 0
    created_teacher_subject = 0

    # حضّر كائنات المواد
    subject_objs = {name: ensure_subject(name) for name in subject_names}

    for c in classes:
        # أضف المواد للفصل
        for name, subj in subject_objs.items():
            if subj not in c.subjects:
                if not dry_run:
                    c.subjects.add(subj)
                created_class_subject += 1
            # ضمن أن لكل مادة معلماً واحداً على الأقل
            if not subj.teachers:
                t = random.choice(teachers) if teachers else None
                if t and (t not in subj.teachers):
                    if not dry_run:
                        subj.teachers.add(t)
                    created_teacher_subject += 1
        # حدّث العدّاد المشتق
        if not dry_run:
            try:
                c.subjects_count = len(c.subjects)
            except Exception:
                pass

    return created_class_subject, created_teacher_subject


def main():
    parser = argparse.ArgumentParser(description="إصلاح روابط فصولي وموادي (فصل-مادة، مدرس-مادة)")
    parser.add_argument("--dry-run", action="store_true", help="عرض ما سيتم تعديله دون حفظ")
    parser.add_argument("--only-report", action="store_true", help="عرض تقرير فقط دون أي تعديلات")
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        before_cs, before_ts = count_links()
        print(f"[REPORT] قبل: class-subject links={before_cs}, teacher-subject links={before_ts}")

        if args.only_report:
            return

        teachers = Teacher.query.filter_by(is_active=True).all()
        primary_classes = Classroom.query.filter_by(type="ابتدائي").all()
        middle_classes = Classroom.query.filter_by(type="متوسط").all()

        add_cs_1, add_ts_1 = assign_for_classes(primary_classes, PRIMARY_SUBJECTS, teachers, args.dry_run)
        add_cs_2, add_ts_2 = assign_for_classes(middle_classes, MIDDLE_SUBJECTS, teachers, args.dry_run)

        total_add_cs = add_cs_1 + add_cs_2
        total_add_ts = add_ts_1 + add_ts_2

        print(f"[PLAN] سيُضاف: class-subject={total_add_cs}, teacher-subject={total_add_ts}")

        if not args.dry_run:
            db.session.commit()
            after_cs, after_ts = count_links()
            print(f"[REPORT] بعد: class-subject links={after_cs}, teacher-subject links={after_ts}")
            print("[DONE] تم الإصلاح بنجاح.")
        else:
            print("[DRY-RUN] لم يتم حفظ أي تغييرات.")


if __name__ == "__main__":
    main()
