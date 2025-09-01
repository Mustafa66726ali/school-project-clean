#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
نظام إشعارات الامتحانات
يقوم بإرسال إشعارات للامتحانات القادمة والجارية
"""

from app import create_app, db
from app.models.exam_schedule import ExamSchedule
from datetime import datetime, date, timedelta
import logging

# إعداد السجل
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ExamNotificationService:
    """خدمة إشعارات الامتحانات"""
    
    def __init__(self):
        self.notifications = []
    
    def get_today_exams(self):
        """الحصول على امتحانات اليوم"""
        today = date.today()
        return ExamSchedule.query.filter(
            ExamSchedule.exam_date == today,
            ExamSchedule.status != 'ملغي'
        ).all()
    
    def get_upcoming_exams(self, days_ahead=7):
        """الحصول على الامتحانات القادمة خلال عدد معين من الأيام"""
        today = date.today()
        end_date = today + timedelta(days=days_ahead)
        
        return ExamSchedule.query.filter(
            ExamSchedule.exam_date > today,
            ExamSchedule.exam_date <= end_date,
            ExamSchedule.status != 'ملغي'
        ).order_by(ExamSchedule.exam_date, ExamSchedule.start_time).all()
    
    def get_ongoing_exams(self):
        """الحصول على الامتحانات الجارية حالياً"""
        return ExamSchedule.query.filter(
            ExamSchedule.status == 'جاري'
        ).all()
    
    def generate_notifications(self):
        """توليد الإشعارات للامتحانات"""
        self.notifications = []
        
        # إشعارات الامتحانات الجارية
        ongoing = self.get_ongoing_exams()
        for exam in ongoing:
            self.notifications.append({
                'type': 'ongoing',
                'priority': 'high',
                'title': f'امتحان {exam.subject} جاري الآن',
                'message': f'امتحان {exam.subject} للصف {exam.classroom} جاري حالياً في {exam.exam_room}',
                'exam_id': exam.id,
                'time': datetime.now(),
                'icon': '🔴'
            })
        
        # إشعارات امتحانات اليوم
        today_exams = self.get_today_exams()
        for exam in today_exams:
            if exam.calculate_dynamic_status() == 'اليوم':
                time_until = self._get_time_until_exam(exam)
                self.notifications.append({
                    'type': 'today',
                    'priority': 'high',
                    'title': f'امتحان {exam.subject} اليوم',
                    'message': f'امتحان {exam.subject} للصف {exam.classroom} في {exam.start_time} - {time_until}',
                    'exam_id': exam.id,
                    'time': datetime.now(),
                    'icon': '🟣'
                })
        
        # إشعارات الامتحانات القادمة
        upcoming = self.get_upcoming_exams(3)  # القادمة خلال 3 أيام
        for exam in upcoming:
            days_until = (exam.exam_date - date.today()).days
            self.notifications.append({
                'type': 'upcoming',
                'priority': 'medium',
                'title': f'امتحان {exam.subject} قادم',
                'message': f'امتحان {exam.subject} للصف {exam.classroom} بعد {days_until} أيام ({exam.exam_date})',
                'exam_id': exam.id,
                'time': datetime.now(),
                'icon': '🔵'
            })
        
        return self.notifications
    
    def _get_time_until_exam(self, exam):
        """حساب الوقت المتبقي حتى بداية الامتحان"""
        now = datetime.now()
        exam_datetime = datetime.combine(exam.exam_date, exam.start_time)
        
        if exam_datetime > now:
            diff = exam_datetime - now
            hours = diff.seconds // 3600
            minutes = (diff.seconds % 3600) // 60
            
            if hours > 0:
                return f"يبدأ خلال {hours} ساعة و {minutes} دقيقة"
            else:
                return f"يبدأ خلال {minutes} دقيقة"
        else:
            return "بدأ بالفعل"
    
    def get_notification_summary(self):
        """الحصول على ملخص الإشعارات"""
        if not self.notifications:
            self.generate_notifications()
        
        summary = {
            'total': len(self.notifications),
            'ongoing': len([n for n in self.notifications if n['type'] == 'ongoing']),
            'today': len([n for n in self.notifications if n['type'] == 'today']),
            'upcoming': len([n for n in self.notifications if n['type'] == 'upcoming']),
            'high_priority': len([n for n in self.notifications if n['priority'] == 'high']),
            'notifications': self.notifications
        }
        
        return summary
    
    def format_notifications_for_display(self):
        """تنسيق الإشعارات للعرض"""
        if not self.notifications:
            self.generate_notifications()
        
        formatted = []
        for notification in self.notifications:
            formatted.append(
                f"{notification['icon']} {notification['title']}\n"
                f"   {notification['message']}\n"
            )
        
        return formatted

def get_notifications_with_app_context():
    """الحصول على الإشعارات مع سياق التطبيق"""
    app = create_app()
    with app.app_context():
        service = ExamNotificationService()
        return service.get_notification_summary()

def print_notifications():
    """طباعة الإشعارات الحالية"""
    try:
        summary = get_notifications_with_app_context()
        
        print("=" * 50)
        print("📢 إشعارات الامتحانات")
        print("=" * 50)
        
        if summary['total'] == 0:
            print("✅ لا توجد إشعارات حالياً")
            return
        
        print(f"📊 إجمالي الإشعارات: {summary['total']}")
        print(f"🔴 جارية: {summary['ongoing']}")
        print(f"🟣 اليوم: {summary['today']}")
        print(f"🔵 قادمة: {summary['upcoming']}")
        print(f"⚠️  عالية الأولوية: {summary['high_priority']}")
        print()
        
        print("📋 تفاصيل الإشعارات:")
        print("-" * 30)
        
        for notification in summary['notifications']:
            print(f"{notification['icon']} {notification['title']}")
            print(f"   {notification['message']}")
            print()
        
        print("=" * 50)
        
    except Exception as e:
        logger.error(f"خطأ في عرض الإشعارات: {str(e)}")

if __name__ == "__main__":
    print_notifications()
