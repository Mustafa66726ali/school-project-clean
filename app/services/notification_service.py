from app import db
from app.models.notification import Notification
from app.models.notification_type import NotificationType
from app.models.notification_setting import NotificationSetting
from app.models.user import User
from app.models.admin_notification import AdminNotification
from datetime import datetime, timedelta
from flask import current_app
import json

class NotificationService:
    """Service for managing notifications throughout the system"""
    
    @staticmethod
    def ensure_type(type_name, name_ar=None, description=None, priority='high', color='#0ea5e9', icon='fas fa-user-plus'):
        """Ensure a NotificationType exists; create if missing.
        Returns the NotificationType or None on failure.
        """
        try:
            nt = NotificationType.get_by_name(type_name)
            if nt:
                return nt
            # Create new type if not exists
            nt = NotificationType(
                name=type_name,
                name_ar=name_ar or type_name,
                description=description or '',
                priority=priority,
                color=color,
                icon=icon,
                is_active=True
            )
            db.session.add(nt)
            db.session.commit()
            return nt
        except Exception as e:
            try:
                db.session.rollback()
            except Exception:
                pass
            current_app.logger.error(f"Error ensuring notification type '{type_name}': {str(e)}")
            return None

    @staticmethod
    def create_notification(type_name, recipient_id, title, body=None, url=None, 
                          sender_id=None, data=None, scheduled_at=None, expires_at=None):
        """
        Create a new notification
        
        Args:
            type_name (str): Name of notification type
            recipient_id (int): User ID of recipient
            title (str): Notification title
            body (str, optional): Notification body text
            url (str, optional): Action URL
            sender_id (int, optional): User ID of sender
            data (dict, optional): Additional data as dictionary
            scheduled_at (datetime, optional): When to send notification
            expires_at (datetime, optional): When notification expires
        
        Returns:
            Notification: Created notification object
        """
        try:
            # Get or create notification type
            notification_type = NotificationType.get_by_name(type_name)
            if not notification_type:
                # Try to auto-create common types
                default_meta = {
                    'online_registration_new': {
                        'name_ar': 'تسجيل أونلاين جديد',
                        'description': 'عند إرسال طلب تسجيل جديد من النموذج العام',
                        'priority': 'high',
                        'color': '#0ea5e9',
                        'icon': 'fas fa-user-plus'
                    }
                }.get(type_name, {})
                notification_type = NotificationService.ensure_type(
                    type_name=type_name,
                    name_ar=default_meta.get('name_ar'),
                    description=default_meta.get('description'),
                    priority=default_meta.get('priority', 'medium'),
                    color=default_meta.get('color', '#3b82f6'),
                    icon=default_meta.get('icon', 'fas fa-bell')
                )
            if not notification_type:
                current_app.logger.error(f"Notification type '{type_name}' not found")
                return None
            
            # Check if user has this notification type enabled
            if not NotificationSetting.is_enabled(recipient_id, notification_type.id):
                current_app.logger.info(f"Notification type '{type_name}' disabled for user {recipient_id}")
                return None
            
            # Create notification
            notification = Notification(
                type_id=notification_type.id,
                recipient_id=recipient_id,
                title=title,
                body=body,
                url=url,
                sender_id=sender_id,
                data=data,
                priority=notification_type.priority,
                scheduled_at=scheduled_at,
                expires_at=expires_at
            )
            
            db.session.add(notification)
            db.session.commit()
            
            current_app.logger.info(f"Notification created: {type_name} -> user {recipient_id}")
            return notification
            
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Error creating notification: {str(e)}")
            return None
    
    @staticmethod
    def notify_admin(type_name, title, body=None, url=None, sender_id=None, data=None):
        """Send notification to all admin users"""
        # Ensure type exists (auto-create if needed)
        NotificationService.ensure_type(type_name)
        admin_users = User.query.filter_by(role='admin').all()
        notifications = []
        
        for admin in admin_users:
            notification = NotificationService.create_notification(
                type_name=type_name,
                recipient_id=admin.id,
                title=title,
                body=body,
                url=url,
                sender_id=sender_id,
                data=data
            )
            if notification:
                notifications.append(notification)
        
        return notifications

    @staticmethod
    def notify_admin_panel(title, body=None, url=None):
        """Create AdminNotification rows for all admins (used by admin bell icon)."""
        try:
            admins = User.query.filter_by(role='admin').all()
            out = []
            for a in admins:
                n = AdminNotification(
                    recipient_user_id=a.id,
                    title=title,
                    body=body,
                    url=url,
                    is_read=False
                )
                db.session.add(n)
                out.append(n)
            db.session.commit()
            return out
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Error creating admin panel notifications: {str(e)}")
            return []
    
    @staticmethod
    def notify_teachers(type_name, title, body=None, url=None, sender_id=None, data=None, teacher_ids=None):
        """Send notification to teachers (all or specific ones)"""
        if teacher_ids:
            teachers = User.query.filter(User.id.in_(teacher_ids), User.role == 'teacher').all()
        else:
            teachers = User.query.filter_by(role='teacher').all()
        
        notifications = []
        
        for teacher in teachers:
            notification = NotificationService.create_notification(
                type_name=type_name,
                recipient_id=teacher.id,
                title=title,
                body=body,
                url=url,
                sender_id=sender_id,
                data=data
            )
            if notification:
                notifications.append(notification)
        
        return notifications
    
    @staticmethod
    def notify_user(user_id, type_name, title, body=None, url=None, sender_id=None, data=None):
        """Send notification to specific user"""
        return NotificationService.create_notification(
            type_name=type_name,
            recipient_id=user_id,
            title=title,
            body=body,
            url=url,
            sender_id=sender_id,
            data=data
        )
    
    @staticmethod
    def schedule_reminder(type_name, recipient_id, title, body=None, url=None, 
                         when=None, sender_id=None, data=None):
        """Schedule a reminder notification"""
        if not when:
            when = datetime.utcnow() + timedelta(hours=1)  # Default: 1 hour from now
        
        expires_at = when + timedelta(days=1)  # Expire 1 day after scheduled time
        
        return NotificationService.create_notification(
            type_name=type_name,
            recipient_id=recipient_id,
            title=title,
            body=body,
            url=url,
            sender_id=sender_id,
            data=data,
            scheduled_at=when,
            expires_at=expires_at
        )
    
    @staticmethod
    def get_user_notifications(user_id, limit=20, unread_only=False):
        """Get notifications for user"""
        return Notification.get_user_notifications(
            user_id=user_id,
            limit=limit,
            include_read=not unread_only,
            include_archived=False
        )
    
    @staticmethod
    def mark_as_read(notification_id, user_id):
        """Mark notification as read (with user verification)"""
        notification = Notification.query.filter_by(
            id=notification_id,
            recipient_id=user_id
        ).first()
        
        if notification:
            notification.mark_as_read()
            return True
        return False
    
    @staticmethod
    def mark_all_read(user_id):
        """Mark all notifications as read for user"""
        return Notification.mark_all_read(user_id)
    
    @staticmethod
    def get_unread_count(user_id):
        """Get count of unread notifications"""
        return Notification.get_unread_count(user_id)
    
    @staticmethod
    def cleanup_expired():
        """Remove expired notifications"""
        return Notification.cleanup_expired()
    
    @staticmethod
    def get_notification_stats(user_id=None):
        """Get notification statistics"""
        if user_id:
            total = Notification.query.filter_by(recipient_id=user_id).count()
            unread = Notification.get_unread_count(user_id)
            high_priority = Notification.query.filter_by(
                recipient_id=user_id, 
                priority='high', 
                is_read=False
            ).count()
        else:
            total = Notification.query.count()
            unread = Notification.query.filter_by(is_read=False).count()
            high_priority = Notification.query.filter_by(
                priority='high', 
                is_read=False
            ).count()
        
        return {
            'total': total,
            'unread': unread,
            'high_priority': high_priority,
            'read': total - unread
        }

