#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
إضافة بيانات امتحانات تجريبية لاختبار التقويم
"""

from app import create_app, db
from app.models.exam_schedule import ExamSchedule
from app.models.subject import Subject
from app.models.classroom import Classroom
from app.models.teacher import Teacher
from datetime import date, time

def add_test_exam_data():
    app = create_app()
    with app.app_context():
        # الحصول على البيانات الموجودة
        subjects = Subject.query.all()
        classrooms = Classroom.query.all()
        teachers = Teacher.query.all()
        
        if not subjects or not classrooms or not teachers:
            print("Not enough data in database")
            return
        
        # إضافة امتحانات تجريبية للشهر الحالي
        test_exams = [
            {
                'name': 'امتحان الرياضيات الأول',
                'subject_id': subjects[0].id if subjects else None,
                'classroom_id': classrooms[0].id if classrooms else None,
                'teacher_id': teachers[0].id if teachers else None,
                'exam_date': date(2025, 8, 5),
                'start_time': time(9, 0),
                'end_time': time(11, 0),
                'exam_room': 'قاعة 101',
                'exam_type': 'اختبار',
                'status': 'مجدول',
                'syllabus': 'الوحدة الأولى والثانية',
                'allowed_materials': 'آلة حاسبة',
                'duration_minutes': 120,
                'created_by': teachers[0].id if teachers else 1
            },
            {
                'name': 'امتحان العلوم التجريبي',
                'subject_id': subjects[1].id if len(subjects) > 1 else subjects[0].id,
                'classroom_id': classrooms[0].id if classrooms else None,
                'teacher_id': teachers[0].id if teachers else None,
                'exam_date': date(2025, 8, 10),
                'start_time': time(10, 0),
                'end_time': time(12, 0),
                'exam_room': 'مختبر العلوم',
                'exam_type': 'تجريبي',
                'status': 'مجدول',
                'syllabus': 'الفصل الثالث',
                'allowed_materials': 'لا شيء',
                'duration_minutes': 120,
                'created_by': teachers[0].id if teachers else 1
            },
            {
                'name': 'امتحان اللغة العربية',
                'subject_id': subjects[2].id if len(subjects) > 2 else subjects[0].id,
                'classroom_id': classrooms[1].id if len(classrooms) > 1 else classrooms[0].id,
                'teacher_id': teachers[1].id if len(teachers) > 1 else teachers[0].id,
                'exam_date': date(2025, 8, 15),
                'start_time': time(8, 30),
                'end_time': time(10, 30),
                'exam_room': 'قاعة 203',
                'exam_type': 'امتحان الفترة الأولى',
                'status': 'جاري',
                'syllabus': 'النصوص الأدبية',
                'allowed_materials': 'قاموس',
                'duration_minutes': 120,
                'created_by': teachers[1].id if len(teachers) > 1 else teachers[0].id if teachers else 1
            }
        ]
        
        # حذف الامتحانات الموجودة (للاختبار فقط)
        ExamSchedule.query.delete()
        
        # إضافة الامتحانات الجديدة
        for exam_data in test_exams:
            exam = ExamSchedule(**exam_data)
            db.session.add(exam)
        
        db.session.commit()
        print(f"Added {len(test_exams)} test exams successfully")
        
        # Show added exams
        exams = ExamSchedule.query.all()
        for exam in exams:
            print(f"- {exam.subject.name if exam.subject else 'No subject'}: {exam.exam_date} ({exam.status})")

if __name__ == '__main__':
    try:
        add_test_exam_data()
    except Exception as e:
        print(f"Error: {e}")
