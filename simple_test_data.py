#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
from datetime import datetime, date, time, timedelta

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models.exam_schedule import ExamSchedule
from app.models.subject import Subject
from app.models.classroom import Classroom
from app.models.teacher import Teacher
from app.models.user import User

def create_test_data():
    app = create_app()
    with app.app_context():
        print("Creating test data...")
        
        # Create admin user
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
        
        # Create subjects
        subjects_data = [
            {'name': 'الرياضيات'},
            {'name': 'الفيزياء'},
            {'name': 'الكيمياء'},
            {'name': 'الأحياء'},
            {'name': 'اللغة العربية'},
            {'name': 'اللغة الإنجليزية'},
        ]
        
        for subject_data in subjects_data:
            if not Subject.query.filter_by(name=subject_data['name']).first():
                subject = Subject(**subject_data)
                db.session.add(subject)
        
        # Create classrooms
        classrooms_data = [
            {'name': 'الصف الأول أ', 'type': 'ابتدائي', 'grade': 'الأول', 'fee': 1000, 'max_students': 30},
            {'name': 'الصف الأول ب', 'type': 'ابتدائي', 'grade': 'الأول', 'fee': 1000, 'max_students': 30},
            {'name': 'الصف الثاني أ', 'type': 'ابتدائي', 'grade': 'الثاني', 'fee': 1100, 'max_students': 30},
            {'name': 'الصف الثاني ب', 'type': 'ابتدائي', 'grade': 'الثاني', 'fee': 1100, 'max_students': 30},
            {'name': 'الصف الثالث أ', 'type': 'ابتدائي', 'grade': 'الثالث', 'fee': 1200, 'max_students': 30},
        ]
        
        for classroom_data in classrooms_data:
            if not Classroom.query.filter_by(name=classroom_data['name']).first():
                classroom = Classroom(**classroom_data)
                db.session.add(classroom)
        
        # Create teachers
        teachers_data = [
            {
                'teacher_number': 'T001',
                'full_name': 'أحمد محمد',
                'academic_degree': 'بكالوريوس',
                'contract_type': 'عام',
                'monthly_salary': 5000,
                'email': 'ahmed@school.com',
                'phone': '01234567890'
            },
            {
                'teacher_number': 'T002',
                'full_name': 'فاطمة علي',
                'academic_degree': 'ماجستير',
                'contract_type': 'عامين',
                'monthly_salary': 6000,
                'email': 'fatima@school.com',
                'phone': '01234567891'
            },
            {
                'teacher_number': 'T003',
                'full_name': 'محمد حسن',
                'academic_degree': 'بكالوريوس',
                'contract_type': 'مفتوح',
                'monthly_salary': 5500,
                'email': 'mohamed@school.com',
                'phone': '01234567892'
            },
            {
                'teacher_number': 'T004',
                'full_name': 'عائشة أحمد',
                'academic_degree': 'بكالوريوس',
                'contract_type': 'عام',
                'monthly_salary': 5000,
                'email': 'aisha@school.com',
                'phone': '01234567893'
            },
            {
                'teacher_number': 'T005',
                'full_name': 'عمر خالد',
                'academic_degree': 'دكتوراه',
                'contract_type': 'ثلاثة أعوام',
                'monthly_salary': 7000,
                'email': 'omar@school.com',
                'phone': '01234567894'
            },
        ]
        
        for teacher_data in teachers_data:
            if not Teacher.query.filter_by(email=teacher_data['email']).first():
                teacher = Teacher(**teacher_data)
                db.session.add(teacher)
        
        db.session.commit()
        print("Basic data created")
        
        # Delete old data
        ExamSchedule.query.delete()
        Teacher.query.delete()
        Classroom.query.delete()
        Subject.query.delete()
        db.session.commit()
        print("Old data deleted")
        
        # Recreate basic data
        for subject_data in subjects_data:
            subject = Subject(**subject_data)
            db.session.add(subject)
        
        for classroom_data in classrooms_data:
            classroom = Classroom(**classroom_data)
            db.session.add(classroom)
        
        for teacher_data in teachers_data:
            teacher = Teacher(**teacher_data)
            db.session.add(teacher)
        
        db.session.commit()
        print("New basic data created")
        
        # Create test exams
        today = date.today()
        now = datetime.now()
        
        subjects = Subject.query.all()
        classrooms = Classroom.query.all()
        teachers = Teacher.query.all()
        
        if not subjects or not classrooms or not teachers:
            print("Not enough reference data")
            return
        
        # Create exams with different statuses
        exams_data = [
            # Finished exam (yesterday)
            {
                'name': 'امتحان الرياضيات - الفصل الأول',
                'subject': subjects[0].name,
                'classroom': classrooms[0].name,
                'teacher': teachers[0].full_name,
                'exam_date': today - timedelta(days=1),
                'start_time': time(9, 0),
                'end_time': time(11, 0),
                'exam_room': 'قاعة 101',
                'exam_type': 'امتحان نهائي',
                'status': 'مجدول',
                'created_by': admin_user.id
            },
            
            # Current exam (now)
            {
                'name': 'امتحان الفيزياء - الفصل الثاني',
                'subject': subjects[1].name,
                'classroom': classrooms[1].name,
                'teacher': teachers[1].full_name,
                'exam_date': today,
                'start_time': time(max(0, now.hour - 1), 0),
                'end_time': time(min(23, now.hour + 1), 0),
                'exam_room': 'قاعة 102',
                'exam_type': 'امتحان نصفي',
                'status': 'مجدول',
                'created_by': admin_user.id
            },
            
            # Today exam (later)
            {
                'name': 'امتحان الكيمياء - الفصل الأول',
                'subject': subjects[2].name,
                'classroom': classrooms[2].name,
                'teacher': teachers[2].full_name,
                'exam_date': today,
                'start_time': time(min(22, now.hour + 2), 0),
                'end_time': time(min(23, now.hour + 4), 0),
                'exam_room': 'قاعة 103',
                'exam_type': 'امتحان شهري',
                'status': 'مجدول',
                'created_by': admin_user.id
            },
            
            # Scheduled exam (tomorrow)
            {
                'name': 'امتحان الأحياء - الفصل الثاني',
                'subject': subjects[3].name,
                'classroom': classrooms[3].name,
                'teacher': teachers[3].full_name,
                'exam_date': today + timedelta(days=1),
                'start_time': time(10, 0),
                'end_time': time(12, 0),
                'exam_room': 'قاعة 104',
                'exam_type': 'امتحان نهائي',
                'status': 'مجدول',
                'created_by': admin_user.id
            },
            
            # Scheduled exam (day after tomorrow)
            {
                'name': 'امتحان اللغة العربية - الفصل الأول',
                'subject': subjects[4].name,
                'classroom': classrooms[4].name,
                'teacher': teachers[4].full_name,
                'exam_date': today + timedelta(days=2),
                'start_time': time(8, 0),
                'end_time': time(10, 0),
                'exam_room': 'قاعة 105',
                'exam_type': 'امتحان شهري',
                'status': 'مجدول',
                'created_by': admin_user.id
            },
            
            # Cancelled exam
            {
                'name': 'امتحان اللغة الإنجليزية - الفصل الثاني',
                'subject': subjects[5].name,
                'classroom': classrooms[0].name,
                'teacher': teachers[0].full_name,
                'exam_date': today + timedelta(days=3),
                'start_time': time(14, 0),
                'end_time': time(16, 0),
                'exam_room': 'قاعة 106',
                'exam_type': 'امتحان نصفي',
                'status': 'ملغي',
                'created_by': admin_user.id
            },
            
            # Additional exam for same day (to test priority)
            {
                'name': 'امتحان الرياضيات المتقدمة',
                'subject': subjects[0].name,
                'classroom': classrooms[1].name,
                'teacher': teachers[1].full_name,
                'exam_date': today,
                'start_time': time(15, 0),
                'end_time': time(17, 0),
                'exam_room': 'قاعة 107',
                'exam_type': 'امتحان إضافي',
                'status': 'مجدول',
                'created_by': admin_user.id
            }
        ]
        
        # Add exams
        for exam_data in exams_data:
            exam = ExamSchedule(**exam_data)
            db.session.add(exam)
        
        db.session.commit()
        print(f"Created {len(exams_data)} test exams")
        
        # Show exam summary
        print("\nExam summary:")
        exams = ExamSchedule.query.all()
        for exam in exams:
            dynamic_status = exam.calculate_dynamic_status()
            print(f"  - {exam.subject} - {exam.exam_date} - Dynamic Status: {dynamic_status}")
        
        print(f"\nSuccessfully created {len(exams)} exams!")
        print("You can now visit /exam/calendar to see the dynamic calendar")

if __name__ == '__main__':
    create_test_data()
