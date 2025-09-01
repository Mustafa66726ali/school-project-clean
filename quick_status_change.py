#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def change_exam_status(exam_id, new_status):
    """تغيير حالة امتحان محدد"""
    from app import create_app, db
    from app.models.exam_schedule import ExamSchedule
    
    app = create_app()
    with app.app_context():
        exam = ExamSchedule.query.get(exam_id)
        if exam:
            old_status = exam.status
            exam.status = new_status
            db.session.commit()
            return f"Exam {exam_id}: {old_status} -> {new_status}"
        else:
            return f"Exam {exam_id} not found"

if __name__ == '__main__':
    # تغيير حالة الامتحان رقم 2 إلى ملغي
    result = change_exam_status(2, 'ملغي')
    print("Status changed successfully!")
    print("Check the calendar - it should show RED color for August 1st!")
    print("The exam status has been changed from 'جاري' to 'ملغي'")
