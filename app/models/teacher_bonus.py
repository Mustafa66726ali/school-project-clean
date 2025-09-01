from app import db
from datetime import datetime

class TeacherBonus(db.Model):
    """نموذج لتتبع الحوافز المدفوعة للمدرسين"""
    __tablename__ = 'teacher_bonuses'
    
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)  # مبلغ الحافز
    reason = db.Column(db.String(255))  # سبب الحافز
    notes = db.Column(db.Text)  # ملاحظات إضافية
    bonus_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)  # من قام بإضافة الحافز
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # العلاقات
    teacher = db.relationship('Teacher', backref=db.backref('bonuses', lazy=True))
    created_by_user = db.relationship('User', backref=db.backref('bonuses_created', lazy=True))
    
    def __repr__(self):
        return f'<TeacherBonus {self.teacher.full_name}: {self.amount}>'
