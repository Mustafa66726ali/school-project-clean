#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
from datetime import datetime, date, time, timedelta

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def create_working_exams():
    from app import create_app, db
    from app.models.exam_schedule import ExamSchedule
    from app.models.user import User
    
    app = create_app()
    with app.app_context():
        print("Creating working exam data...")
        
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
        print("Old exams cleared")
        
        # Get current date and time
        today = date.today()
        now = datetime.now()
        
        # Create exams for testing
        exams = []
        
        # 1. Finished exam (yesterday)
        exam1 = ExamSchedule(
            name='امتحان الرياضيات النهائي',
            subject='الرياضيات',
            classroom='الصف الأول أ',
            teacher='أحمد محمد',
            exam_date=today - timedelta(days=1),
            start_time=time(9, 0),
            end_time=time(11, 0),
            exam_room='قاعة 101',
            exam_type='امتحان نهائي',
            status='مجدول',
            created_by=admin_user.id
        )
        exams.append(exam1)
        
        # 2. Current exam (happening now)
        exam2 = ExamSchedule(
            name='امتحان الفيزياء النصفي',
            subject='الفيزياء',
            classroom='الصف الثاني أ',
            teacher='فاطمة علي',
            exam_date=today,
            start_time=time(max(0, now.hour - 1), 0),
            end_time=time(min(23, now.hour + 1), 0),
            exam_room='قاعة 102',
            exam_type='امتحان نصفي',
            status='مجدول',
            created_by=admin_user.id
        )
        exams.append(exam2)
        
        # 3. Today's exam (later today)
        exam3 = ExamSchedule(
            name='امتحان الكيمياء الشهري',
            subject='الكيمياء',
            classroom='الصف الثالث أ',
            teacher='محمد حسن',
            exam_date=today,
            start_time=time(min(22, now.hour + 2), 0),
            end_time=time(min(23, now.hour + 4), 0),
            exam_room='قاعة 103',
            exam_type='امتحان شهري',
            status='مجدول',
            created_by=admin_user.id
        )
        exams.append(exam3)
        
        # 4. Tomorrow's exam
        exam4 = ExamSchedule(
            name='امتحان الأحياء النهائي',
            subject='الأحياء',
            classroom='الصف الأول ب',
            teacher='عائشة أحمد',
            exam_date=today + timedelta(days=1),
            start_time=time(10, 0),
            end_time=time(12, 0),
            exam_room='قاعة 104',
            exam_type='امتحان نهائي',
            status='مجدول',
            created_by=admin_user.id
        )
        exams.append(exam4)
        
        # 5. Future exam
        exam5 = ExamSchedule(
            name='امتحان اللغة العربية',
            subject='اللغة العربية',
            classroom='الصف الثاني ب',
            teacher='عمر خالد',
            exam_date=today + timedelta(days=3),
            start_time=time(8, 0),
            end_time=time(10, 0),
            exam_room='قاعة 105',
            exam_type='امتحان شهري',
            status='مجدول',
            created_by=admin_user.id
        )
        exams.append(exam5)
        
        # 6. Cancelled exam
        exam6 = ExamSchedule(
            name='امتحان اللغة الإنجليزية',
            subject='اللغة الإنجليزية',
            classroom='الصف الثالث ب',
            teacher='سارة علي',
            exam_date=today + timedelta(days=5),
            start_time=time(14, 0),
            end_time=time(16, 0),
            exam_room='قاعة 106',
            exam_type='امتحان شفهي',
            status='ملغي',
            created_by=admin_user.id
        )
        exams.append(exam6)
        
        # 7. Another exam for today (to test priority)
        exam7 = ExamSchedule(
            name='امتحان الرياضيات المتقدمة',
            subject='الرياضيات',
            classroom='الصف الثاني أ',
            teacher='أحمد محمد',
            exam_date=today,
            start_time=time(15, 0),
            end_time=time(17, 0),
            exam_room='قاعة 107',
            exam_type='امتحان إضافي',
            status='مجدول',
            created_by=admin_user.id
        )
        exams.append(exam7)
        
        # Add all exams to database
        for exam in exams:
            db.session.add(exam)
        
        db.session.commit()
        print(f"Successfully created {len(exams)} exams!")
        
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
        success = create_working_exams()
        if success:
            print("\n✅ Exam data created successfully!")
            print("🌐 Visit http://127.0.0.1:5000/exam/calendar to see the calendar")
        else:
            print("❌ Failed to create exam data")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
