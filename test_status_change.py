#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
from datetime import datetime, date, time, timedelta

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_status_change():
    """اختبار تغيير حالة الامتحان لمشاهدة التحديث الفوري"""
    from app import create_app, db
    from app.models.exam_schedule import ExamSchedule
    
    app = create_app()
    with app.app_context():
        print("Testing exam status changes...")
        
        # جلب امتحان للاختبار
        exam = ExamSchedule.query.first()
        if not exam:
            print("No exams found for testing!")
            return
        
        print(f"Testing exam: {exam.name}")
        print(f"Subject: {exam.subject.name if exam.subject else 'N/A'}")
        print(f"Current date: {exam.exam_date}")
        print(f"Current time: {exam.start_time} - {exam.end_time}")
        print(f"Current status: {exam.status}")
        print(f"Dynamic status: {exam.calculate_dynamic_status()}")
        
        # تغيير حالة الامتحان إلى ملغي
        print("\n1. Changing status to 'ملغي'...")
        exam.status = 'ملغي'
        db.session.commit()
        print(f"New status: {exam.status}")
        print(f"Dynamic status: {exam.calculate_dynamic_status()}")
        
        # انتظار قليل
        print("\nWait 5 seconds and check calendar...")
        import time
        time.sleep(5)
        
        # إعادة تفعيل الامتحان
        print("\n2. Reactivating exam...")
        exam.status = 'مجدول'
        db.session.commit()
        print(f"New status: {exam.status}")
        print(f"Dynamic status: {exam.calculate_dynamic_status()}")
        
        # تغيير وقت الامتحان ليكون جاري الآن
        print("\n3. Making exam current (happening now)...")
        now = datetime.now()
        exam.exam_date = now.date()
        exam.start_time = (now - timedelta(minutes=30)).time()
        exam.end_time = (now + timedelta(minutes=30)).time()
        db.session.commit()
        print(f"New date: {exam.exam_date}")
        print(f"New time: {exam.start_time} - {exam.end_time}")
        print(f"Dynamic status: {exam.calculate_dynamic_status()}")
        
        print("\n✅ Test completed! Check the calendar to see real-time updates.")
        print("The calendar should update automatically every 10 seconds.")
        print("You can also click the 'تحديث' button for instant updates.")

if __name__ == '__main__':
    try:
        test_status_change()
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
