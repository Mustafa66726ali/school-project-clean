from app import db
from datetime import datetime

class OnlineRegistration(db.Model):
    __tablename__ = 'online_registrations'

    id = db.Column(db.Integer, primary_key=True)
    # رقم أو كود التسجيل الخارجي (اختياري)
    registration_number = db.Column(db.String(50), unique=True, nullable=True)
    student_name = db.Column(db.String(120), nullable=False)
    # نوع المستوى: ابتدائي / متوسط
    level_type = db.Column(db.String(20), nullable=True)
    class_level = db.Column(db.String(80), nullable=True)
    # حالات: new, review, done
    status = db.Column(db.String(16), nullable=False, default='new')
    guardian_name = db.Column(db.String(120), nullable=True)
    phone = db.Column(db.String(30), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    # مسارات صور مرفوعة (يُخزن اسم الملف فقط في static/uploads)
    student_photo_path = db.Column(db.String(255), nullable=True)
    report_card_path = db.Column(db.String(255), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def status_label(self) -> str:
        mapping = {
            'new': 'جديد',
            'review': 'قيد المراجعة',
            'done': 'مكتمل',
        }
        return mapping.get((self.status or '').strip().lower(), self.status or '')
