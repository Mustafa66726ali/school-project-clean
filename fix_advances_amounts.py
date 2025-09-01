from app import create_app, db
from app.models.teacher_advance import TeacherAdvance

"""
سكربت إصلاح بيانات السلفيات:
- يعدّل أي سجل في teacher_advances حيث amount = 0 بينما remaining_amount > 0
  ليصبح amount = remaining_amount (إبقاء remaining_amount كما هو).
- يطبع تقريرًا بالقيود المعدّلة.

تشغيل:
    python fix_advances_amounts.py
"""

def main():
    app = create_app()
    with app.app_context():
        q = TeacherAdvance.query.all()
        targets = [a for a in q if float(a.amount or 0) == 0.0 and float(a.remaining_amount or 0) > 0.0]
        print(f"[fix] found {len(targets)} advances with amount=0 and remaining>0")
        if not targets:
            print("[fix] nothing to update.")
            return
        changed = 0
        for a in targets:
            before_amount = float(a.amount or 0)
            before_remaining = float(a.remaining_amount or 0)
            a.amount = before_remaining
            print(f"[fix] advance_id={a.id} teacher_id={a.teacher_id} amount: {before_amount} -> {float(a.amount)} remaining={before_remaining}")
            changed += 1
        try:
            db.session.commit()
            print(f"[fix] committed {changed} updates successfully.")
        except Exception as e:
            db.session.rollback()
            print(f"[fix] ERROR: {e}")

if __name__ == "__main__":
    main()
