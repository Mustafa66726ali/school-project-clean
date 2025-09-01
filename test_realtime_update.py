#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
from datetime import datetime, timedelta

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_realtime_update():
    """اختبار التحديث الفوري للتقويم"""
    from app import create_app, db
    from app.models.exam_schedule import ExamSchedule
    
    app = create_app()
    with app.app_context():
        print("Testing real-time calendar updates...")
        
        # جلب امتحان للاختبار
        exam = ExamSchedule.query.first()
        if not exam:
            print("No exams found!")
            return
        
        print(f"Testing with exam: {exam.name}")
        print(f"Current status: {exam.status}")
        
        # تغيير الحالة إلى ملغي
        print("\n1. Changing status to 'ملغي'...")
        exam.status = 'ملغي'
        db.session.commit()
        print("Status changed to 'ملغي'")
        print("✅ Check calendar - should show RED color immediately!")
        
        # انتظار
        input("\nPress Enter to change to 'جاري'...")
        
        # تغيير إلى جاري
        print("\n2. Changing status to 'جاري'...")
        exam.status = 'جاري'
        db.session.commit()
        print("Status changed to 'جاري'")
        print("✅ Check calendar - should show ORANGE color immediately!")
        
        # انتظار
        input("\nPress Enter to change to 'مجدول'...")
        
        # إعادة إلى مجدول
        print("\n3. Changing status to 'مجدول'...")
        exam.status = 'مجدول'
        db.session.commit()
        print("Status changed to 'مجدول'")
        print("✅ Check calendar - should show BLUE color immediately!")
        
        print("\n🎉 Real-time update test completed!")
        print("\nInstructions:")
        print("1. Open calendar in browser: http://127.0.0.1:5000/exam/calendar")
        print("2. Open edit page in another tab: http://127.0.0.1:5000/exam/edit/1")
        print("3. Change status in edit page")
        print("4. Calendar should update immediately without refresh!")

if __name__ == '__main__':
    try:
        test_realtime_update()
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
