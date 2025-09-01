#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
import time
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_realtime_calendar_update():
    """اختبار شامل للتحديث الفوري للتقويم"""
    from app import create_app, db
    from app.models.exam_schedule import ExamSchedule
    
    app = create_app()
    with app.app_context():
        print("=== اختبار التحديث الفوري للتقويم ===")
        
        # جلب امتحان للاختبار
        exam = ExamSchedule.query.get(2)
        if not exam:
            print("لم يتم العثور على امتحان رقم 2")
            return
        
        print(f"الامتحان: {exam.name}")
        print(f"الحالة الحالية: {exam.status}")
        print(f"التاريخ: {exam.exam_date}")
        
        # تسلسل الاختبار
        test_statuses = ['ملغي', 'منتهي', 'جاري', 'مجدول']
        
        for i, new_status in enumerate(test_statuses, 1):
            print(f"\n--- الخطوة {i}: تغيير الحالة إلى '{new_status}' ---")
            
            # تغيير الحالة
            old_status = exam.status
            exam.status = new_status
            db.session.commit()
            
            print(f"✅ تم تغيير الحالة من '{old_status}' إلى '{new_status}'")
            
            # التحقق من الحالة الديناميكية
            dynamic_status = exam.calculate_dynamic_status()
            print(f"الحالة الديناميكية: {dynamic_status}")
            
            # إرشادات للمستخدم
            if new_status == 'ملغي':
                print("🔴 تحقق من التقويم - يجب أن يظهر اللون الأحمر!")
            elif new_status == 'منتهي':
                print("🟢 تحقق من التقويم - يجب أن يظهر اللون الأخضر!")
            elif new_status == 'جاري':
                print("🟠 تحقق من التقويم - يجب أن يظهر اللون البرتقالي!")
            elif new_status == 'مجدول':
                print("🔵 تحقق من التقويم - يجب أن يظهر اللون الأزرق!")
            
            # انتظار للمراجعة
            if i < len(test_statuses):
                input("اضغط Enter للمتابعة إلى الخطوة التالية...")
        
        print("\n🎉 انتهى اختبار التحديث الفوري!")
        print("\nملاحظات مهمة:")
        print("1. افتح التقويم في المتصفح: http://127.0.0.1:5000/exam/calendar")
        print("2. اضغط على زر 'تحديث فوري' لرؤية التغييرات")
        print("3. يجب أن يتغير لون يوم 1 أغسطس مع كل تغيير حالة")
        print("4. للتحديث التلقائي، افتح صفحة التعديل وغير الحالة من هناك")

if __name__ == '__main__':
    try:
        test_realtime_calendar_update()
    except Exception as e:
        print(f"خطأ: {e}")
        import traceback
        traceback.print_exc()
