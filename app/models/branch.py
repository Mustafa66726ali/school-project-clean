from app import db
from datetime import datetime

class Branch(db.Model):
    __tablename__ = 'branch'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False, unique=True)
    description = db.Column(db.Text, nullable=True)
    address = db.Column(db.String(255), nullable=True)
    map_location = db.Column(db.String(512), nullable=True)  # رابط خرائط أو إحداثيات
    gender_type = db.Column(db.String(20), nullable=False, default='بنين')  # بنين | بنات
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    # علاقات
    classrooms = db.relationship('Classroom', back_populates='branch', lazy='dynamic')

    def __repr__(self):
        return f"<Branch {self.id} {self.name}>"
