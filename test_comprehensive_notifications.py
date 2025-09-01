#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
اختبار شامل لنظام الإشعارات المتقدم
يختبر جميع وظائف النظام: الإنشاء، الإرسال، القراءة، والحذف
"""

import sys
import os
import io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Fix Unicode encoding issues
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from app import create_app, db
from app.models.user import User
from app.models.notification import Notification
from app.models.notification_type import NotificationType
from app.models.notification_setting import NotificationSetting
from app.services.notification_service import NotificationService, NotificationTriggers
from datetime import datetime, timedelta
import json

def test_notification_system():
    """اختبار شامل لنظام الإشعارات"""
    app = create_app()
    
    with app.app_context():
        print("=" * 60)
        print("🔔 اختبار نظام الإشعارات الشامل")
        print("=" * 60)
        
        # 1. اختبار إنشاء الإشعارات الأساسية
        print("\n📝 1. اختبار إنشاء الإشعارات...")
        test_basic_notifications()
        
        # 2. اختبار المشغلات التلقائية
        print("\n🚀 2. اختبار المشغلات التلقائية...")
        test_notification_triggers()
        
        # 3. اختبار إعدادات المستخدم
        print("\n⚙️ 3. اختبار إعدادات الإشعارات...")
        test_notification_settings()
        
        # 4. اختبار العمليات المجمعة
        print("\n📊 4. اختبار العمليات المجمعة...")
        test_bulk_operations()
        
        # 5. اختبار الفلترة والبحث
        print("\n🔍 5. اختبار الفلترة والبحث...")
        test_filtering_and_search()
        
        # 6. اختبار الأداء
        print("\n⚡ 6. اختبار الأداء...")
        test_performance()
        
        # 7. إحصائيات النظام
        print("\n📈 7. إحصائيات النظام...")
        show_system_stats()
        
        print("\n" + "=" * 60)
        print("✅ اكتمل اختبار نظام الإشعارات بنجاح!")
        print("=" * 60)

def test_basic_notifications():
    """اختبار إنشاء الإشعارات الأساسية"""
    try:
        # جلب مستخدم إداري للاختبار
        admin_user = User.query.filter_by(role='admin').first()
        if not admin_user:
            print("❌ لم يتم العثور على مستخدم إداري للاختبار")
            return
        
        # إنشاء إشعار عادي
        service = NotificationService()
        notification = service.create_notification(
            type_name='student_added',
            title='اختبار إشعار جديد',
            body='هذا إشعار تجريبي لاختبار النظام',
            recipient_user_id=admin_user.id,
            priority='high',
            url='/admin/students'
        )
        
        if notification:
            print(f"✅ تم إنشاء إشعار جديد: {notification.title}")
            print(f"   - المستلم: {admin_user.username}")
            print(f"   - الأولوية: {notification.priority}")
            print(f"   - الحالة: {'مقروء' if notification.is_read else 'غير مقروء'}")
        else:
            print("❌ فشل في إنشاء الإشعار")
            
    except Exception as e:
        print(f"❌ خطأ في اختبار الإشعارات الأساسية: {str(e)}")

def test_notification_triggers():
    """اختبار المشغلات التلقائية للإشعارات"""
    try:
        admin_user = User.query.filter_by(role='admin').first()
        if not admin_user:
            return
        
        print("   🎯 اختبار مشغل إضافة طالب...")
        NotificationTriggers.student_added("أحمد محمد", admin_user.id)
        
        print("   🎯 اختبار مشغل إضافة معلم...")
        NotificationTriggers.teacher_added("فاطمة أحمد", admin_user.id)
        
        print("   🎯 اختبار مشغل رد المدير...")
        teacher_user = User.query.filter_by(role='teacher').first()
        if teacher_user:
            NotificationTriggers.admin_reply("محمد علي", admin_user.id, teacher_user.id)
        
        print("   🎯 اختبار مشغل تسجيل الحضور...")
        NotificationTriggers.attendance_recorded("الرياضيات", "الصف الأول", admin_user.id)
        
        # عد الإشعارات المنشأة
        recent_notifications = Notification.query.filter(
            Notification.created_at >= datetime.utcnow() - timedelta(minutes=5)
        ).count()
        
        print(f"✅ تم إنشاء {recent_notifications} إشعار من المشغلات التلقائية")
        
    except Exception as e:
        print(f"❌ خطأ في اختبار المشغلات: {str(e)}")

def test_notification_settings():
    """اختبار إعدادات الإشعارات"""
    try:
        admin_user = User.query.filter_by(role='admin').first()
        if not admin_user:
            return
        
        # جلب إعدادات المستخدم
        settings = NotificationSetting.get_user_settings(admin_user.id)
        print(f"   📋 عدد إعدادات الإشعارات: {len(settings)}")
        
        # اختبار تحديث الإعدادات
        if settings:
            setting = settings[0]
            original_enabled = setting.enabled
            
            # تغيير الحالة
            NotificationSetting.update_setting(
                admin_user.id, 
                setting.notification_type_id, 
                not original_enabled
            )
            
            # التحقق من التحديث
            updated_setting = NotificationSetting.query.filter_by(
                user_id=admin_user.id,
                notification_type_id=setting.notification_type_id
            ).first()
            
            if updated_setting and updated_setting.enabled != original_enabled:
                print("✅ تم تحديث إعدادات الإشعارات بنجاح")
                
                # إعادة الحالة الأصلية
                NotificationSetting.update_setting(
                    admin_user.id, 
                    setting.notification_type_id, 
                    original_enabled
                )
            else:
                print("❌ فشل في تحديث إعدادات الإشعارات")
                
    except Exception as e:
        print(f"❌ خطأ في اختبار الإعدادات: {str(e)}")

def test_bulk_operations():
    """اختبار العمليات المجمعة"""
    try:
        admin_user = User.query.filter_by(role='admin').first()
        if not admin_user:
            return
        
        # إنشاء عدة إشعارات للاختبار
        service = NotificationService()
        test_notifications = []
        
        for i in range(5):
            notification = service.create_notification(
                type_name='student_added',
                title=f'إشعار اختبار مجمع {i+1}',
                body=f'هذا إشعار تجريبي رقم {i+1} للاختبار المجمع',
                recipient_user_id=admin_user.id,
                priority='medium'
            )
            if notification:
                test_notifications.append(notification)
        
        print(f"   📦 تم إنشاء {len(test_notifications)} إشعار للاختبار المجمع")
        
        # اختبار تحديد الكل كمقروء
        if test_notifications:
            notification_ids = [n.id for n in test_notifications]
            
            # تحديد كمقروء
            for notification in test_notifications:
                notification.mark_as_read()
            db.session.commit()
            
            # التحقق
            read_count = Notification.query.filter(
                Notification.id.in_(notification_ids),
                Notification.is_read == True
            ).count()
            
            print(f"✅ تم تحديد {read_count} إشعار كمقروء")
            
            # حذف الإشعارات التجريبية
            for notification in test_notifications:
                db.session.delete(notification)
            db.session.commit()
            
            print("✅ تم حذف الإشعارات التجريبية")
            
    except Exception as e:
        print(f"❌ خطأ في اختبار العمليات المجمعة: {str(e)}")

def test_filtering_and_search():
    """اختبار الفلترة والبحث"""
    try:
        admin_user = User.query.filter_by(role='admin').first()
        if not admin_user:
            return
        
        # اختبار فلترة الإشعارات غير المقروءة
        unread_count = Notification.get_unread_count(admin_user.id)
        print(f"   📬 عدد الإشعارات غير المقروءة: {unread_count}")
        
        # اختبار فلترة حسب الأولوية
        high_priority = Notification.query.filter_by(
            recipient_user_id=admin_user.id,
            priority='high'
        ).count()
        
        medium_priority = Notification.query.filter_by(
            recipient_user_id=admin_user.id,
            priority='medium'
        ).count()
        
        low_priority = Notification.query.filter_by(
            recipient_user_id=admin_user.id,
            priority='low'
        ).count()
        
        print(f"   🔴 إشعارات عالية الأولوية: {high_priority}")
        print(f"   🟡 إشعارات متوسطة الأولوية: {medium_priority}")
        print(f"   🟢 إشعارات منخفضة الأولوية: {low_priority}")
        
        # اختبار فلترة حسب التاريخ
        today = datetime.utcnow().date()
        today_notifications = Notification.query.filter(
            Notification.recipient_user_id == admin_user.id,
            db.func.date(Notification.created_at) == today
        ).count()
        
        print(f"   📅 إشعارات اليوم: {today_notifications}")
        
        print("✅ اكتمل اختبار الفلترة والبحث")
        
    except Exception as e:
        print(f"❌ خطأ في اختبار الفلترة: {str(e)}")

def test_performance():
    """اختبار الأداء"""
    try:
        import time
        
        admin_user = User.query.filter_by(role='admin').first()
        if not admin_user:
            return
        
        # اختبار سرعة إنشاء الإشعارات
        start_time = time.time()
        service = NotificationService()
        
        for i in range(10):
            service.create_notification(
                type_name='student_added',
                title=f'اختبار أداء {i+1}',
                body='إشعار لاختبار الأداء',
                recipient_user_id=admin_user.id,
                priority='low'
            )
        
        creation_time = time.time() - start_time
        print(f"   ⚡ وقت إنشاء 10 إشعارات: {creation_time:.3f} ثانية")
        
        # اختبار سرعة الاستعلام
        start_time = time.time()
        notifications = Notification.get_user_notifications(admin_user.id, limit=50)
        query_time = time.time() - start_time
        
        print(f"   ⚡ وقت استعلام 50 إشعار: {query_time:.3f} ثانية")
        print(f"   📊 عدد الإشعارات المسترجعة: {len(notifications)}")
        
        # تنظيف إشعارات الاختبار
        test_notifications = Notification.query.filter(
            Notification.recipient_user_id == admin_user.id,
            Notification.title.like('اختبار أداء%')
        ).all()
        
        for notification in test_notifications:
            db.session.delete(notification)
        db.session.commit()
        
        print("✅ اكتمل اختبار الأداء وتم تنظيف البيانات")
        
    except Exception as e:
        print(f"❌ خطأ في اختبار الأداء: {str(e)}")

def show_system_stats():
    """عرض إحصائيات النظام"""
    try:
        # إحصائيات عامة
        total_notifications = Notification.query.count()
        total_types = NotificationType.query.count()
        total_settings = NotificationSetting.query.count()
        
        print(f"   📊 إجمالي الإشعارات: {total_notifications}")
        print(f"   📋 أنواع الإشعارات: {total_types}")
        print(f"   ⚙️ إعدادات المستخدمين: {total_settings}")
        
        # إحصائيات حسب الأولوية
        high_count = Notification.query.filter_by(priority='high').count()
        medium_count = Notification.query.filter_by(priority='medium').count()
        low_count = Notification.query.filter_by(priority='low').count()
        
        print(f"   🔴 عالية الأولوية: {high_count}")
        print(f"   🟡 متوسطة الأولوية: {medium_count}")
        print(f"   🟢 منخفضة الأولوية: {low_count}")
        
        # إحصائيات حسب الحالة
        read_count = Notification.query.filter_by(is_read=True).count()
        unread_count = Notification.query.filter_by(is_read=False).count()
        
        print(f"   ✅ مقروءة: {read_count}")
        print(f"   📬 غير مقروءة: {unread_count}")
        
        # أحدث الإشعارات
        recent_notifications = Notification.query.order_by(
            Notification.created_at.desc()
        ).limit(5).all()
        
        print(f"\n   📝 آخر 5 إشعارات:")
        for i, notification in enumerate(recent_notifications, 1):
            print(f"      {i}. {notification.title[:50]}...")
            print(f"         الأولوية: {notification.priority} | "
                  f"الحالة: {'مقروء' if notification.is_read else 'غير مقروء'}")
        
        # أنواع الإشعارات الأكثر استخداماً
        print(f"\n   📈 أنواع الإشعارات الأكثر استخداماً:")
        type_stats = db.session.query(
            NotificationType.name,
            db.func.count(Notification.id).label('count')
        ).join(Notification).group_by(NotificationType.name).order_by(
            db.func.count(Notification.id).desc()
        ).limit(5).all()
        
        for i, (type_name, count) in enumerate(type_stats, 1):
            print(f"      {i}. {type_name}: {count} إشعار")
        
        print("✅ تم عرض إحصائيات النظام")
        
    except Exception as e:
        print(f"❌ خطأ في عرض الإحصائيات: {str(e)}")

def cleanup_test_data():
    """تنظيف البيانات التجريبية"""
    try:
        # حذف الإشعارات التجريبية
        test_notifications = Notification.query.filter(
            Notification.title.like('%اختبار%')
        ).all()
        
        for notification in test_notifications:
            db.session.delete(notification)
        
        db.session.commit()
        print(f"🧹 تم حذف {len(test_notifications)} إشعار تجريبي")
        
    except Exception as e:
        print(f"❌ خطأ في تنظيف البيانات: {str(e)}")

if __name__ == '__main__':
    try:
        test_notification_system()
    except KeyboardInterrupt:
        print("\n\n⚠️ تم إيقاف الاختبار بواسطة المستخدم")
    except Exception as e:
        print(f"\n\n❌ خطأ عام في الاختبار: {str(e)}")
    finally:
        print("\n🔚 انتهى اختبار نظام الإشعارات")
