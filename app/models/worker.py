from app import db
from datetime import datetime

class Worker(db.Model):
    __tablename__ = 'workers'
    id = db.Column(db.Integer, primary_key=True)
    worker_number = db.Column(db.String(16), unique=True, nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    job_title = db.Column(db.String(80), nullable=False)
    contract_type = db.Column(db.String(32), nullable=False)
    monthly_salary = db.Column(db.Float, nullable=True)
    phone = db.Column(db.String(32), nullable=True)
    email = db.Column(db.String(120), nullable=True)
    hire_date = db.Column(db.Date, nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    # مسار صورة العامل النسبية داخل static/ (مثال: uploads/workers/abc.jpg)
    photo_filename = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    # فرع اختياري
    branch_id = db.Column(db.Integer, db.ForeignKey('branch.id'), nullable=True)

    def __repr__(self):
        return f'<Worker {self.worker_number} - {self.full_name}>'
