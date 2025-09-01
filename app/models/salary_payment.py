from app import db
from datetime import datetime

class SalaryPayment(db.Model):
    """نموذج لتتبع مدفوعات المرتبات للمدرسين"""
    __tablename__ = 'salary_payments'
    
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)  # المبلغ المصروف
    payment_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    notes = db.Column(db.Text)  # ملاحظات إضافية
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)  # من قام بالصرف
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # العلاقات
    teacher = db.relationship('Teacher', backref=db.backref('salary_payments', lazy=True))
    created_by_user = db.relationship('User', backref=db.backref('salary_payments_created', lazy=True))
    
    def __repr__(self):
        return f'<SalaryPayment {self.teacher.full_name}: {self.amount}>'
