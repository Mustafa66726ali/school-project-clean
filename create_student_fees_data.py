#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models.financial import StudentFee
from app.models.student import Student
from datetime import datetime, timedelta
import random

def create_student_fees_data():
    app = create_app()
    with app.app_context():
        print("Creating student fees data for current week...")
        
        # الحصول على الطلاب
        students = Student.query.all()
        if not students:
            print("No students found! Please add students first.")
            return
        
        print(f"Found {len(students)} students")
        
        # حذف البيانات القديمة
        StudentFee.query.delete()
        db.session.commit()
        
        # إنشاء بيانات للأسبوع الحالي
        today = datetime.now()
        start_of_week = today - timedelta(days=today.weekday())
        
        total_created = 0
        
        for i in range(7):  # أيام الأسبوع
            day = start_of_week + timedelta(days=i)
            
            # إنشاء 2-5 رسوم عشوائية لكل يوم
            daily_fees = random.randint(2, 5)
            
            for j in range(daily_fees):
                student = random.choice(students)
                
                # مبالغ متنوعة بالآلاف
                amounts = [50000, 75000, 100000, 120000, 150000, 200000, 250000]
                amount = random.choice(amounts)
                
                fee_types = ['رسوم دراسية', 'رسوم كتب', 'رسوم أنشطة', 'رسوم امتحانات']
                fee_type = random.choice(fee_types)
                
                fee = StudentFee(
                    student_id=student.id,
                    amount=amount,
                    fee_type=fee_type,
                    description=f"{fee_type} للطالب {student.name}",
                    is_paid=True,
                    payment_date=day.replace(
                        hour=random.randint(8, 16),
                        minute=random.randint(0, 59)
                    )
                )
                
                db.session.add(fee)
                total_created += 1
        
        db.session.commit()
        print(f"Created {total_created} student fee records for current week")
        
        # عرض ملخص البيانات
        print("\n=== Weekly Summary ===")
        for i in range(7):
            day = start_of_week + timedelta(days=i)
            day_total = db.session.query(db.func.sum(StudentFee.amount)).filter(
                db.func.date(StudentFee.payment_date) == day.date(),
                StudentFee.is_paid == True
            ).scalar() or 0.0
            
            day_name = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'][i]
            print(f"{day_name} ({day.strftime('%Y-%m-%d')}): {day_total:,.0f} EGP")

if __name__ == '__main__':
    create_student_fees_data()
