from app import db
from datetime import datetime

class EmployeeSalary(db.Model):
    """نموذج لتتبع مرتبات جميع الموظفين (مدرسين وعمال)"""
    __tablename__ = 'employee_salaries'
    
    id = db.Column(db.Integer, primary_key=True)
    employee_name = db.Column(db.String(100), nullable=False)  # اسم الموظف
    employee_type = db.Column(db.String(20), nullable=False)  # نوع الموظف (مدرس/عامل)
    employee_id = db.Column(db.Integer, nullable=False)  # معرف الموظف (teacher_id أو worker_id)
    base_salary = db.Column(db.Numeric(10, 2), nullable=False)  # المرتب الأساسي
    advances_deducted = db.Column(db.Numeric(10, 2), default=0)  # السلفيات المخصومة
    net_salary = db.Column(db.Numeric(10, 2), nullable=False)  # صافي المرتب بعد خصم السلفيات
    payment_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    notes = db.Column(db.Text)  # ملاحظات إضافية
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)  # من قام بالصرف
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # العلاقات
    created_by_user = db.relationship('User', backref=db.backref('employee_salaries_created', lazy=True))
    
    def __repr__(self):
        return f'<EmployeeSalary {self.employee_name} ({self.employee_type}): {self.net_salary}>'
    
    def to_dict(self):
        """تحويل البيانات إلى قاموس للاستخدام في API"""
        return {
            'id': self.id,
            'employee_name': self.employee_name,
            'employee_type': self.employee_type,
            'employee_id': self.employee_id,
            'base_salary': float(self.base_salary),
            'advances_deducted': float(self.advances_deducted),
            'net_salary': float(self.net_salary),
            'payment_date': self.payment_date.strftime('%Y-%m-%d %H:%M:%S'),
            'notes': self.notes,
            'created_by': self.created_by,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }
