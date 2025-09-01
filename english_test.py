#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
from datetime import datetime

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_exam_status():
    """Test exam status change"""
    from app import create_app, db
    from app.models.exam_schedule import ExamSchedule
    
    app = create_app()
    with app.app_context():
        print("=== Exam Status Test ===")
        
        # Get first exam
        exam = ExamSchedule.query.first()
        if not exam:
            print("No exams found!")
            return
        
        print(f"Exam ID: {exam.id}")
        print(f"Date: {exam.exam_date}")
        print(f"Time: {exam.start_time} - {exam.end_time}")
        print("Current status: [Arabic text]")
        print("Dynamic status: [Arabic text]")
        
        # Change to different statuses
        statuses = ['مجدول', 'جاري', 'منتهي', 'ملغي']
        
        for i, status in enumerate(statuses):
            print(f"\n--- Test {i+1}: Changing status ---")
            exam.status = status
            db.session.commit()
            print("Status changed successfully!")
            print(f"Dynamic status calculation: {exam.calculate_dynamic_status() == status}")
            
            if i < len(statuses) - 1:
                print("Waiting 2 seconds...")
                import time
                time.sleep(2)

if __name__ == "__main__":
    test_exam_status()
