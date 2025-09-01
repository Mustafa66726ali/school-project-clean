#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مُحدث حالات الامتحانات التلقائي
يقوم بتحديث حالات جميع الامتحانات بناءً على التاريخ والوقت الحالي
"""

from app import create_app, db
from app.models.exam_schedule import ExamSchedule
from datetime import datetime, date
import logging
import threading
import time

# إعداد السجل
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def update_all_exam_statuses():
    """
    تحديث حالات جميع الامتحانات في قاعدة البيانات
    يتم استدعاؤها دورياً أو عند الحاجة
    """
    try:
        # جلب جميع الامتحانات
        exams = ExamSchedule.query.all()
        updated_count = 0
        
        for exam in exams:
            # حساب الحالة الديناميكية الجديدة
            new_status = exam.calculate_dynamic_status()
            
            # تحديث الحالة إذا تغيرت
            if exam.status != new_status:
                old_status = exam.status
                exam.status = new_status
                updated_count += 1
                logger.info(f"تم تحديث حالة امتحان {exam.subject} من '{old_status}' إلى '{new_status}'")
        
        # حفظ التغييرات
        if updated_count > 0:
            db.session.commit()
            logger.info(f"تم تحديث {updated_count} امتحان بنجاح")
        else:
            logger.info("لا توجد امتحانات تحتاج تحديث")
            
        return updated_count
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"خطأ في تحديث حالات الامتحانات: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }

def get_exam_status_summary():
    """
    الحصول على ملخص حالات الامتحانات الحالية
    """
    try:
        # تحديث الحالات أولاً
        update_all_exam_statuses()
        
        # حساب التوزيع الحالي
        from sqlalchemy import func
        status_counts = db.session.query(
            ExamSchedule.status,
            func.count(ExamSchedule.id)
        ).group_by(ExamSchedule.status).all()
        
        summary = {}
        total = 0
        
        for status, count in status_counts:
            summary[status] = count
            total += count
        
        # إضافة الامتحانات القادمة (خلال أسبوع)
        from datetime import timedelta
        next_week = date.today() + timedelta(days=7)
        upcoming_count = ExamSchedule.query.filter(
            ExamSchedule.exam_date <= next_week,
            ExamSchedule.exam_date >= date.today(),
            ExamSchedule.status.in_(['مجدول', 'اليوم'])
        ).count()
        
        return {
            'total_exams': total,
            'status_distribution': summary,
            'upcoming_this_week': upcoming_count,
            'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
    except Exception as e:
        logger.error(f"خطأ في الحصول على ملخص الامتحانات: {str(e)}")
        return {
            'error': str(e)
        }

def update_with_app_context():
    """
    تحديث حالات الامتحانات مع سياق التطبيق
    """
    app = create_app()
    with app.app_context():
        return update_all_exam_statuses()

def get_summary_with_app_context():
    """
    الحصول على ملخص الامتحانات مع سياق التطبيق
    """
    app = create_app()
    with app.app_context():
        return get_exam_status_summary()

def schedule_exam_status_updates():
    """
    جدولة تحديث حالات الامتحانات دورياً
    يمكن استخدام مكتبة APScheduler أو Celery
    """
    import threading
    import time
    
    def update_loop():
        while True:
            try:
                # تحديث كل 5 دقائق
                update_all_exam_statuses()
                time.sleep(300)  # 5 دقائق
            except Exception as e:
                logger.error(f"خطأ في حلقة التحديث: {str(e)}")
                time.sleep(60)  # انتظار دقيقة عند حدوث خطأ
    
    # تشغيل في خيط منفصل
    update_thread = threading.Thread(target=update_loop, daemon=True)
    update_thread.start()
    logger.info("تم بدء خدمة تحديث حالات الامتحانات التلقائية")

if __name__ == '__main__':
    from app import create_app
    
    app = create_app()
    with app.app_context():
        print("تحديث حالات الامتحانات...")
        result = update_all_exam_statuses()
        print(f"النتيجة: {result}")
        
        print("\nملخص الحالات:")
        summary = get_exam_status_summary()
        print(f"الملخص: {summary}")
