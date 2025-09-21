from app import db
from datetime import datetime

from .teacher_subjects import teacher_subjects

class Teacher(db.Model):
    __tablename__ = 'teachers'
    
    id = db.Column(db.Integer, primary_key=True)
    teacher_number = db.Column(db.String(20), unique=True, nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    academic_degree = db.Column(db.String(50), nullable=False)  # بكالوريوس، ماجستير، دكتوراه، دبلوم
    teaching_grade = db.Column(db.String(20))  # درجة التدريس من الأولى إلى الرابعة عشر
    contract_type = db.Column(db.String(50), nullable=False)  # دائم، مؤقت، جزئي
    monthly_salary = db.Column(db.Numeric(10, 2))  # المرتب الشهري بالآلاف جنيه سوداني
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120), unique=True)
    address = db.Column(db.Text)
    hire_date = db.Column(db.Date, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    # مسار صورة المدرس النسبية داخل static/ (مثال: uploads/teachers/abc.jpg)
    photo_filename = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    # فرع اختياري
    branch_id = db.Column(db.Integer, db.ForeignKey('branch.id'), nullable=True)
    
    def get_total_earned(self):
        """حساب إجمالي المرتبات المستحقة منذ تاريخ التعيين"""
        if not self.monthly_salary or not self.hire_date:
            return 0
        
        from datetime import date
        today = date.today()
        hire_date = self.hire_date
        
        # حساب عدد الأشهر منذ التعيين
        months_worked = (today.year - hire_date.year) * 12 + (today.month - hire_date.month)
        if today.day < hire_date.day:
            months_worked -= 1
            
        return max(0, months_worked * float(self.monthly_salary))
    
    def get_total_paid(self):
        """حساب إجمالي المبالغ المصروفة"""
        from app.models.salary_payment import SalaryPayment
        total = db.session.query(db.func.sum(SalaryPayment.amount)).filter_by(teacher_id=self.id).scalar()
        return float(total) if total else 0
    
    def get_available_balance(self):
        """حساب الرصيد المتاح (المستحق - المصروف)"""
        return self.get_total_earned() - self.get_total_paid()
    
    def get_last_payment(self):
        """الحصول على آخر مبلغ تم صرفه"""
        from app.models.salary_payment import SalaryPayment
        return SalaryPayment.query.filter_by(teacher_id=self.id).order_by(SalaryPayment.payment_date.desc()).first()
    
    def get_total_bonuses(self):
        """حساب إجمالي الحوافز المدفوعة"""
        from app.models.teacher_bonus import TeacherBonus
        total = db.session.query(db.func.sum(TeacherBonus.amount)).filter_by(teacher_id=self.id).scalar()
        return float(total) if total else 0
    
    def get_available_balance_with_bonuses(self):
        """حساب الرصيد المتاح مع الحوافز (المستحق + الحوافز - المصروف)"""
        return self.get_total_earned() + self.get_total_bonuses() - self.get_total_paid()
    
    def get_last_bonus(self):
        """الحصول على آخر حافز تم دفعه"""
        from app.models.teacher_bonus import TeacherBonus
        return TeacherBonus.query.filter_by(teacher_id=self.id).order_by(TeacherBonus.bonus_date.desc()).first()
    
    def get_total_advances(self):
        """حساب إجمالي السلفيات المأخوذة"""
        from app.models.teacher_advance import TeacherAdvance
        total = db.session.query(db.func.sum(TeacherAdvance.amount)).filter_by(teacher_id=self.id).scalar()
        return float(total) if total else 0
    
    def get_remaining_advances(self):
        """حساب إجمالي السلفيات المتبقية للخصم"""
        from app.models.teacher_advance import TeacherAdvance
        total = db.session.query(db.func.sum(TeacherAdvance.remaining_amount)).filter_by(
            teacher_id=self.id, is_fully_deducted=False
        ).scalar()
        return float(total) if total else 0

    # --- منطق الرصيد بحسب المرتبات المُضافة فعلياً ---
    def get_total_added_salary(self):
        """إجمالي المرتبات المضافة يدوياً (EmployeeSalary.net_salary) للمدرس"""
        from app.models.employee_salary import EmployeeSalary
        total = db.session.query(db.func.sum(EmployeeSalary.net_salary)).filter(
            EmployeeSalary.employee_type == 'teacher',
            EmployeeSalary.employee_id == self.id
        ).scalar()
        # القيم في DB مخزنة ×1000، نعيدها بالجنيه
        return (float(total) / 1000.0) if total else 0.0

    def get_available_added_balance(self):
        """الرصيد المتبقي من المرتبات المضافة بعد خصم المصروفات المسجلة (SalaryPayment)"""
        return max(0.0, self.get_total_added_salary() - self.get_total_paid())

    def get_available_added_balance_after_advances(self):
        """الرصيد المتاح للصرف = (المرتبات المضافة - المصروفات) - السلفيات المتبقية"""
        base = self.get_available_added_balance()
        remaining_advances = self.get_remaining_advances()
        return max(0.0, base - remaining_advances)
    
    def get_available_balance_after_advances(self):
        """حساب الرصيد المتاح بعد خصم السلفيات المتبقية"""
        current_balance = self.get_available_balance_with_bonuses()
        remaining_advances = self.get_remaining_advances()
        
        # الرصيد المتاح للصرف = الرصيد الحالي - السلفيات المتبقية
        available_for_withdrawal = current_balance - remaining_advances
        return max(0, available_for_withdrawal)  # لا يمكن أن يكون سالباً

    def get_available_added_balance_with_bonuses_after_advances(self):
        """
        الرصيد المتاح النهائي (بالاعتماد على المرتبات المُضافة فعليًا):
        = (إجمالي المرتبات المضافة + إجمالي الحوافز) - إجمالي المصروفات - السلفيات المتبقية
        """
        total_added = float(self.get_total_added_salary() or 0.0)
        total_bonuses = float(self.get_total_bonuses() or 0.0)
        total_paid = float(self.get_total_paid() or 0.0)
        remaining_advances = float(self.get_remaining_advances() or 0.0)
        base = max(0.0, (total_added + total_bonuses) - total_paid)
        return max(0.0, base - remaining_advances)
    
    def get_last_advance(self):
        """الحصول على آخر سلفة تم أخذها"""
        from app.models.teacher_advance import TeacherAdvance
        return TeacherAdvance.query.filter_by(teacher_id=self.id).order_by(TeacherAdvance.advance_date.desc()).first()
    
    def auto_deduct_advances(self, payment_amount):
        """خصم السلفيات تلقائياً من مبلغ الصرف"""
        from app.models.teacher_advance import TeacherAdvance
        
        # الحصول على السلفيات غير المسددة مرتبة حسب التاريخ
        unpaid_advances = TeacherAdvance.query.filter(
            TeacherAdvance.teacher_id == self.id,
            TeacherAdvance.remaining_amount > 0
        ).order_by(TeacherAdvance.advance_date.asc()).all()
        
        remaining_payment = payment_amount
        deductions_made = []
        
        for advance in unpaid_advances:
            if remaining_payment <= 0:
                break
                
            # حساب المبلغ الذي يمكن خصمه من هذه السلفة
            deduction_amount = min(float(advance.remaining_amount), remaining_payment)
            
            if deduction_amount > 0:
                # خصم المبلغ من السلفة
                advance.remaining_amount = float(advance.remaining_amount) - deduction_amount
                if advance.remaining_amount <= 0:
                    advance.remaining_amount = 0
                    advance.is_fully_deducted = True
                
                remaining_payment -= deduction_amount
                deductions_made.append({
                    'advance_id': advance.id,
                    'deduction_amount': deduction_amount,
                    'remaining_amount': advance.remaining_amount
                })
        
        return deductions_made
    
    def can_take_advance(self, amount):
        """التحقق من إمكانية أخذ سلفة (لا تزيد عن المرتب الشهري)"""
        if not self.monthly_salary:
            return False, "لم يتم تحديد المرتب الشهري"
        
        monthly_salary = float(self.monthly_salary)
        if amount > monthly_salary:
            return False, f"لا يمكن أخذ سلفة أكبر من المرتب الشهري ({monthly_salary:,.0f} ألف ج.س)"
        
        return True, "يمكن أخذ السلفة"

    # علاقة many-to-many مع المواد
    subjects = db.relationship('Subject', secondary=teacher_subjects, back_populates='teachers')

    def __repr__(self):
        return f'<Teacher {self.teacher_number} - {self.full_name}>'
