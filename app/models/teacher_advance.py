from app import db
from datetime import datetime

class TeacherAdvance(db.Model):
    """نموذج لتتبع السلفيات المدفوعة للمدرسين"""
    __tablename__ = 'teacher_advances'
    
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)  # مبلغ السلفة
    remaining_amount = db.Column(db.Numeric(10, 2), nullable=False)  # المبلغ المتبقي للخصم
    notes = db.Column(db.Text)  # ملاحظات إضافية
    advance_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)  # من قام بإعطاء السلفة
    is_fully_deducted = db.Column(db.Boolean, default=False)  # هل تم خصم السلفة بالكامل
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # العلاقات
    teacher = db.relationship('Teacher', backref=db.backref('advances', lazy=True))
    created_by_user = db.relationship('User', backref=db.backref('advances_created', lazy=True))
    
    def __repr__(self):
        return f'<TeacherAdvance {self.teacher.full_name}: {self.amount}>'
    
    def get_deducted_amount(self):
        """حساب المبلغ المخصوم من السلفة"""
        return float(self.amount) - float(self.remaining_amount)
    
    def deduct_amount(self, deduction_amount):
        """خصم مبلغ من السلفة"""
        if deduction_amount <= self.remaining_amount:
            self.remaining_amount -= deduction_amount
            if self.remaining_amount <= 0:
                self.remaining_amount = 0
                self.is_fully_deducted = True
            return True
        return False
