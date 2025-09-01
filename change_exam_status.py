#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
from datetime import datetime, timedelta

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def change_exam_status():
    from app import create_app, db
    from app.models.exam_schedule import ExamSchedule
    
    app = create_app()
    with app.app_context():
        # جلب أول امتحان
        exam = ExamSchedule.query.first()
        if not exam:
            print("No exams found!")
            return
        
        print("Changing exam to be happening now...")
        
        # تغيير الامتحان ليكون جاري الآن
        now = datetime.now()
        exam.exam_date = now.date()
        exam.start_time = (now - timedelta(minutes=15)).time()
        exam.end_time = (now + timedelta(minutes=45)).time()
        exam.status = 'مجدول'  # سيتم حساب الحالة الديناميكية تلقائياً
        
        db.session.commit()
        
        print("Exam updated successfully!")
        print("Check the calendar - it should show the exam as 'جاري' (ongoing)")
        print("The calendar updates every 10 seconds automatically")

if __name__ == '__main__':
    try:
        change_exam_status()
    except Exception as e:
        print(f"Error: {e}")
