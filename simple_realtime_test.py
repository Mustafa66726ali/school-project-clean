#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
import time
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_realtime_update():
    """Simple real-time update test"""
    from app import create_app, db
    from app.models.exam_schedule import ExamSchedule
    
    app = create_app()
    with app.app_context():
        print("=== Real-time Calendar Update Test ===")
        
        # Get exam for testing
        exam = ExamSchedule.query.get(2)
        if not exam:
            print("Exam 2 not found")
            return
        
        print(f"Exam: {exam.id}")
        print(f"Current status: {exam.status}")
        print(f"Date: {exam.exam_date}")
        
        # Test sequence
        test_statuses = ['cancelled', 'finished', 'ongoing', 'scheduled']
        
        for i, new_status in enumerate(test_statuses, 1):
            print(f"\n--- Step {i}: Changing status to '{new_status}' ---")
            
            # Change status
            old_status = exam.status
            exam.status = new_status
            db.session.commit()
            
            print(f"Status changed from '{old_status}' to '{new_status}'")
            
            # Check dynamic status
            dynamic_status = exam.calculate_dynamic_status()
            print(f"Dynamic status: {dynamic_status}")
            
            # User instructions
            if new_status == 'cancelled':
                print("Check calendar - should show RED color!")
            elif new_status == 'finished':
                print("Check calendar - should show GREEN color!")
            elif new_status == 'ongoing':
                print("Check calendar - should show ORANGE color!")
            elif new_status == 'scheduled':
                print("Check calendar - should show BLUE color!")
            
            # Wait for review
            if i < len(test_statuses):
                input("Press Enter to continue to next step...")
        
        print("\nTest completed!")
        print("\nImportant notes:")
        print("1. Open calendar: http://127.0.0.1:5000/exam/calendar")
        print("2. Click 'Update' button to see changes")
        print("3. August 1st color should change with each status change")

if __name__ == '__main__':
    try:
        test_realtime_update()
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
