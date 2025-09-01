from app import db
from datetime import date, datetime

class Attendance(db.Model):
    __tablename__ = 'attendance'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'), nullable=False)
    day = db.Column(db.Date, nullable=False, default=date.today)
    status = db.Column(db.String(10), nullable=False, default='present')  # present, absent, late
    notes = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    student = db.relationship('Student')
    classroom = db.relationship('Classroom')
    subject = db.relationship('Subject')
    teacher = db.relationship('Teacher')

    __table_args__ = (
        db.UniqueConstraint('student_id', 'subject_id', 'day', name='uq_attendance_student_subject_day'),
    )

    def __repr__(self):
        return f"<Attendance student={self.student_id} subject={self.subject_id} day={self.day} status={self.status}>"
