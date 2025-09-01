#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
سكريبت لإنشاء بيانات امتحانات تجريبية لاختبار النظام الديناميكي
"""

import os
import sys
from datetime import datetime, date, time, timedelta

# إضافة مسار المشروع
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models.exam_schedule import ExamSchedule
from app.models.subject import Subject
from app.models.classroom import Classroom
from app.models.teacher import Teacher
from app.models.user import User

def create_test_data():
    """إنشاء بيانات امتحانات تجريبية"""
    
    app = create_app()
    with app.app_context():
        print("انشاء بيانات امتحانات تجريبية...")
        
        # التأكد من وجود مستخدم admin
        admin_user = User.query.filter_by(username='admin').first()
        if not admin_user:
            admin_user = User(
                username='admin',
                email='admin@school.com',
                full_name='مدير النظام',
                role='admin'
            )
            admin_user.set_password('admin123')
            db.session.add(admin_user)
            db.session.commit()
            print("تم انشاء مستخدم admin")
        
        # إنشاء مواد تجريبية
        subjects_data = [
            {'name': 'الرياضيات', 'code': 'MATH'},
            {'name': 'الفيزياء', 'code': 'PHYS'},
            {'name': 'الكيمياء', 'code': 'CHEM'},
            {'name': 'الأحياء', 'code': 'BIO'},
            {'name': 'اللغة العربية', 'code': 'ARAB'},
            {'name': 'اللغة الإنجليزية', 'code': 'ENG'},
        ]
        
        for subject_data in subjects_data:
            if not Subject.query.filter_by(code=subject_data['code']).first():
                subject = Subject(**subject_data)
                db.session.add(subject)
        
        # إنشاء فصول تجريبية
        classrooms_data = [
            {'name': 'الصف الأول أ', 'code': '1A'},
            {'name': 'الصف الأول ب', 'code': '1B'},
            {'name': 'الصف الثاني أ', 'code': '2A'},
            {'name': 'الصف الثاني ب', 'code': '2B'},
            {'name': 'الصف الثالث أ', 'code': '3A'},
        ]
        
        for classroom_data in classrooms_data:
            if not Classroom.query.filter_by(code=classroom_data['code']).first():
                classroom = Classroom(**classroom_data)
                db.session.add(classroom)
        
        # إنشاء مدرسين تجريبيين
        teachers_data = [
            {'name': 'أحمد محمد', 'email': 'ahmed@school.com', 'phone': '01234567890'},
            {'name': 'فاطمة علي', 'email': 'fatima@school.com', 'phone': '01234567891'},
            {'name': 'محمد حسن', 'email': 'mohamed@school.com', 'phone': '01234567892'},
            {'name': 'عائشة أحمد', 'email': 'aisha@school.com', 'phone': '01234567893'},
            {'name': 'عمر خالد', 'email': 'omar@school.com', 'phone': '01234567894'},
        ]
        
        for teacher_data in teachers_data:
            if not Teacher.query.filter_by(email=teacher_data['email']).first():
                teacher = Teacher(**teacher_data)
                db.session.add(teacher)
        
        db.session.commit()
        print("تم انشاء المواد والفصول والمدرسين")
        
        # حذف الامتحانات القديمة
        ExamSchedule.query.delete()
        db.session.commit()
        
        # إنشاء امتحانات تجريبية بحالات مختلفة
        today = date.today()
        now = datetime.now()
        
        # الحصول على البيانات المرجعية
        subjects = Subject.query.all()
        classrooms = Classroom.query.all()
        teachers = Teacher.query.all()
        
        if not subjects or not classrooms or not teachers:
            print("لا توجد بيانات مرجعية كافية")
            return
        
        # امتحانات بحالات مختلفة
        exams_data = [
            # امتحان منتهي (أمس)
            {
                'name': 'امتحان الرياضيات - الفصل الأول',
                'subject': subjects[0].name,
                'classroom': classrooms[0].name,
                'teacher': teachers[0].name,
                'exam_date': today - timedelta(days=1),
                'start_time': time(9, 0),
                'end_time': time(11, 0),
                'exam_room': 'قاعة 101',
                'exam_type': 'امتحان نهائي',
                'status': 'مجدول',
                'created_by': admin_user.id
            },
            
            # امتحان جاري (الآن)
            {
                'name': 'امتحان الفيزياء - الفصل الثاني',
                'subject': subjects[1].name,
                'classroom': classrooms[1].name,
                'teacher': teachers[1].name,
                'exam_date': today,
                'start_time': time(now.hour - 1, 0) if now.hour > 0 else time(0, 0),
                'end_time': time(now.hour + 1, 0) if now.hour < 23 else time(23, 59),
                'exam_room': 'قاعة 102',
                'exam_type': 'امتحان نصفي',
                'status': 'مجدول',
                'created_by': admin_user.id
            },
            
            # امتحان اليوم (لاحقاً)
            {
                'name': 'امتحان الكيمياء - الفصل الأول',
                'subject': subjects[2].name,
                'classroom': classrooms[2].name,
                'teacher': teachers[2].name,
                'exam_date': today,
                'start_time': time(now.hour + 2, 0) if now.hour < 22 else time(23, 0),
                'end_time': time(now.hour + 4, 0) if now.hour < 20 else time(23, 59),
                'exam_room': 'قاعة 103',
                'exam_type': 'امتحان شهري',
                'status': 'مجدول',
                'created_by': admin_user.id
            },
            
            # امتحان مجدول (غداً)
            {
                'name': 'امتحان الأحياء - الفصل الثاني',
                'subject': subjects[3].name,
                'classroom': classrooms[3].name,
                'teacher': teachers[3].name,
                'exam_date': today + timedelta(days=1),
                'start_time': time(10, 0),
                'end_time': time(12, 0),
                'exam_room': 'قاعة 104',
                'exam_type': 'امتحان نهائي',
                'status': 'مجدول',
                'created_by': admin_user.id
            },
            
            # امتحان مجدول (بعد غد)
            {
                'name': 'امتحان اللغة العربية - الفصل الأول',
                'subject': subjects[4].name,
                'classroom': classrooms[4].name,
                'teacher': teachers[4].name,
                'exam_date': today + timedelta(days=2),
                'start_time': time(8, 0),
                'end_time': time(10, 0),
                'exam_room': 'قاعة 105',
                'exam_type': 'امتحان شهري',
                'status': 'مجدول',
                'created_by': admin_user.id
            },
            
            # امتحان ملغي
            {
                'name': 'امتحان اللغة الإنجليزية - الفصل الثاني',
                'subject': subjects[5].name,
                'classroom': classrooms[0].name,
                'teacher': teachers[0].name,
                'exam_date': today + timedelta(days=3),
                'start_time': time(14, 0),
                'end_time': time(16, 0),
                'exam_room': 'قاعة 106',
                'exam_type': 'امتحان نصفي',
                'status': 'ملغي',
                'created_by': admin_user.id
            },
            
            # امتحانات إضافية لنفس اليوم (لاختبار الأولوية)
            {
                'name': 'امتحان الرياضيات المتقدمة',
                'subject': subjects[0].name,
                'classroom': classrooms[1].name,
                'teacher': teachers[1].name,
                'exam_date': today,
                'start_time': time(15, 0),
                'end_time': time(17, 0),
                'exam_room': 'قاعة 107',
                'exam_type': 'امتحان إضافي',
                'status': 'مجدول',
                'created_by': admin_user.id
            }
        ]
        
        # إضافة الامتحانات
        for exam_data in exams_data:
            exam = ExamSchedule(**exam_data)
            db.session.add(exam)
        
        db.session.commit()
        print(f"تم انشاء {len(exams_data)} امتحان تجريبي")
        
        # عرض ملخص الامتحانات
        print("\nملخص الامتحانات المنشأة:")
        exams = ExamSchedule.query.all()
        for exam in exams:
            dynamic_status = exam.calculate_dynamic_status()
            print(f"  • {exam.subject} - {exam.exam_date} - الحالة الديناميكية: {dynamic_status}")
        
        print(f"\nتم انشاء {len(exams)} امتحان بنجاح!")
        print("يمكنك الآن زيارة /exam/calendar لرؤية التقويم الديناميكي")

if __name__ == '__main__':
    create_test_data()
