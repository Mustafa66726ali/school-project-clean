#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def change_exam_to_cancelled():
    """تغيير امتحان إلى حالة ملغي لاختبار التحديث الفوري"""
    from app import create_app, db
    from app.models.exam_schedule import ExamSchedule
    
    app = create_app()
    with app.app_context():
        # تغيير امتحان الفيزياء (ID: 2) إلى ملغي
        exam = ExamSchedule.query.get(2)
        if exam:
            exam.status = 'ملغي'
            db.session.commit()
            print("SUCCESS: Exam 2 status changed to 'cancelled'")
            print("CHECK CALENDAR: August 1st should show RED color now!")
            print("URL: http://127.0.0.1:5000/exam/calendar")
        else:
            print("ERROR: Exam 2 not found")

if __name__ == '__main__':
    change_exam_to_cancelled()
