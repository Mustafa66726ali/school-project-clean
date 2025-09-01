#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مدير نظام الامتحانات الشامل
أداة موحدة لإدارة جميع عمليات نظام الامتحانات
"""

import sys
import os
import argparse
from datetime import datetime, date

# إعداد الترميز لحل مشاكل العربية
try:
    sys.stdout.reconfigure(encoding='utf-8')
except AttributeError:
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer)

# إضافة مسار المشروع إلى sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.utils.exam_status_updater import update_with_app_context, get_summary_with_app_context
from app.utils.exam_notifications import get_notifications_with_app_context
from app.utils.calendar_export import export_calendar_with_app_context

class ExamSystemManager:
    """مدير نظام الامتحانات"""
    
    def __init__(self):
        self.commands = {
            'update': self.update_statuses,
            'status': self.show_status,
            'notifications': self.show_notifications,
            'export': self.export_calendar,
            'dashboard': self.show_dashboard,
            'help': self.show_help
        }
    
    def run(self, command, **kwargs):
        """تشغيل الأمر المحدد"""
        if command in self.commands:
            return self.commands[command](**kwargs)
        else:
            print(f"❌ أمر غير معروف: {command}")
            self.show_help()
            return False
    
    def update_statuses(self, **kwargs):
        """تحديث حالات الامتحانات"""
        print("🔄 جاري تحديث حالات الامتحانات...")
        
        try:
            updated_count = update_with_app_context()
            
            if updated_count > 0:
                print(f"✅ تم تحديث {updated_count} امتحان بنجاح")
            else:
                print("ℹ️  لا توجد امتحانات تحتاج تحديث")
            
            return True
            
        except Exception as e:
            print(f"❌ خطأ في التحديث: {str(e)}")
            return False
    
    def show_status(self, **kwargs):
        """عرض حالة النظام"""
        print("📊 حالة نظام الامتحانات")
        print("=" * 40)
        
        try:
            summary = get_summary_with_app_context()
            
            if 'error' in summary:
                print(f"❌ خطأ: {summary['error']}")
                return False
            
            print(f"📚 إجمالي الامتحانات: {summary.get('total_exams', 0)}")
            print(f"📅 امتحانات هذا الأسبوع: {summary.get('upcoming_this_week', 0)}")
            print(f"🕐 آخر تحديث: {summary.get('last_updated', 'غير محدد')}")
            
            print("\n📈 توزيع الحالات:")
            status_dist = summary.get('status_distribution', {})
            for status, count in status_dist.items():
                print(f"   {status}: {count}")
            
            return True
            
        except Exception as e:
            print(f"❌ خطأ في عرض الحالة: {str(e)}")
            return False
    
    def show_notifications(self, **kwargs):
        """عرض الإشعارات"""
        print("📢 إشعارات الامتحانات")
        print("=" * 40)
        
        try:
            notifications = get_notifications_with_app_context()
            
            if notifications['total'] == 0:
                print("✅ لا توجد إشعارات حالياً")
                return True
            
            print(f"📊 إجمالي الإشعارات: {notifications['total']}")
            print(f"🔴 جارية: {notifications['ongoing']}")
            print(f"🟣 اليوم: {notifications['today']}")
            print(f"🔵 قادمة: {notifications['upcoming']}")
            print(f"⚠️  عالية الأولوية: {notifications['high_priority']}")
            
            print("\n📋 تفاصيل الإشعارات:")
            print("-" * 30)
            
            for notification in notifications['notifications']:
                print(f"{notification['icon']} {notification['title']}")
                print(f"   {notification['message']}")
                print()
            
            return True
            
        except Exception as e:
            print(f"❌ خطأ في عرض الإشعارات: {str(e)}")
            return False
    
    def export_calendar(self, format_type='json', filename=None, **kwargs):
        """تصدير التقويم"""
        print(f"📤 تصدير التقويم بصيغة {format_type.upper()}...")
        
        try:
            content = export_calendar_with_app_context(format_type, filename)
            
            if filename:
                print(f"✅ تم حفظ التصدير في: {filename}")
            else:
                print("✅ تم إنشاء التصدير بنجاح")
                print(f"📏 حجم المحتوى: {len(content)} حرف")
            
            return True
            
        except Exception as e:
            print(f"❌ خطأ في التصدير: {str(e)}")
            return False
    
    def show_dashboard(self, **kwargs):
        """عرض لوحة التحكم الشاملة"""
        print("🎛️  لوحة تحكم نظام الامتحانات")
        print("=" * 50)
        print(f"📅 التاريخ والوقت: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 50)
        
        # تحديث الحالات أولاً
        print("\n🔄 تحديث الحالات...")
        self.update_statuses()
        
        # عرض الحالة العامة
        print("\n" + "=" * 50)
        self.show_status()
        
        # عرض الإشعارات
        print("\n" + "=" * 50)
        self.show_notifications()
        
        print("\n" + "=" * 50)
        print("✅ انتهت لوحة التحكم")
        
        return True
    
    def show_help(self, **kwargs):
        """عرض المساعدة"""
        print("🔧 مدير نظام الامتحانات")
        print("=" * 30)
        print("الأوامر المتاحة:")
        print()
        print("📝 الأوامر الأساسية:")
        print("  update        - تحديث حالات الامتحانات")
        print("  status        - عرض حالة النظام")
        print("  notifications - عرض الإشعارات")
        print("  dashboard     - لوحة التحكم الشاملة")
        print()
        print("📤 أوامر التصدير:")
        print("  export --format json    - تصدير بصيغة JSON")
        print("  export --format csv     - تصدير بصيغة CSV")
        print("  export --format ical    - تصدير بصيغة iCal")
        print()
        print("💡 أمثلة:")
        print("  python exam_manager.py update")
        print("  python exam_manager.py dashboard")
        print("  python exam_manager.py export --format json --filename my_calendar.json")
        print()
        print("❓ للمساعدة:")
        print("  python exam_manager.py help")
        
        return True

def main():
    """الدالة الرئيسية"""
    parser = argparse.ArgumentParser(
        description='مدير نظام الامتحانات الشامل',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument('command', 
                       choices=['update', 'status', 'notifications', 'export', 'dashboard', 'help'],
                       help='الأمر المراد تنفيذه')
    
    parser.add_argument('--format', 
                       choices=['json', 'csv', 'ical'],
                       default='json',
                       help='صيغة التصدير (للأمر export)')
    
    parser.add_argument('--filename',
                       help='اسم ملف التصدير')
    
    args = parser.parse_args()
    
    # إنشاء مدير النظام
    manager = ExamSystemManager()
    
    # تشغيل الأمر
    success = manager.run(
        args.command,
        format_type=args.format,
        filename=args.filename
    )
    
    # إنهاء البرنامج
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
