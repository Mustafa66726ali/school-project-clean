from app import db
from datetime import datetime

class Timetable(db.Model):
    __tablename__ = 'timetables'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    schedule = db.Column(db.Text, nullable=True)      # بيانات الجدول (JSON)
    period_times = db.Column(db.Text, nullable=True)  # أوقات الحصص (JSON)

    classroom = db.relationship('Classroom', backref=db.backref('timetables', lazy=True))

    def __repr__(self):
        return f'<Timetable {self.name}>'
