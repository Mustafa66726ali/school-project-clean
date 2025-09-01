from app import db

class StudentResult(db.Model):
    __tablename__ = 'student_results'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'))
    subject = db.Column(db.String(100), nullable=False)
    score = db.Column(db.Float, nullable=False)
    term = db.Column(db.String(50), nullable=True)
    notes = db.Column(db.String(200), nullable=True)

    student = db.relationship('Student', backref=db.backref('results', lazy=True))

    def __repr__(self):
        return f'<StudentResult {self.student_id} - {self.subject} - {self.score}>'
