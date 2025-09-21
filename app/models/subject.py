from app import db

from .classroom_subjects import classroom_subjects


class Subject(db.Model):
    __tablename__ = 'subjects'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    # علاقات
    teachers = db.relationship('Teacher', secondary='teacher_subjects', back_populates='subjects', collection_class=set)
    classrooms = db.relationship('Classroom', secondary=classroom_subjects, back_populates='subjects', collection_class=set)
