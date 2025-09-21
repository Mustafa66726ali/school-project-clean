from app import db
from datetime import datetime

from .classroom_subjects import classroom_subjects

class Classroom(db.Model):
    __tablename__ = 'classrooms'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    type = db.Column(db.String(20), nullable=False)  # ابتدائي أو متوسط
    grade = db.Column(db.String(20), nullable=False) # الأول ... السادس
    fee = db.Column(db.Integer, nullable=False)
    max_students = db.Column(db.Integer, nullable=False)
    student_count = db.Column(db.Integer, default=0, nullable=False)
    subjects_count = db.Column(db.Integer, default=0, nullable=False)  # عدد المواد المرتبطة بالفصل
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    # العلاقة مع الفرع
    branch_id = db.Column(db.Integer, db.ForeignKey('branch.id'), nullable=True)
    branch = db.relationship('Branch', back_populates='classrooms')
    students = db.relationship('Student', backref='classroom', lazy=True)
    subjects = db.relationship('Subject', secondary=classroom_subjects, back_populates='classrooms', collection_class=set)
