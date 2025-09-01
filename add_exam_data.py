#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
from datetime import datetime, date, time, timedelta

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def add_exam_data():
    try:
        from app import create_app, db
        from app.models.exam_schedule import ExamSchedule
        from app.models.user import User
        
        app = create_app()
        with app.app_context():
            print("Adding exam data...")
            
            # Get or create admin user
            admin_user = User.query.filter_by(username='admin').first()
            if not admin_user:
                admin_user = User(
                    username='admin',
                    email='admin@school.com',
                    full_name='Admin User',
                    role='admin'
                )
                admin_user.set_password('admin123')
                db.session.add(admin_user)
                db.session.commit()
                print("Admin user created")
            
            # Clear existing exams
            ExamSchedule.query.delete()
            db.session.commit()
            print("Old exams deleted")
            
            # Current date and time
            today = date.today()
            now = datetime.now()
            
            # Create test exams with different statuses
            exams_data = [
                # Finished exam (yesterday)
                {
                    'name': 'Math Final Exam',
                    'subject': 'Mathematics',
                    'classroom': 'Class 1A',
                    'teacher': 'Ahmed Mohamed',
                    'exam_date': today - timedelta(days=1),
                    'start_time': time(9, 0),
                    'end_time': time(11, 0),
                    'exam_room': 'Room 101',
                    'exam_type': 'Final',
                    'status': 'مجدول',
                    'created_by': admin_user.id
                },
                
                # Current exam (now)
                {
                    'name': 'Physics Midterm',
                    'subject': 'Physics',
                    'classroom': 'Class 2A',
                    'teacher': 'Fatima Ali',
                    'exam_date': today,
                    'start_time': time(max(0, now.hour - 1), 0),
                    'end_time': time(min(23, now.hour + 1), 0),
                    'exam_room': 'Room 102',
                    'exam_type': 'Midterm',
                    'status': 'مجدول',
                    'created_by': admin_user.id
                },
                
                # Today exam (later)
                {
                    'name': 'Chemistry Quiz',
                    'subject': 'Chemistry',
                    'classroom': 'Class 3A',
                    'teacher': 'Mohamed Hassan',
                    'exam_date': today,
                    'start_time': time(min(22, now.hour + 2), 0),
                    'end_time': time(min(23, now.hour + 4), 0),
                    'exam_room': 'Room 103',
                    'exam_type': 'Quiz',
                    'status': 'مجدول',
                    'created_by': admin_user.id
                },
                
                # Tomorrow exam
                {
                    'name': 'Biology Test',
                    'subject': 'Biology',
                    'classroom': 'Class 1B',
                    'teacher': 'Aisha Ahmed',
                    'exam_date': today + timedelta(days=1),
                    'start_time': time(10, 0),
                    'end_time': time(12, 0),
                    'exam_room': 'Room 104',
                    'exam_type': 'Test',
                    'status': 'مجدول',
                    'created_by': admin_user.id
                },
                
                # Future exam
                {
                    'name': 'Arabic Literature',
                    'subject': 'Arabic',
                    'classroom': 'Class 2B',
                    'teacher': 'Omar Khaled',
                    'exam_date': today + timedelta(days=3),
                    'start_time': time(8, 0),
                    'end_time': time(10, 0),
                    'exam_room': 'Room 105',
                    'exam_type': 'Final',
                    'status': 'مجدول',
                    'created_by': admin_user.id
                },
                
                # Cancelled exam
                {
                    'name': 'English Speaking Test',
                    'subject': 'English',
                    'classroom': 'Class 3B',
                    'teacher': 'Sara Ali',
                    'exam_date': today + timedelta(days=5),
                    'start_time': time(14, 0),
                    'end_time': time(16, 0),
                    'exam_room': 'Room 106',
                    'exam_type': 'Oral',
                    'status': 'ملغي',
                    'created_by': admin_user.id
                }
            ]
            
            # Add exams to database
            for exam_data in exams_data:
                exam = ExamSchedule(**exam_data)
                db.session.add(exam)
            
            db.session.commit()
            print(f"Successfully added {len(exams_data)} exams!")
            
            # Show summary
            total_exams = ExamSchedule.query.count()
            print(f"Total exams in database: {total_exams}")
            
            # Show dynamic status summary
            print("\nDynamic Status Summary:")
            dynamic_stats = {}
            for exam in ExamSchedule.query.all():
                dynamic_status = exam.calculate_dynamic_status()
                dynamic_stats[dynamic_status] = dynamic_stats.get(dynamic_status, 0) + 1
            
            for status, count in dynamic_stats.items():
                print(f"- {status}: {count}")
            
            return True
            
    except Exception as e:
        print(f"Error: {e}")
        return False

if __name__ == '__main__':
    success = add_exam_data()
    if success:
        print("\nExam data added successfully!")
        print("You can now visit /exam/calendar to see the dynamic calendar")
    else:
        print("Failed to add exam data")
