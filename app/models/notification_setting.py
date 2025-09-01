from app import db
from datetime import datetime

class NotificationSetting(db.Model):
    __tablename__ = 'notification_settings'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    type_id = db.Column(db.Integer, db.ForeignKey('notification_types.id', ondelete='CASCADE'), nullable=False)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    email_enabled = db.Column(db.Boolean, nullable=False, default=False)
    sms_enabled = db.Column(db.Boolean, nullable=False, default=False)
    sound_enabled = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Unique constraint
    __table_args__ = (db.UniqueConstraint('user_id', 'type_id', name='unique_user_type_setting'),)

    # Relationships
    user = db.relationship('User', backref='notification_settings')

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'type_id': self.type_id,
            'type': self.type.to_dict() if self.type else None,
            'enabled': self.enabled,
            'email_enabled': self.email_enabled,
            'sms_enabled': self.sms_enabled,
            'sound_enabled': self.sound_enabled,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

    @staticmethod
    def get_user_settings(user_id):
        """Get all notification settings for a user"""
        return NotificationSetting.query.filter_by(user_id=user_id).all()

    @staticmethod
    def get_setting(user_id, type_id):
        """Get specific notification setting for user and type"""
        return NotificationSetting.query.filter_by(user_id=user_id, type_id=type_id).first()

    @staticmethod
    def is_enabled(user_id, type_id):
        """Check if notification type is enabled for user"""
        setting = NotificationSetting.get_setting(user_id, type_id)
        if setting:
            return setting.enabled
        # Default to enabled if no setting exists
        return True

    @staticmethod
    def create_default_settings(user_id):
        """Create default notification settings for a new user"""
        from app.models.notification_type import NotificationType
        
        types = NotificationType.get_active_types()
        settings = []
        
        for notification_type in types:
            # Default settings based on priority
            email_enabled = notification_type.priority == 'high'
            sound_enabled = notification_type.priority in ['high', 'medium']
            
            setting = NotificationSetting(
                user_id=user_id,
                type_id=notification_type.id,
                enabled=True,
                email_enabled=email_enabled,
                sms_enabled=False,  # SMS disabled by default
                sound_enabled=sound_enabled
            )
            settings.append(setting)
            db.session.add(setting)
        
        db.session.commit()
        return settings

    @staticmethod
    def update_setting(user_id, type_id, **kwargs):
        """Update notification setting for user"""
        setting = NotificationSetting.get_setting(user_id, type_id)
        
        if not setting:
            # Create new setting if it doesn't exist
            setting = NotificationSetting(user_id=user_id, type_id=type_id)
            db.session.add(setting)
        
        # Update fields
        for key, value in kwargs.items():
            if hasattr(setting, key):
                setattr(setting, key, value)
        
        setting.updated_at = datetime.utcnow()
        db.session.commit()
        return setting

    def __repr__(self):
        return f'<NotificationSetting {self.user_id}:{self.type_id} enabled={self.enabled}>'
