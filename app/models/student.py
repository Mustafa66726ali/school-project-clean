from app import db

class Student(db.Model):
    __tablename__ = 'students'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    age = db.Column(db.Integer, nullable=True)
    address = db.Column(db.String(200), nullable=True)
    guardian_phone = db.Column(db.String(20), nullable=True)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id', name='fk_students_classroom_id'), nullable=False)
    fees_paid = db.Column(db.Boolean, default=False)
    fees_amount = db.Column(db.Float, nullable=True)
    class_fee = db.Column(db.Integer, nullable=True)  # نسخة من رسوم الفصل للحساب السريع
    remaining_fee = db.Column(db.Float, nullable=True)
    paid_percent = db.Column(db.Float, nullable=True)
    academic_notes = db.Column(db.Text, nullable=True)
    attendance_percent = db.Column(db.Float, nullable=True)
    absence_percent = db.Column(db.Float, nullable=True)

    def __repr__(self):
        return f'<Student {self.name} - {self.classroom_id}>'
