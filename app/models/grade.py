from app import db
from datetime import datetime

class Grade(db.Model):
    __tablename__ = 'grades'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False)
    exam_schedule_id = db.Column(db.Integer, db.ForeignKey('exam_schedules.id'), nullable=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'), nullable=False)

    score = db.Column(db.Float, nullable=False)
    max_score = db.Column(db.Float, nullable=False, default=100.0)
    # new fields for pass/evaluation tracking
    min_required = db.Column(db.Float, nullable=True)
    pass_status = db.Column(db.String(10), nullable=True)  # 'ناجح' أو 'راسب'
    evaluation = db.Column(db.String(20), nullable=True)   # تقدير نصي
    notes = db.Column(db.String(200))

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    locked_at = db.Column(db.DateTime, nullable=True)

    student = db.relationship('Student')
    classroom = db.relationship('Classroom')
    subject = db.relationship('Subject')
    exam = db.relationship('ExamSchedule')
    teacher = db.relationship('Teacher')

    __table_args__ = (
        db.UniqueConstraint('student_id', 'subject_id', 'exam_schedule_id', name='uq_grade_student_subject_exam'),
    )

    def is_locked(self):
        return self.locked_at is not None

    def __repr__(self):
        return f"<Grade student={self.student_id} subject={self.subject_id} score={self.score}/{self.max_score}>"
