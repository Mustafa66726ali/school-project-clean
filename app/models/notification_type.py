from app import db
from datetime import datetime

class NotificationType(db.Model):
    __tablename__ = 'notification_types'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, index=True)
    name_ar = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    priority = db.Column(db.String(20), nullable=False, default='medium', index=True)  # high, medium, low
    color = db.Column(db.String(7), nullable=False, default='#007bff')  # hex color
    icon = db.Column(db.String(50), nullable=False, default='fas fa-bell')
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    # Relationships
    notifications = db.relationship('Notification', backref='type', lazy='dynamic', cascade='all, delete-orphan')
    settings = db.relationship('NotificationSetting', backref='type', lazy='dynamic', cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'name_ar': self.name_ar,
            'description': self.description,
            'priority': self.priority,
            'color': self.color,
            'icon': self.icon,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

    @staticmethod
    def get_by_name(name):
        """Get notification type by name"""
        return NotificationType.query.filter_by(name=name, is_active=True).first()

    @staticmethod
    def get_active_types():
        """Get all active notification types"""
        return NotificationType.query.filter_by(is_active=True).all()

    @staticmethod
    def get_by_priority(priority):
        """Get notification types by priority"""
        return NotificationType.query.filter_by(priority=priority, is_active=True).all()

    def __repr__(self):
        return f'<NotificationType {self.name}: {self.name_ar}>'
