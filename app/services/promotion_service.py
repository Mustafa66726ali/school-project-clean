from dataclasses import dataclass
from typing import Dict, List, Any
from datetime import datetime

from app import db
from sqlalchemy import func
from app.models.student import Student
from app.models.classroom import Classroom
from app.models import (
    StudentFee, Revenue, Expense, Teacher, Worker,
    SalaryPayment, TeacherBonus, TeacherAdvance,
)
from app.models.archive import ArchiveBatch, ArchiveSnapshot
import json
from flask import current_app


@dataclass
class PromotionResult:
    success: bool
    message: str
    stats: Dict[str, Any]
    details: Dict[str, Any]


class PromotionService:
    """
    End-of-Year promotion service.
    For now, runs in dry-run mode to compute a summary without changing DB state.
    A future commit will implement actual promotion, graduation, fee reset, and archiving.
    """

    def __init__(self, academic_year_label: str = ""):
        self.academic_year_label = academic_year_label or datetime.utcnow().strftime("%Y/%m")

    def run(self, dry_run: bool = True) -> PromotionResult:
        try:
            # Load classrooms and students
            classes: List[Classroom] = Classroom.query.order_by(Classroom.type.asc(), Classroom.grade.asc()).all()
            students: List[Student] = Student.query.all()

            # Build grade groups per type and robust grade ordering
            def grade_rank(g: str) -> int:
                if g is None:
                    return 0
                g = str(g).strip()
                arabic_map = {
                    'الاول': 1, 'الأول': 1, 'اول': 1,
                    'الثاني': 2, 'ثاني': 2,
                    'الثالث': 3, 'ثالث': 3,
                    'الرابع': 4, 'رابع': 4,
                    'الخامس': 5, 'خامس': 5,
                    'السادس': 6, 'سادس': 6,
                    'السابع': 7, 'سابع': 7,
                    'الثامن': 8, 'ثامن': 8,
                    'التاسع': 9, 'تاسع': 9,
                    'العاشر': 10, 'عاشر': 10,
                    'الحادي عشر': 11, 'حادي عشر': 11,
                    'الثاني عشر': 12, 'ثاني عشر': 12,
                }
                if g in arabic_map:
                    return arabic_map[g]
                # try numeric
                try:
                    return int(g)
                except Exception:
                    return 0

            # Group classrooms by type and then by grade label
            classes_by_type_grade: Dict[str, Dict[str, List[Classroom]]] = {}
            for c in classes:
                classes_by_type_grade.setdefault(c.type, {}).setdefault(c.grade, []).append(c)

            # For each type, sort grades by grade_rank and collect ALL target classrooms per grade (the next grade's sections)
            # Also build a quick lookup from classroom_id to (type, grade)
            cls_meta: Dict[int, Dict[str, str]] = {}
            for c in classes:
                cls_meta[c.id] = {'type': c.type, 'grade': c.grade}

            grade_targets_for_type: Dict[tuple, List[int]] = {}  # (type, grade) -> list of target classroom IDs (next grade sections)
            terminal_grades_for_type: Dict[str, str] = {}  # type -> last grade label
            for t, grades_map in classes_by_type_grade.items():
                sorted_grades = sorted(grades_map.keys(), key=grade_rank)
                if sorted_grades:
                    terminal_grades_for_type[t] = sorted_grades[-1]
                for idx, g in enumerate(sorted_grades):
                    if idx < len(sorted_grades) - 1:
                        next_grade = sorted_grades[idx + 1]
                        # collect all classrooms of next grade as targets (sorted by id for determinism)
                        target_clss = sorted(grades_map[next_grade], key=lambda x: x.id)
                        grade_targets_for_type[(t, g)] = [x.id for x in target_clss]

            to_promote = 0
            to_graduate = 0
            fee_resets = 0

            per_class: Dict[int, Dict[str, int]] = {}
            for s in students:
                cls_id = s.classroom_id
                meta = cls_meta.get(cls_id or -1)
                if not meta:
                    continue
                t = meta['type']
                g = meta['grade']
                if terminal_grades_for_type.get(t) == g:
                    to_graduate += 1
                    per_class.setdefault(cls_id, {"promote": 0, "graduate": 0})["graduate"] += 1
                else:
                    if (t, g) in grade_targets_for_type:
                        to_promote += 1
                        per_class.setdefault(cls_id, {"promote": 0, "graduate": 0})["promote"] += 1

                # Fee reset is intended for all continuing students for the new year
                # We'll count all students; actual logic may differ (e.g., exclude graduates)
                fee_resets += 1

            # Compute terminal classrooms count from the last grade of each type
            terminal_classrooms_count = 0
            for t, last_g in terminal_grades_for_type.items():
                try:
                    terminal_classrooms_count += len(classes_by_type_grade.get(t, {}).get(last_g, []))
                except Exception:
                    pass

            stats = {
                "total_students": len(students),
                "to_promote": to_promote,
                "to_graduate": to_graduate,
                "fee_resets": fee_resets,
                "terminal_classrooms_count": terminal_classrooms_count,
            }

            details = {
                "per_class": per_class,
                "grade_targets_for_type": {f"{k[0]}::{k[1]}": v for k, v in grade_targets_for_type.items()},
                "terminal_grades_for_type": terminal_grades_for_type,
                "academic_year": self.academic_year_label,
                "dry_run": dry_run,
            }

            if dry_run:
                return PromotionResult(True, "Dry-run summary computed.", stats, details)

            # Real execution: transactionally archive current state, promote/graduate (merge by grade), and reset fees
            promoted = 0
            graduated = 0
            fee_resets_done = 0
            batch_id = None
            # Execute changes, then commit explicitly to avoid nested transaction issues
            # 1) Create archive batch
            batch = ArchiveBatch(
                academic_year=self.academic_year_label,
                total_students=len(students),
                total_classes=len(classes),
            )
            db.session.add(batch)
            db.session.flush()
            batch_id = batch.id

            # 2) Snapshot helper
            def add_snapshot(domain: str, rows: List[dict]):
                snap = ArchiveSnapshot(
                    batch_id=batch.id,
                    domain=domain,
                    item_count=len(rows),
                    payload_json=json.dumps(rows, ensure_ascii=False, default=str),
                )
                db.session.add(snap)

            # 3) Serialize and store snapshots
            add_snapshot('classrooms', [
                    {
                        'id': c.id, 'name': c.name, 'type': c.type, 'grade': c.grade,
                        'fee': c.fee, 'max_students': c.max_students,
                        'student_count': c.student_count, 'subjects_count': c.subjects_count,
                        'created_at': c.created_at,
                    } for c in classes
                ])
            add_snapshot('students', [
                    {
                        'id': s.id, 'name': s.name, 'age': s.age, 'address': s.address,
                        'guardian_phone': s.guardian_phone, 'classroom_id': s.classroom_id,
                        'fees_paid': s.fees_paid, 'fees_amount': s.fees_amount,
                        'class_fee': s.class_fee, 'remaining_fee': s.remaining_fee,
                        'paid_percent': s.paid_percent,
                        'academic_notes': s.academic_notes,
                        'attendance_percent': s.attendance_percent,
                        'absence_percent': s.absence_percent,
                        'registration_method': s.registration_method,
                        'photo': s.photo,
                    } for s in students
                ])
            fees = StudentFee.query.all()
            add_snapshot('student_fees', [
                    {
                        'id': f.id, 'student_id': f.student_id, 'amount': f.amount,
                        'fee_type': f.fee_type, 'description': f.description,
                        'is_paid': f.is_paid, 'payment_date': f.payment_date,
                        'created_at': f.created_at,
                    } for f in fees
                ])
            receipts = []
            try:
                from app.models.financial import Receipt
                receipts = Receipt.query.all()
            except Exception:
                receipts = []
            add_snapshot('receipts', [
                    {
                        'id': r.id, 'student_id': r.student_id, 'student_name': r.student_name,
                        'classroom_name': r.classroom_name, 'amount': r.amount,
                        'total_paid': r.total_paid, 'total_fees': r.total_fees,
                        'remaining_amount': r.remaining_amount,
                        'receipt_number': r.receipt_number, 'payment_date': r.payment_date,
                        'school_name': r.school_name, 'signature': r.signature,
                        'created_at': r.created_at,
                    } for r in receipts
                ])
            revs = Revenue.query.all()
            add_snapshot('revenues', [
                    {
                        'id': v.id, 'source': v.source, 'description': v.description,
                        'amount': v.amount, 'date': v.date, 'created_at': v.created_at,
                    } for v in revs
                ])
            exps = Expense.query.all()
            add_snapshot('expenses', [
                    {
                        'id': e.id, 'name': e.name, 'category': e.category, 'subcategory': e.subcategory,
                        'amount': e.amount, 'recipient_name': e.recipient_name, 'reason': e.reason,
                        'notes': e.notes, 'description': e.description,
                        'recipient_type': e.recipient_type, 'recipient_id': e.recipient_id,
                        'expense_date': e.expense_date, 'created_by': e.created_by,
                        'created_at': e.created_at,
                    } for e in exps
                ])
            pays = SalaryPayment.query.all()
            add_snapshot('salary_payments', [
                    {
                        'id': p.id, 'teacher_id': p.teacher_id, 'amount': p.amount,
                        'payment_date': p.payment_date, 'notes': p.notes,
                    } for p in pays
                ])
            bonuses = TeacherBonus.query.all()
            add_snapshot('teacher_bonuses', [
                    {
                        'id': b.id, 'teacher_id': b.teacher_id, 'amount': b.amount,
                        'bonus_date': b.bonus_date, 'notes': b.notes,
                    } for b in bonuses
                ])
            advances = TeacherAdvance.query.all()
            add_snapshot('teacher_advances', [
                    {
                        'id': a.id, 'teacher_id': a.teacher_id, 'amount': a.amount,
                        'advance_date': a.advance_date, 'remaining_amount': a.remaining_amount,
                        'is_fully_deducted': a.is_fully_deducted,
                    } for a in advances
                ])
            teachers = Teacher.query.all()
            add_snapshot('teachers', [
                    {
                        'id': t.id, 'teacher_number': t.teacher_number, 'full_name': t.full_name,
                        'academic_degree': t.academic_degree, 'teaching_grade': t.teaching_grade,
                        'contract_type': t.contract_type, 'monthly_salary': float(t.monthly_salary) if t.monthly_salary is not None else None,
                        'phone': t.phone, 'email': t.email, 'address': t.address,
                        'hire_date': t.hire_date, 'is_active': t.is_active,
                        'created_at': t.created_at,
                    } for t in teachers
                ])
            workers = Worker.query.all()
            add_snapshot('workers', [
                    {
                        'id': w.id, 'worker_number': w.worker_number, 'full_name': w.full_name,
                        'job_title': w.job_title, 'contract_type': w.contract_type,
                        'monthly_salary': w.monthly_salary, 'phone': w.phone,
                        'email': w.email, 'hire_date': w.hire_date, 'is_active': w.is_active,
                        'created_at': w.created_at,
                    } for w in workers
                ])

            # 4) Perform promotions/graduations and reset fees
            graduates: List[dict] = []
            # Round-robin indices per (type, grade)
            rr_index: Dict[tuple, int] = {}

            for s in students:
                cls_id = s.classroom_id
                meta = cls_meta.get(cls_id or -1)
                if not meta:
                    continue
                t = meta['type']
                g = meta['grade']
                # Graduate terminal grade
                if terminal_grades_for_type.get(t) == g:
                    graduates.append({'student_id': s.id, 'name': s.name, 'from_classroom_id': cls_id})
                    graduated += 1
                    # نبقي classroom_id كما هو أو نفصله لاحقًا إذا رغبت
                else:
                    # Promote: distribute students across all next-grade classrooms using round-robin
                    targets = grade_targets_for_type.get((t, g), [])
                    if targets:
                        idx = rr_index.get((t, g), 0)
                        to_id = targets[idx % len(targets)]
                        rr_index[(t, g)] = idx + 1
                        s.classroom_id = to_id
                        promoted += 1
                # Reset fee-related aggregates for new year
                s.fees_paid = False
                s.fees_amount = 0.0
                s.remaining_fee = float(s.class_fee or 0)
                s.paid_percent = 0.0
                fee_resets_done += 1

            if graduates:
                add_snapshot('graduates', graduates)

            # 5) تصفير البيانات المالية بنقلها للأرشيف ثم تفريغ الجداول لبداية عام جديد
            # ننفّذ عمليات حذف شاملة للجداول المالية الأساسية
            # StudentFee, Revenue, Expense, SalaryPayment, TeacherBonus, TeacherAdvance, Receipt (إن وُجد)
            # ملاحظة: يتم الاحتفاظ بسجلات الطلاب/المعلمين دون حذف.
            try:
                # حذف رسوم الطلاب المفصلة
                db.session.query(StudentFee).delete(synchronize_session=False)
            except Exception:
                pass
            try:
                db.session.query(Revenue).delete(synchronize_session=False)
            except Exception:
                pass
            try:
                db.session.query(Expense).delete(synchronize_session=False)
            except Exception:
                pass
            try:
                db.session.query(SalaryPayment).delete(synchronize_session=False)
            except Exception:
                pass
            try:
                db.session.query(TeacherBonus).delete(synchronize_session=False)
            except Exception:
                pass
            try:
                db.session.query(TeacherAdvance).delete(synchronize_session=False)
            except Exception:
                pass
            try:
                from app.models.financial import Receipt as _Receipt
                db.session.query(_Receipt).delete(synchronize_session=False)
            except Exception:
                pass

            # 6) تحديث سعة الفصول تلقائيًا لتتوافق مع العدد الفعلي بعد الترقية
            # نحسب عدد الطلاب لكل فصل، ثم نضبط student_count وmax_students إذا تجاوز العدد السعة الحالية
            counts = db.session.query(Student.classroom_id, func.count(Student.id)).group_by(Student.classroom_id).all()
            counts_map = {cid: cnt for cid, cnt in counts if cid is not None}
            # عدّل الفصول ذات طلاب
            if counts_map:
                affected_classes = Classroom.query.filter(Classroom.id.in_(list(counts_map.keys()))).all()
                for c in affected_classes:
                    actual = counts_map.get(c.id, 0)
                    c.student_count = actual
                    if actual > (c.max_students or 0):
                        c.max_students = actual
            # صفّر الفصول الخالية (لا تظهر في counts_map)
            all_classes = Classroom.query.all()
            empty_classes = [c for c in all_classes if c.id not in counts_map]
            for c in empty_classes:
                c.student_count = 0

            # Commit at the end
            db.session.commit()

            details['archive_batch_id'] = batch_id
            stats.update({
                'promoted': promoted,
                'graduated': graduated,
                'fee_resets_done': fee_resets_done,
            })

            try:
                current_app.logger.info(f"EOY executed: batch={batch_id} promoted={promoted} graduated={graduated} fee_resets={fee_resets_done}")
            except Exception:
                pass

            return PromotionResult(True, "Promotion and archiving executed successfully.", stats, details)
        except Exception as e:
            db.session.rollback()
            return PromotionResult(False, f"Failed to run promotion: {e}", {}, {})
