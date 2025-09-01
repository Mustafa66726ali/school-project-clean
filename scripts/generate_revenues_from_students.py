from app import create_app, db
from app.models.student import Student
from app.models.classroom import Classroom
from app.models.financial import Revenue
from sqlalchemy import and_


def make_description(student: Student, classroom: Classroom) -> str:
    cname = classroom.name if classroom else ""
    return f"student:{student.id} - {student.name} - {cname}"


def exists_revenue_for_student(student_id: int) -> bool:
    # نتحقق عبر الوصف الذي يبدأ بـ student:{id}
    prefix = f"student:{student_id}"
    return db.session.query(Revenue.id).filter(
        and_(Revenue.source == 'رسوم الطلاب', Revenue.description.like(f"{prefix}%"))
    ).first() is not None


def generate():
    students = Student.query.all()
    created = 0
    skipped = 0

    # جلب الفصول دفعة واحدة لتقليل الاستعلامات
    classes_map = {c.id: c for c in Classroom.query.all()}

    for st in students:
        paid = float(st.fees_amount or 0.0)
        if paid <= 0.0:
            skipped += 1
            continue

        if exists_revenue_for_student(st.id):
            skipped += 1
            continue

        classroom = classes_map.get(st.classroom_id)
        desc = make_description(st, classroom)
        rev = Revenue(
            source='رسوم الطلاب',
            description=desc,
            amount=paid,
        )
        db.session.add(rev)
        created += 1

    db.session.commit()
    print(f"[REVENUES] Done. Created={created}, Skipped={skipped}")


def main():
    app = create_app()
    with app.app_context():
        generate()


if __name__ == '__main__':
    main()
