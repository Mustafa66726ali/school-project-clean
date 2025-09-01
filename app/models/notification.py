from app import db
from datetime import datetime
from sqlalchemy.dialects.postgresql import JSON

class Notification(db.Model):
    __tablename__ = 'notifications'

    id = db.Column(db.Integer, primary_key=True)
    type_id = db.Column(db.Integer, db.ForeignKey('notification_types.id', ondelete='CASCADE'), nullable=False, index=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    recipient_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text)
    url = db.Column(db.String(300))  # action URL
    data = db.Column(JSON)  # additional data as JSON
    priority = db.Column(db.String(20), nullable=False, default='medium', index=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    is_archived = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    read_at = db.Column(db.DateTime)
    scheduled_at = db.Column(db.DateTime)  # for scheduled notifications
    expires_at = db.Column(db.DateTime)  # when notification expires

    # Relationships
    sender = db.relationship('User', foreign_keys=[sender_id], backref='sent_notifications')
    recipient = db.relationship('User', foreign_keys=[recipient_id], backref='received_notifications')

    def to_dict(self):
        return {
            'id': self.id,
            'type_id': self.type_id,
            'type': self.type.to_dict() if self.type else None,
            'sender_id': self.sender_id,
            'sender_name': self.sender.username if self.sender else 'النظام',
            'recipient_id': self.recipient_id,
            'title': self.title,
            'body': self.body,
            'url': self.url,
            'data': self.data,
            'priority': self.priority,
            'is_read': self.is_read,
            'is_archived': self.is_archived,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'read_at': self.read_at.isoformat() if self.read_at else None,
            'scheduled_at': self.scheduled_at.isoformat() if self.scheduled_at else None,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None
        }

    def mark_as_read(self):
        """Mark notification as read"""
        if not self.is_read:
            self.is_read = True
            self.read_at = datetime.utcnow()
            db.session.commit()

    def archive(self):
        """Archive notification"""
        self.is_archived = True
        db.session.commit()

    @staticmethod
    def get_unread_count(user_id):
        """Get count of unread notifications for user"""
        return Notification.query.filter_by(
            recipient_id=user_id,
            is_read=False,
            is_archived=False
        ).count()

    @staticmethod
    def get_user_notifications(user_id, limit=20, include_read=True, include_archived=False):
        """Get notifications for a specific user"""
        query = Notification.query.filter_by(recipient_id=user_id)
        
        if not include_read:
            query = query.filter_by(is_read=False)
        
        if not include_archived:
            query = query.filter_by(is_archived=False)
        
        return query.order_by(Notification.created_at.desc()).limit(limit).all()

    @staticmethod
    def get_by_priority(user_id, priority):
        """Get notifications by priority for user"""
        return Notification.query.filter_by(
            recipient_id=user_id,
            priority=priority,
            is_archived=False
        ).order_by(Notification.created_at.desc()).all()

    @staticmethod
    def mark_all_read(user_id):
        """Mark all notifications as read for user"""
        notifications = Notification.query.filter_by(
            recipient_id=user_id,
            is_read=False
        ).all()
        
        for notification in notifications:
            notification.is_read = True
            notification.read_at = datetime.utcnow()
        
        db.session.commit()
        return len(notifications)

    @staticmethod
    def cleanup_expired():
        """Remove expired notifications"""
        expired = Notification.query.filter(
            Notification.expires_at < datetime.utcnow()
        ).all()
        
        for notification in expired:
            db.session.delete(notification)
        
        db.session.commit()
        return len(expired)

    def is_expired(self):
        """Check if notification is expired"""
        if self.expires_at:
            return datetime.utcnow() > self.expires_at
        return False

    def __repr__(self):
        return f'<Notification {self.id}: {self.title} -> {self.recipient.username if self.recipient else "Unknown"}>'
