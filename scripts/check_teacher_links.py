from __future__ import annotations

from app import create_app, db
from app.models import Teacher, Subject, Classroom, ExamSchedule


def main(email: str, fix: bool = False):
    app = create_app()
    with app.app_context():
        t = Teacher.query.filter(Teacher.email == email).first()
        if not t:
            print(f"[ERROR] No teacher found with email={email}")
            return
        print(f"[INFO] Teacher: id={t.id}, name={t.full_name}, number={t.teacher_number}")

        # Subjects from many-to-many
        try:
            m2m_subjects = list(t.subjects or [])
        except Exception:
            db.session.rollback()
            m2m_subjects = list(t.subjects or [])
        print(f"[INFO] M2M subjects ({len(m2m_subjects)}): {[s.name for s in m2m_subjects]}")

        # Classrooms resolved via subjects.classrooms (from many-to-many subjects)
        cls_set = set()
        for s in m2m_subjects:
            for c in getattr(s, 'classrooms', []) or []:
                cls_set.add((c.id, c.name))
        print(f"[INFO] Classrooms via subjects ({len(cls_set)}): {sorted(list(cls_set))}")

        # Exam schedules pairs
        try:
            exams = ExamSchedule.query.filter_by(teacher_id=t.id).all()
        except Exception:
            db.session.rollback()
            exams = ExamSchedule.query.filter_by(teacher_id=t.id).all()
        pairs = [(e.subject_id, e.classroom_id) for e in exams if e.subject_id and e.classroom_id]
        print(f"[INFO] Exam pairs ({len(pairs)}): {pairs}")

        # For visibility: classroom->subjects names
        for cid, cname in sorted(list(cls_set)):
            c = Classroom.query.get(cid)
            subj_names = [s.name for s in (c.subjects or [])]
            print(f"[INFO] Classroom {cid}:{cname} subjects: {subj_names}")

        if fix:
            print("[FIX] Linking teacher to subjects from exam schedules (if missing)...")
            created_ts = 0
            created_cs = 0
            for (sid, cid) in pairs:
                s = Subject.query.get(sid)
                c = Classroom.query.get(cid)
                if not s or not c:
                    continue
                # link subject->teacher (many-to-many)
                try:
                    if t not in s.teachers:
                        s.teachers.add(t)
                        created_ts += 1
                except Exception:
                    db.session.rollback()
                    if t not in s.teachers:
                        s.teachers.add(t)
                        created_ts += 1
                # ensure classroom->subject link exists
                try:
                    if s not in c.subjects:
                        c.subjects.add(s)
                        created_cs += 1
                except Exception:
                    db.session.rollback()
                    if s not in c.subjects:
                        c.subjects.add(s)
                        created_cs += 1
                try:
                    c.subjects_count = len(c.subjects or [])
                except Exception:
                    pass
            db.session.commit()
            print(f"[FIX] Added teacher-subject links: {created_ts}, classroom-subject links: {created_cs}")


if __name__ == "__main__":
    import sys
    email = sys.argv[1] if len(sys.argv) > 1 else 'adam@school.com'
    fix = ('--fix' in sys.argv)
    main(email, fix)
