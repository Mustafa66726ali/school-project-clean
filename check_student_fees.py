#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models.financial import StudentFee
from datetime import datetime, timedelta
from sqlalchemy import func

def check_student_fees():
    app = create_app()
    with app.app_context():
        print("=== Student Fees Data Check ===")
        
        # عدد السجلات الكلي
        total_fees = StudentFee.query.count()
        print(f"Total student fee records: {total_fees}")
        
        # السجلات التي لها تاريخ دفع
        paid_fees = StudentFee.query.filter(StudentFee.payment_date.isnot(None)).count()
        print(f"Paid records: {paid_fees}")
        
        # إجمالي المبالغ المدفوعة
        total_paid = db.session.query(func.sum(StudentFee.amount_paid)).filter(
            StudentFee.payment_date.isnot(None)
        ).scalar() or 0.0
        print(f"Total paid amount: {total_paid:,.0f} EGP")
        
        # بيانات الأسبوع الحالي
        print("\n=== Current Week Data ===")
        today = datetime.now()
        start_of_week = today - timedelta(days=today.weekday())
        
        for i in range(7):
            day = start_of_week + timedelta(days=i)
            day_fees = db.session.query(func.sum(StudentFee.amount_paid)).filter(
                func.date(StudentFee.payment_date) == day.date(),
                StudentFee.payment_date.isnot(None)
            ).scalar() or 0.0
            
            day_name = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'][i]
            print(f"{day_name} ({day.strftime('%Y-%m-%d')}): {day_fees:,.0f} EGP")
        
        # عينة من البيانات
        print("\n=== Sample Data ===")
        sample_fees = StudentFee.query.filter(StudentFee.payment_date.isnot(None)).limit(5).all()
        for fee in sample_fees:
            print(f"Student: {fee.student.name if fee.student else 'Unknown'}, Amount: {fee.amount_paid:,.0f}, Date: {fee.payment_date}")

if __name__ == '__main__':
    check_student_fees()
