from datetime import datetime, date
from app import db


class SchoolSettings(db.Model):
    __tablename__ = 'school_settings'

    id = db.Column(db.Integer, primary_key=True)

    # Core identity
    school_name = db.Column(db.String(255), nullable=False, default='مدرستي')
    slogan = db.Column(db.String(255), nullable=True)

    # Media (store as path/URL; file upload handling will save path here)
    logo_path = db.Column(db.String(512), nullable=True)
    principal_signature_path = db.Column(db.String(512), nullable=True)

    # Contact
    admin_phone = db.Column(db.String(50), nullable=True)
    admin_email = db.Column(db.String(120), nullable=True)

    # Principal
    principal_name = db.Column(db.String(120), nullable=True)

    # Academic year
    academic_year_start = db.Column(db.Date, nullable=True)
    academic_year_end = db.Column(db.Date, nullable=True)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    @classmethod
    def get_cached(cls, session=None):
        """Return the single settings row (or None). Helper to centralize access.
        Use provided session if any for bulk operations/transactions.
        """
        s = session or db.session
        return s.query(cls).order_by(cls.id.asc()).first()

    @classmethod
    def get_or_create(cls, session=None):
        s = session or db.session
        settings = cls.get_cached(session=s)
        if not settings:
            settings = cls()
            s.add(settings)
            # Don't commit here; leave transaction control to caller in most cases
            s.flush()
        return settings

    def academic_year_display(self) -> str:
        if self.academic_year_start and self.academic_year_end:
            return f"{self.academic_year_start.year}/{self.academic_year_end.year}"
        return "—"
