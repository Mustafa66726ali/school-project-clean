#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from app import db
from datetime import datetime
from sqlalchemy import func
from app.models.student import Student

class StudentFee(db.Model):
    """نموذج رسوم الطلاب"""
    __tablename__ = 'student_fees'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False, default=0.0)
    fee_type = db.Column(db.String(100), nullable=False, default='رسوم دراسية')
    description = db.Column(db.Text)
    is_paid = db.Column(db.Boolean, default=False)
    payment_date = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # العلاقات
    student = db.relationship('Student', backref='fees')
    
    def __repr__(self):
        return f'<StudentFee {self.student_id}: {self.amount}>'

class Revenue(db.Model):
    """نموذج الإيرادات"""
    __tablename__ = 'revenues'
    
    id = db.Column(db.Integer, primary_key=True)
    source = db.Column(db.String(100), nullable=False, default='إيراد عام')
    description = db.Column(db.Text)
    amount = db.Column(db.Float, nullable=False, default=0.0)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Revenue {self.source}: {self.amount}>'

class Receipt(db.Model):
    """نموذج الإيصالات المعتمدة"""
    __tablename__ = 'receipts'

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    student_name = db.Column(db.String(100), nullable=False)
    classroom_name = db.Column(db.String(100), nullable=False)
    amount = db.Column(db.Float, nullable=False)  # المبلغ المدفوع في هذه المرة
    total_paid = db.Column(db.Float, nullable=True, default=0.0)  # إجمالي المدفوع حتى الآن
    total_fees = db.Column(db.Float, nullable=True, default=0.0)  # إجمالي الرسوم
    remaining_amount = db.Column(db.Float, nullable=True, default=0.0)  # المبلغ المتبقي بعد الدفع
    receipt_number = db.Column(db.String(30), unique=True, nullable=False)
    payment_date = db.Column(db.DateTime, nullable=False)
    school_name = db.Column(db.String(100), nullable=False)
    signature = db.Column(db.String(100), nullable=True)  # اسم المدير/المحاسب
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # العلاقات
    student = db.relationship('Student', backref='receipts')

    def __repr__(self):
        return f'<Receipt {self.receipt_number} - {self.student_name} - {self.amount}>'

class Expense(db.Model):
    """نموذج المصروفات"""
    __tablename__ = 'expenses'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)  # اسم المصروف
    category = db.Column(db.String(100), nullable=False)  # نوع المصروف (رواتب، قرطاسية، فعاليات، إلخ)
    subcategory = db.Column(db.String(100))  # فئة فرعية
    amount = db.Column(db.Float, nullable=False, default=0.0)
    recipient_name = db.Column(db.String(200), nullable=False)  # اسم المستلم
    reason = db.Column(db.String(500), nullable=False)  # سبب الصرف
    notes = db.Column(db.Text)  # ملاحظات إضافية
    description = db.Column(db.Text)  # وصف تفصيلي (للتوافق مع النظام القديم)
    recipient_type = db.Column(db.String(50))  # teacher, worker, supplier, other
    recipient_id = db.Column(db.Integer)  # ID المستفيد (مدرس أو عامل)
    expense_date = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # العلاقات
    creator = db.relationship('User', backref='expenses_created')
    
    def __repr__(self):
        return f'<Expense {self.category}: {self.amount}>'



