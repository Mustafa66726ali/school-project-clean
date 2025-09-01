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
            try:
                response = requests.get('http://127.0.0.1:5000/accounting/', timeout=5)
                print(f"Status Code: {response.status_code}")
                if response.status_code == 500:
                    print("Internal Server Error detected")
                    print("Response content (first 500 chars):")
                    print(response.text[:500])
            except Exception as e:
                print(f"Error: {e}")
            print("No exams found!")
            return
        
        print(f"Exam ID: {exam.id}")
        print(f"Current status: {exam.status}")
        print(f"Dynamic status: {exam.calculate_dynamic_status()}")
        print(f"Date: {exam.exam_date}")
        print(f"Time: {exam.start_time} - {exam.end_time}")
        
        # Test status changes
        statuses = ['مجدول', 'جاري', 'منتهي', 'ملغي']
        
        for status in statuses:
            print(f"\n--- Changing to: {status} ---")
            exam.status = status
            db.session.commit()
            print(f"New status: {exam.status}")
            print(f"Dynamic status: {exam.calculate_dynamic_status()}")
            
            # Wait for user input
            input("Press Enter to continue...")

if __name__ == "__main__":
    test_exam_status()
