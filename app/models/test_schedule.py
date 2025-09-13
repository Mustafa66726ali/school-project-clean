from app import db
from datetime import datetime

class TestSchedule(db.Model):
    __tablename__ = 'test_schedules'

    id = db.Column(db.Integer, primary_key=True)
    # الاسم الوصفي للاختبار
    name = db.Column(db.String(200), nullable=False)

    # ربط اختياري بسجل الجدول الأصلي (exam_schedules) لضمان التوافق مع الشاشات الحالية
    exam_schedule_id = db.Column(db.Integer, db.ForeignKey('exam_schedules.id'), nullable=False, index=True)

    # المفاتيح المرتبطة
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False, index=True)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'), nullable=False, index=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'), nullable=False, index=True)

    # التوقيت
    exam_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)

    # حالة الجدول (افتراضياً "مجدول")
    status = db.Column(db.String(20), nullable=False, default='مجدول')

    # طوابع زمنية
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self) -> str:
        return f"<TestSchedule id={self.id} name={self.name!r} date={self.exam_date} status={self.status!r}>"
