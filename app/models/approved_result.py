from app import db
from datetime import datetime

class ApprovedResult(db.Model):
    __tablename__ = 'approved_results'

    id = db.Column(db.Integer, primary_key=True)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'), nullable=False, unique=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    classroom = db.relationship('Classroom')

    def __repr__(self):
        return f"<ApprovedResult classroom_id={self.classroom_id} at={self.created_at}>"