class FinancialSummary:
    """فئة لحساب الملخص المالي"""
    
    @staticmethod
    def get_total_student_fees():
        """حساب إجمالي رسوم الطلاب (إجمالي المطلوب) من حقول الطلاب"""
        total = db.session.query(func.sum(Student.class_fee)).scalar()
        return float(total or 0.0)
        
    @staticmethod
    def get_paid_student_fees():
        """حساب إجمالي الرسوم المدفوعة من حقول الطلاب"""
        total = db.session.query(func.sum(Student.fees_amount)).scalar()
        return float(total or 0.0)
        
    @staticmethod
    def get_unpaid_student_fees():
        """حساب إجمالي الرسوم غير المدفوعة من حقول الطلاب"""
        total = db.session.query(func.sum(Student.remaining_fee)).scalar()
        return float(total or 0.0)
    
    @staticmethod
    def get_total_expenses():
        """حساب إجمالي المصروفات"""
        total = db.session.query(func.sum(Expense.amount)).scalar()
        return total or 0.0
    
    @staticmethod
    def get_expenses_by_category(category):
        """حساب المصروفات حسب الفئة"""
        total = db.session.query(func.sum(Expense.amount)).filter(
            Expense.category == category
        ).scalar()
        return total or 0.0
    
    @staticmethod
    def get_teacher_salaries():
        """حساب إجمالي الرواتب المصروفة فعليًا للمدرسين"""
        from app.models.salary_payment import SalaryPayment
        total = db.session.query(func.sum(SalaryPayment.amount)).scalar()
        return float(total or 0.0)
    
    @staticmethod
    def get_teacher_bonuses():
        """حساب إجمالي حوافز المدرسين"""
        from app.models.teacher_bonus import TeacherBonus
        total = db.session.query(func.sum(TeacherBonus.amount)).scalar()
        return total or 0.0
    
    @staticmethod
    def get_worker_salaries():
        """حساب إجمالي رواتب العمال"""
        from app.models.salary_payment import SalaryPayment
        total = db.session.query(func.sum(SalaryPayment.amount)).scalar()
        return total or 0.0

    @staticmethod
    def get_total_added_salaries(employee_type: str = None):
        """حساب إجمالي المرتبات المضافة (EmployeeSalary.net_salary).
        إذا تم تمرير employee_type فيتم التصفية (teacher/worker)، وإلا فالمجموع الكلي."""
        from app.models.employee_salary import EmployeeSalary
        query = db.session.query(func.sum(EmployeeSalary.net_salary))
        if employee_type:
            query = query.filter(EmployeeSalary.employee_type == employee_type)
        total = query.scalar() or 0.0
        # المخزن في DB مضروب ×1000، نعيده بالجنيه
        return float(total) / 1000.0
    
    @staticmethod
    def get_total_revenues():
        """حساب إجمالي الإيرادات (رسوم الطلاب المدفوعة فعلياً)"""
        # جمع رسوم الطلاب المدفوعة من جدول StudentFee
        student_fees_total = db.session.query(func.sum(StudentFee.amount)).filter(
            StudentFee.is_paid == True
        ).scalar()
        
        # جمع الإيرادات الأخرى من جدول Revenue (إن وجدت)
        other_revenues_total = db.session.query(func.sum(Revenue.amount)).scalar()
        
        total_student_fees = float(student_fees_total or 0.0)
        total_other_revenues = float(other_revenues_total or 0.0)
        
        return total_student_fees + total_other_revenues
    
    @staticmethod
    def get_available_balance():
        """حساب الرصيد المتوفر (الإيرادات - المصروفات)"""
        revenues = FinancialSummary.get_total_revenues()
        expenses = FinancialSummary.get_total_expenses()  # مصروفات غير المرتبات المضافة
        # جميع المرتبات المضافة للمحافظ
        # حسب الطلب الحالي: يتم خصمها بعد مضاعفتها ×1000
        added_salaries = FinancialSummary.get_total_added_salaries() * 1000.0
        teacher_bonuses = FinancialSummary.get_teacher_bonuses()

        # حسب المطلوب: نعتبر المرتبات المضافة التزاماً وتُخصم من الرصيد المتاح
        total_deductions = float(expenses) + float(added_salaries) + float(teacher_bonuses)
        return float(revenues) - total_deductions
    
    @staticmethod
    def get_total_consumed_balance():
        """حساب إجمالي الرصيد المستهلك (جميع المصروفات)"""
        expenses = FinancialSummary.get_total_expenses()
        added_salaries = FinancialSummary.get_total_added_salaries()
        teacher_bonuses = FinancialSummary.get_teacher_bonuses()
        return float(expenses) + float(added_salaries) + float(teacher_bonuses)
    
    @staticmethod
    def get_financial_summary():
        """الحصول على ملخص مالي شامل"""
        return {
            'total_revenues': FinancialSummary.get_total_revenues(),
            'total_student_fees': FinancialSummary.get_total_student_fees(),
            'paid_student_fees': FinancialSummary.get_paid_student_fees(),
            'unpaid_student_fees': FinancialSummary.get_unpaid_student_fees(),
            'total_expenses': FinancialSummary.get_total_expenses(),
            'teacher_salaries': FinancialSummary.get_teacher_salaries(),
            'teacher_bonuses': FinancialSummary.get_teacher_bonuses(),
            'worker_salaries': FinancialSummary.get_worker_salaries(),
            'total_consumed_balance': FinancialSummary.get_total_consumed_balance(),
            'available_balance': FinancialSummary.get_available_balance()
        }
