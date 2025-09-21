from app import db
from datetime import date, datetime

class TeacherAttendance(db.Model):
    __tablename__ = 'teacher_attendance'
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'), nullable=False)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False)
    day = db.Column(db.Date, nullable=False, default=date.today)
    status = db.Column(db.String(10), nullable=False, default='present')  # present, absent, late
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    teacher = db.relationship('Teacher')
    classroom = db.relationship('Classroom')
    subject = db.relationship('Subject')

    __table_args__ = (
        db.UniqueConstraint('teacher_id', 'subject_id', 'day', name='uq_teacher_attendance_unique'),
    )

    def __repr__(self):
        return f"<TeacherAttendance teacher={self.teacher_id} subject={self.subject_id} day={self.day} status={self.status}>"
