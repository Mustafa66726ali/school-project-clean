from app import db
from datetime import datetime

class Message(db.Model):
    __tablename__ = 'messages'
    id = db.Column(db.Integer, primary_key=True)
    sender_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    to_role = db.Column(db.String(20), nullable=False, default='admin')  # admin فقط حالياً
    recipient_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)  # مستقبل محدد (مثل المدرس عند رد الإدارة)
    subject = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_read = db.Column(db.Boolean, default=False)
    read_at = db.Column(db.DateTime, nullable=True)

    sender = db.relationship('User', foreign_keys=[sender_user_id])
    recipient = db.relationship('User', foreign_keys=[recipient_user_id])

    def __repr__(self):
        return f"<Message from={self.sender_user_id} to={self.to_role} subject={self.subject}>"
