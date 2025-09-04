from app import db
from datetime import datetime

class ArchiveBatch(db.Model):
    __tablename__ = 'archive_batches'

    id = db.Column(db.Integer, primary_key=True)
    academic_year = db.Column(db.String(32), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    created_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    # quick stats
    total_students = db.Column(db.Integer, default=0, nullable=False)
    total_classes = db.Column(db.Integer, default=0, nullable=False)
    total_revenues = db.Column(db.Integer, default=0, nullable=False)
    total_expenses = db.Column(db.Integer, default=0, nullable=False)

    # optional notes
    notes = db.Column(db.Text, nullable=True)

    snapshots = db.relationship('ArchiveSnapshot', backref='batch', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<ArchiveBatch {self.academic_year} #{self.id}>'


class ArchiveSnapshot(db.Model):
    __tablename__ = 'archive_snapshots'

    id = db.Column(db.Integer, primary_key=True)
    batch_id = db.Column(db.Integer, db.ForeignKey('archive_batches.id', name='fk_archive_snapshots_batch_id'), nullable=False)

    # domain examples: students, classrooms, revenues, expenses, receipts, teachers, workers, student_fees, salary_payments, teacher_bonuses, teacher_advances, graduates
    domain = db.Column(db.String(64), nullable=False)
    item_count = db.Column(db.Integer, default=0, nullable=False)

    # JSON payload as text for portability
    payload_json = db.Column(db.Text, nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f'<ArchiveSnapshot {self.domain} ({self.item_count}) in batch {self.batch_id}>'