# Convenience functions for common notification scenarios
class NotificationTriggers:
    """Common notification triggers for system events"""
    
    @staticmethod
    def student_added(student_name, classroom_name, admin_id=None):
        """Notify when new student is added"""
        return NotificationService.notify_admin(
            type_name='new_student',
            title='طالب جديد تم تسجيله',
            body=f'تم تسجيل الطالب {student_name} في {classroom_name}',
            url='/admin/students',
            sender_id=admin_id,
            data={'student_name': student_name, 'classroom': classroom_name}
        )
    
    @staticmethod
    def teacher_added(teacher_name, admin_id=None):
        """Notify when new teacher is added"""
        return NotificationService.notify_admin(
            type_name='new_teacher',
            title='معلم جديد تم إضافته',
            body=f'تم إضافة المعلم {teacher_name} للنظام',
            url='/teachers/',
            sender_id=admin_id,
            data={'teacher_name': teacher_name}
        )
    
    @staticmethod
    def grades_uploaded(subject_name, classroom_name, teacher_id):
        """Notify when teacher uploads grades"""
        teacher = User.query.get(teacher_id)
        teacher_name = teacher.username if teacher else 'معلم'
        
        return NotificationService.notify_admin(
            type_name='new_grades',
            title='درجات جديدة تم رفعها',
            body=f'قام {teacher_name} برفع درجات {subject_name} للصف {classroom_name}',
            url='/admin/results',
            sender_id=teacher_id,
            data={'subject': subject_name, 'classroom': classroom_name}
        )
    
    @staticmethod
    def attendance_recorded(date, classroom_name, teacher_id):
        """Notify when attendance is recorded"""
        teacher = User.query.get(teacher_id)
        teacher_name = teacher.username if teacher else 'معلم'
        
        return NotificationService.notify_admin(
            type_name='attendance_report',
            title='تم تسجيل الحضور',
            body=f'قام {teacher_name} بتسجيل حضور {classroom_name} لتاريخ {date}',
            url='/admin/attendance',
            sender_id=teacher_id,
            data={'date': date, 'classroom': classroom_name}
        )
    
    @staticmethod
    def admin_replied(teacher_id, admin_id):
        """Notify teacher when admin replies to message"""
        admin = User.query.get(admin_id)
        admin_name = admin.username if admin else 'المدير'
        
        return NotificationService.notify_user(
            user_id=teacher_id,
            type_name='admin_reply',
            title='رد المدير على رسالتك',
            body=f'قام {admin_name} بالرد على رسالتك',
            url='/teacher/messages',
            sender_id=admin_id
        )
    
    @staticmethod
    def schedule_changed(teacher_ids, admin_id=None):
        """Notify teachers when schedule changes"""
        return NotificationService.notify_teachers(
            type_name='schedule_change',
            title='تغيير في الجدول الدراسي',
            body='تم تحديث الجدول الدراسي الخاص بك',
            url='/teacher/classes',
            sender_id=admin_id,
            teacher_ids=teacher_ids
        )
    
    @staticmethod
    def salary_added(teacher_id, amount, admin_id=None):
        """Notify teacher when salary is added"""
        return NotificationService.notify_user(
            user_id=teacher_id,
            type_name='new_salary',
            title='راتب جديد تم إضافته',
            body=f'تم إضافة راتب بمبلغ {amount} جنيه',
            url='/teacher/salaries',
            sender_id=admin_id,
            data={'amount': amount}
        )
    
    @staticmethod
    def bonus_added(teacher_id, amount, reason, admin_id=None):
        """Notify teacher when bonus is added"""
        return NotificationService.notify_user(
            user_id=teacher_id,
            type_name='new_bonus',
            title='مكافأة جديدة تم إضافتها',
            body=f'تم إضافة مكافأة بمبلغ {amount} جنيه - {reason}',
            url='/teacher/bonuses',
            sender_id=admin_id,
            data={'amount': amount, 'reason': reason}
        )
