from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timedelta
import os
import json
from typing import Any, Dict, List

from flask import current_app

from app import db
from sqlalchemy.orm import joinedload
from app.models.archive import ArchiveBatch, ArchiveSnapshot
from app.models.student import Student
from app.models.classroom import Classroom
from app.models.teacher_subjects import teacher_subjects
from app.models.classroom_subjects import classroom_subjects
from app.models import (
    StudentFee, Revenue, Expense, Teacher, Worker,
    SalaryPayment, TeacherBonus, TeacherAdvance,
)
from app.models.user import User

# Receipt model is optional in some deployments
try:
    from app.models.financial import Receipt
except Exception:  # pragma: no cover
    Receipt = None  # type: ignore


@dataclass
class RollbackResult:
    success: bool
    message: str
    details: Dict[str, Any]


class ArchiveRollbackService:
    """Restore database state from an ArchiveBatch within 30 days, with safeguards.

    Steps:
    - Verify batch age <= 30 days.
    - Optionally block if new financial activity exists after batch.created_at unless force=True.
    - Take filesystem JSON backups of current data for safety.
    - Transactionally wipe/restore affected tables from snapshots.
    - Delete the original archive batch upon success.
    """

    def __init__(self, backup_dir: str | None = None) -> None:
        self.backup_dir = backup_dir or os.path.join(os.getcwd(), 'data', 'backups')

    def run(self, batch_id: int, *, force: bool = False) -> RollbackResult:
        # Ensure session is in a clean state (important for Postgres 25P02)
        self._reset_session_state()

        # Fetch batch with snapshots eagerly to avoid lazy-load on detached objects
        batch: ArchiveBatch | None = (
            db.session.query(ArchiveBatch)
            .options(joinedload(ArchiveBatch.snapshots))
            .filter(ArchiveBatch.id == batch_id)
            .one_or_none()
        )
        if not batch:
            return RollbackResult(False, "دفعة الأرشيف غير موجودة.", {})

        # Check 30-day window
        created_at: datetime = batch.created_at
        if datetime.utcnow() - created_at > timedelta(days=30):
            return RollbackResult(False, "انتهت مهلة الـ 30 يوماً ولا يمكن التراجع.", {"batch_id": batch_id})

        # Load snapshots into a map
        snaps: List[ArchiveSnapshot] = list(sorted(batch.snapshots, key=lambda s: s.domain))
        by_domain: Dict[str, List[Dict[str, Any]]] = {}
        for s in snaps:
            try:
                payload = json.loads(s.payload_json or '[]')
                if isinstance(payload, list):
                    by_domain[s.domain] = payload
            except Exception:
                by_domain[s.domain] = []

        # Safety check: if there is new activity after batch.created_at
        unsafe_activity = []
        def recent_count(model, ts_field: str = 'created_at') -> int:
            try:
                col = getattr(model, ts_field)
                return db.session.query(model).filter(col > created_at).count()
            except Exception:
                return 0
        # Financially sensitive tables
        for model, name in [
            (StudentFee, 'student_fees'), (Revenue, 'revenues'), (Expense, 'expenses'),
            (SalaryPayment, 'salary_payments'), (TeacherBonus, 'teacher_bonuses'), (TeacherAdvance, 'teacher_advances')
        ]:
            c = recent_count(model)
            if c > 0:
                unsafe_activity.append((name, c))
        if Receipt is not None:
            c = recent_count(Receipt)
            if c > 0:
                unsafe_activity.append(('receipts', c))

        if unsafe_activity and not force:
            return RollbackResult(
                False,
                "تم رصد نشاط مالي بعد إنشاء دفعة الأرشيف؛ التراجع موقوف بدون Force.",
                {"batch_id": batch_id, "unsafe": unsafe_activity}
            )

        # Backup current state to filesystem as JSON
        self._backup_current_state(batch_id)

        # Perform transactional restore
        try:
            sess = db.session
            # Determine if a transaction is already active
            def _in_tx(s):
                try:
                    return bool(s.in_transaction())
                except Exception:
                    try:
                        return s.get_transaction() is not None  # type: ignore[attr-defined]
                    except Exception:
                        return False
            outer_active = _in_tx(sess)

            # Use a SAVEPOINT that works both with and without an outer transaction
            try:
                with sess.begin_nested():
                    # 1) Wipe target tables that will be restored
                    self._wipe_tables()

                    # 2) Restore in dependency-safe order
                    self._restore_classrooms(by_domain.get('classrooms', []))
                    self._restore_teachers(by_domain.get('teachers', []))
                    self._restore_workers(by_domain.get('workers', []))
                    self._restore_students(by_domain.get('students', []))
                    self._restore_financials(by_domain)

                    # 3) Delete archive batch and its snapshots
                    for s in snaps:
                        sess.delete(s)
                    sess.delete(batch)

                # If we didn't have an outer tx, the session is now in an implicit outer tx. Commit it.
                if not outer_active:
                    sess.commit()
                else:
                    sess.flush()
            except Exception:
                try:
                    sess.rollback()
                except Exception:
                    pass
                raise

            try:
                current_app.logger.info(f"Rollback succeeded for archive batch {batch_id}")
            except Exception:
                pass
            return RollbackResult(True, "تم التراجع بنجاح وحذف دفعة الأرشيف.", {"batch_id": batch_id})
        except Exception as e:
            try:
                db.session.rollback()
            except Exception:
                pass
            return RollbackResult(False, f"فشل التراجع: {e}", {"batch_id": batch_id})

    # --------------- Helpers ---------------
    def _reset_session_state(self) -> None:
        try:
            # Clear any prior error/aborted tx on the session (e.g., from previous request work)
            db.session.rollback()
        except Exception:
            pass
        try:
            db.session.close()
        except Exception:
            pass
        try:
            # For scoped_session: ensure a brand new Session for this operation
            db.session.remove()
        except Exception:
            pass
    def _backup_current_state(self, batch_id: int) -> None:
        try:
            ts = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
            base = os.path.join(self.backup_dir, f'rollback_{batch_id}_{ts}')
            os.makedirs(base, exist_ok=True)
            def dump(name: str, rows: List[Dict[str, Any]]):
                with open(os.path.join(base, f'{name}.json'), 'w', encoding='utf-8') as f:
                    json.dump(rows, f, ensure_ascii=False, default=str)

            dump('classrooms', [self._row_classroom(c) for c in Classroom.query.all()])
            dump('students', [self._row_student(s) for s in Student.query.all()])
            dump('student_fees', [self._row_obj(f) for f in StudentFee.query.all()])
            dump('revenues', [self._row_obj(v) for v in Revenue.query.all()])
            dump('expenses', [self._row_obj(e) for e in Expense.query.all()])
            dump('teachers', [self._row_obj(t) for t in Teacher.query.all()])
            dump('workers', [self._row_obj(w) for w in Worker.query.all()])
            dump('salary_payments', [self._row_obj(p) for p in SalaryPayment.query.all()])
            dump('teacher_bonuses', [self._row_obj(b) for b in TeacherBonus.query.all()])
            dump('teacher_advances', [self._row_obj(a) for a in TeacherAdvance.query.all()])
            if Receipt is not None:
                dump('receipts', [self._row_obj(r) for r in Receipt.query.all()])
        except Exception:
            # Best-effort backup; do not block rollback if backup fails
            try:
                current_app.logger.exception('Backup before rollback failed.')
            except Exception:
                pass

    def _wipe_tables(self) -> None:
        # Order chosen to avoid fk issues (wiping dependents first)
        def _wipe(model):
            db.session.query(model).delete(synchronize_session=False)

        try:
            # 0) Association tables (many-to-many) must be cleared first
            db.session.execute(teacher_subjects.delete())
            db.session.execute(classroom_subjects.delete())

            for model in (StudentFee, Revenue, Expense, SalaryPayment, TeacherBonus, TeacherAdvance):
                _wipe(model)
            if Receipt is not None:
                _wipe(Receipt)
            # Students depend on classrooms; teachers/workers are independent
            for model in (Student, Teacher, Worker):
                _wipe(model)
            # Finally classrooms
            _wipe(Classroom)
        except Exception as e:
            # Propagate to outer transaction handler; do not swallow or Postgres will stay in aborted state
            raise

    def _restore_classrooms(self, rows: List[Dict[str, Any]]) -> None:
        objs = []
        for r in rows:
            o = Classroom(
                id=r.get('id'), name=r.get('name'), type=r.get('type'), grade=r.get('grade'),
                fee=r.get('fee'), max_students=r.get('max_students'),
            )
            # optional columns
            if 'student_count' in r:
                o.student_count = r.get('student_count')
            if 'subjects_count' in r:
                o.subjects_count = r.get('subjects_count')
            objs.append(o)
        db.session.bulk_save_objects(objs)

    def _restore_students(self, rows: List[Dict[str, Any]]) -> None:
        objs = []
        for r in rows:
            o = Student(
                id=r.get('id'), name=r.get('name'), age=r.get('age'), address=r.get('address'),
                guardian_phone=r.get('guardian_phone'), classroom_id=r.get('classroom_id'),
            )
            # aggregates and other fields
            for k in ('fees_paid','fees_amount','class_fee','remaining_fee','paid_percent','academic_notes','attendance_percent','absence_percent','registration_method','photo'):
                if k in r:
                    setattr(o, k, r.get(k))
            objs.append(o)
        db.session.bulk_save_objects(objs)

    def _restore_teachers(self, rows: List[Dict[str, Any]]) -> None:
        objs = []
        for r in rows:
            o = Teacher(
                id=r.get('id'), teacher_number=r.get('teacher_number'), full_name=r.get('full_name'),
                academic_degree=r.get('academic_degree'), teaching_grade=r.get('teaching_grade'),
                contract_type=r.get('contract_type'), monthly_salary=r.get('monthly_salary'),
                phone=r.get('phone'), email=r.get('email'), address=r.get('address'),
                hire_date=r.get('hire_date'), is_active=r.get('is_active')
            )
            objs.append(o)
        db.session.bulk_save_objects(objs)

    def _restore_workers(self, rows: List[Dict[str, Any]]) -> None:
        objs = []
        for r in rows:
            o = Worker(
                id=r.get('id'), worker_number=r.get('worker_number'), full_name=r.get('full_name'),
                job_title=r.get('job_title'), contract_type=r.get('contract_type'),
                monthly_salary=r.get('monthly_salary'), phone=r.get('phone'), email=r.get('email'),
                hire_date=r.get('hire_date'), is_active=r.get('is_active')
            )
            objs.append(o)
        db.session.bulk_save_objects(objs)

    def _restore_financials(self, by_domain: Dict[str, List[Dict[str, Any]]]) -> None:
        def ensure_creator(r: Dict[str, Any]) -> Dict[str, Any]:
            if 'created_by' not in r or r.get('created_by') in (None, ''):
                creator_id = self._default_creator_id()
                if creator_id is not None:
                    r = dict(r)
                    r['created_by'] = creator_id
            return r

        def build(model, rows: List[Dict[str, Any]]):
            objs = []
            for r in rows:
                payload = {k: r.get(k) for k in r.keys()}
                # Backfill required created_by for specific models
                if model in (SalaryPayment, TeacherBonus, TeacherAdvance):
                    payload = ensure_creator(payload)
                o = model(**payload)
                # Preserve id if provided
                if 'id' in r:
                    o.id = r['id']
                objs.append(o)
            if objs:
                db.session.bulk_save_objects(objs)
        build(StudentFee, by_domain.get('student_fees', []))
        build(Revenue, by_domain.get('revenues', []))
        build(Expense, by_domain.get('expenses', []))
        build(SalaryPayment, by_domain.get('salary_payments', []))
        build(TeacherBonus, by_domain.get('teacher_bonuses', []))
        build(TeacherAdvance, by_domain.get('teacher_advances', []))
        if Receipt is not None:
            build(Receipt, by_domain.get('receipts', []))

    def _default_creator_id(self) -> int | None:
        try:
            # Prefer an admin user; otherwise first user
            admin = db.session.query(User).filter(User.role == 'admin').order_by(User.id.asc()).first()
            if admin:
                return int(admin.id)
            any_user = db.session.query(User).order_by(User.id.asc()).first()
            return int(any_user.id) if any_user else None
        except Exception:
            return None

    # --------------- Serialization Helpers ---------------
    @staticmethod
    def _row_obj(o: Any) -> Dict[str, Any]:
        d: Dict[str, Any] = {}
        for c in o.__table__.columns:  # type: ignore[attr-defined]
            d[c.name] = getattr(o, c.name)
        return d

    @staticmethod
    def _row_classroom(c: Classroom) -> Dict[str, Any]:
        return {
            'id': c.id, 'name': c.name, 'type': c.type, 'grade': c.grade,
            'fee': c.fee, 'max_students': c.max_students,
            'student_count': getattr(c, 'student_count', None),
            'subjects_count': getattr(c, 'subjects_count', None),
            'created_at': getattr(c, 'created_at', None),
        }

    @staticmethod
    def _row_student(s: Student) -> Dict[str, Any]:
        return {
            'id': s.id, 'name': s.name, 'age': s.age, 'address': s.address,
            'guardian_phone': s.guardian_phone, 'classroom_id': s.classroom_id,
            'fees_paid': s.fees_paid, 'fees_amount': s.fees_amount,
            'class_fee': s.class_fee, 'remaining_fee': s.remaining_fee,
            'paid_percent': s.paid_percent, 'academic_notes': s.academic_notes,
            'attendance_percent': s.attendance_percent, 'absence_percent': s.absence_percent,
            'registration_method': s.registration_method, 'photo': s.photo,
        }
