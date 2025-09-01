#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
from datetime import datetime, date, time, timedelta

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def fix_exam_data():
    from app import create_app, db
    from app.models.exam_schedule import ExamSchedule
    from app.models.user import User
    from app.models.subject import Subject
    from app.models.classroom import Classroom
    from app.models.teacher import Teacher
    
    app = create_app()
    with app.app_context():
        print("Fixing exam data...")
        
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
        
        # Clear existing data
        ExamSchedule.query.delete()
        Subject.query.delete()
        Classroom.query.delete()
        Teacher.query.delete()
        db.session.commit()
        print("Old data cleared")
        
        # Create subjects
        subjects_data = [
            {'name': 'الرياضيات'},
            {'name': 'الفيزياء'},
            {'name': 'الكيمياء'},
            {'name': 'الأحياء'},
            {'name': 'اللغة العربية'},
            {'name': 'اللغة الإنجليزية'}
        ]
        
        subjects = []
        for subject_data in subjects_data:
            subject = Subject(**subject_data)
            subjects.append(subject)
            db.session.add(subject)
        
        # Create classrooms
        classrooms_data = [
            {'name': 'الصف الأول أ', 'type': 'دراسي', 'grade': 1, 'fee': 1000, 'max_students': 30},
            {'name': 'الصف الثاني أ', 'type': 'دراسي', 'grade': 2, 'fee': 1100, 'max_students': 30},
            {'name': 'الصف الثالث أ', 'type': 'دراسي', 'grade': 3, 'fee': 1200, 'max_students': 30},
            {'name': 'الصف الأول ب', 'type': 'دراسي', 'grade': 1, 'fee': 1000, 'max_students': 30},
            {'name': 'الصف الثاني ب', 'type': 'دراسي', 'grade': 2, 'fee': 1100, 'max_students': 30},
            {'name': 'الصف الثالث ب', 'type': 'دراسي', 'grade': 3, 'fee': 1200, 'max_students': 30}
        ]
        
        classrooms = []
        for classroom_data in classrooms_data:
            classroom = Classroom(**classroom_data)
            classrooms.append(classroom)
            db.session.add(classroom)
        
        # Create teachers
        teachers_data = [
            {'teacher_number': 'T001', 'full_name': 'أحمد محمد', 'academic_degree': 'بكالوريوس', 'contract_type': 'دائم', 'monthly_salary': 5000},
            {'teacher_number': 'T002', 'full_name': 'فاطمة علي', 'academic_degree': 'ماجستير', 'contract_type': 'دائم', 'monthly_salary': 6000},
            {'teacher_number': 'T003', 'full_name': 'محمد حسن', 'academic_degree': 'بكالوريوس', 'contract_type': 'مؤقت', 'monthly_salary': 4500},
            {'teacher_number': 'T004', 'full_name': 'عائشة أحمد', 'academic_degree': 'دكتوراه', 'contract_type': 'دائم', 'monthly_salary': 7000},
            {'teacher_number': 'T005', 'full_name': 'عمر خالد', 'academic_degree': 'ماجستير', 'contract_type': 'دائم', 'monthly_salary': 5500},
            {'teacher_number': 'T006', 'full_name': 'سارة علي', 'academic_degree': 'بكالوريوس', 'contract_type': 'مؤقت', 'monthly_salary': 4000}
        ]
        
        teachers = []
        for teacher_data in teachers_data:
            teacher = Teacher(**teacher_data)
            teachers.append(teacher)
            db.session.add(teacher)
        
        db.session.commit()
        print("Basic data created")
        
        # Get current date and time
        today = date.today()
        now = datetime.now()
        
        # Create exams with proper relationships
        exams_data = [
            # Finished exam (yesterday)
            {
                'name': 'امتحان الرياضيات النهائي',
                'subject_id': subjects[0].id,
                'classroom_id': classrooms[0].id,
                'teacher_id': teachers[0].id,
                'exam_date': today - timedelta(days=1),
                'start_time': time(9, 0),
                'end_time': time(11, 0),
                'duration_minutes': 120,
                'exam_room': 'قاعة 101',
                'exam_type': 'امتحان نهائي',
                'status': 'مجدول',
                'created_by': admin_user.id
            },
            
            # Current exam (happening now)
            {
                'name': 'امتحان الفيزياء النصفي',
                'subject_id': subjects[1].id,
                'classroom_id': classrooms[1].id,
                'teacher_id': teachers[1].id,
                'exam_date': today,
                'start_time': time(max(0, now.hour - 1), 0),
                'end_time': time(min(23, now.hour + 1), 0),
                'duration_minutes': 120,
                'exam_room': 'قاعة 102',
                'exam_type': 'امتحان نصفي',
                'status': 'مجدول',
                'created_by': admin_user.id
            },
            
            # Today's exam (later today)
            {
                'name': 'امتحان الكيمياء الشهري',
                'subject_id': subjects[2].id,
                'classroom_id': classrooms[2].id,
                'teacher_id': teachers[2].id,
                'exam_date': today,
                'start_time': time(min(22, now.hour + 2), 0),
                'end_time': time(min(23, now.hour + 4), 0),
                'duration_minutes': 120,
                'exam_room': 'قاعة 103',
                'exam_type': 'امتحان شهري',
                'status': 'مجدول',
                'created_by': admin_user.id
            },
            
            # Tomorrow's exam
            {
                'name': 'امتحان الأحياء النهائي',
                'subject_id': subjects[3].id,
                'classroom_id': classrooms[3].id,
                'teacher_id': teachers[3].id,
                'exam_date': today + timedelta(days=1),
                'start_time': time(10, 0),
                'end_time': time(12, 0),
                'duration_minutes': 120,
                'exam_room': 'قاعة 104',
                'exam_type': 'امتحان نهائي',
                'status': 'مجدول',
                'created_by': admin_user.id
            },
            
            # Future exam
            {
                'name': 'امتحان اللغة العربية',
                'subject_id': subjects[4].id,
                'classroom_id': classrooms[4].id,
                'teacher_id': teachers[4].id,
                'exam_date': today + timedelta(days=3),
                'start_time': time(8, 0),
                'end_time': time(10, 0),
                'duration_minutes': 120,
                'exam_room': 'قاعة 105',
                'exam_type': 'امتحان شهري',
                'status': 'مجدول',
                'created_by': admin_user.id
            },
            
            # Cancelled exam
            {
                'name': 'امتحان اللغة الإنجليزية',
                'subject_id': subjects[5].id,
                'classroom_id': classrooms[5].id,
                'teacher_id': teachers[5].id,
                'exam_date': today + timedelta(days=5),
                'start_time': time(14, 0),
                'end_time': time(16, 0),
                'duration_minutes': 120,
                'exam_room': 'قاعة 106',
                'exam_type': 'امتحان شفهي',
                'status': 'ملغي',
                'created_by': admin_user.id
            },
            
            # Another exam for today (to test priority)
            {
                'name': 'امتحان الرياضيات المتقدمة',
                'subject_id': subjects[0].id,
                'classroom_id': classrooms[1].id,
                'teacher_id': teachers[0].id,
                'exam_date': today,
                'start_time': time(15, 0),
                'end_time': time(17, 0),
                'duration_minutes': 120,
                'exam_room': 'قاعة 107',
                'exam_type': 'امتحان إضافي',
                'status': 'مجدول',
                'created_by': admin_user.id
            }
        ]
        
        # Add all exams to database
        for exam_data in exams_data:
            exam = ExamSchedule(**exam_data)
            db.session.add(exam)
        
        db.session.commit()
        print(f"Successfully created {len(exams_data)} exams!")
        
        # Verify data
        total_count = ExamSchedule.query.count()
        print(f"Total exams in database: {total_count}")
        
        # Show dynamic status summary
        print("\nDynamic Status Summary:")
        dynamic_stats = {}
        for exam in ExamSchedule.query.all():
            dynamic_status = exam.calculate_dynamic_status()
            dynamic_stats[dynamic_status] = dynamic_stats.get(dynamic_status, 0) + 1
        
        for status, count in dynamic_stats.items():
            print(f"- {status}: {count}")
        
        return True

if __name__ == '__main__':
    try:
        success = fix_exam_data()
        if success:
            print("\nExam data fixed successfully!")
            print("Visit http://127.0.0.1:5000/exam/calendar to see the calendar")
        else:
            print("Failed to fix exam data")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
