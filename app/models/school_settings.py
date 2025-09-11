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
    # WhatsApp number for public contact (digits only preferred, e.g., 2499xxxxxxx)
    admin_whatsapp = db.Column(db.String(50), nullable=True)
    # WhatsApp Business bot number (messages to this number are handled by the webhook)
    admin_whatsapp_bot = db.Column(db.String(50), nullable=True)

    # Banking info for online payments/transfers
    bank_account_number = db.Column(db.String(120), nullable=True)
    bank_name = db.Column(db.String(120), nullable=True)
    bank_account_holder = db.Column(db.String(120), nullable=True)
    bank_qr_path = db.Column(db.String(512), nullable=True)  # QR code image path under static/uploads

    # Principal
    principal_name = db.Column(db.String(120), nullable=True)

    # Academic year
    academic_year_start = db.Column(db.Date, nullable=True)
    academic_year_end = db.Column(db.Date, nullable=True)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Payroll settings
    payroll_cycle_days = db.Column(db.Integer, nullable=True)  # عدد الأيام بين كل دورة صرف (مثلاً 30)
    payroll_last_distributed_at = db.Column(db.DateTime, nullable=True)  # آخر مرة تم فيها توزيع المرتبات جماعياً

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
