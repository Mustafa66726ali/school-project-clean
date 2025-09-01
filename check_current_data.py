#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models.financial import StudentFee, FinancialSummary
from datetime import datetime, timedelta
from sqlalchemy import func

def check_current_data():
    """فحص البيانات الحالية في النظام"""
    app = create_app()
    with app.app_context():
        print("=== Current Financial Data Check ===")
        
        # 1. إجمالي رسوم الطلاب
        total_student_fees = FinancialSummary.get_total_student_fees()
        print(f"Total Student Fees: {total_student_fees:,.0f} EGP")
        
        # 2. رسوم الطلاب المدفوعة
        paid_student_fees = FinancialSummary.get_paid_student_fees()
        print(f"Paid Student Fees: {paid_student_fees:,.0f} EGP")
        
        # 3. رسوم الطلاب غير المدفوعة
        unpaid_student_fees = FinancialSummary.get_unpaid_student_fees()
        print(f"Unpaid Student Fees: {unpaid_student_fees:,.0f} EGP")
        
        # 4. إجمالي الإيرادات (حسب النظام الحالي)
        total_revenues = FinancialSummary.get_total_revenues()
        print(f"Total Revenues (Current System): {total_revenues:,.0f} EGP")
        
        # 5. بيانات الأسبوع الحالي
        print("\n=== Current Week Student Fees ===")
        today = datetime.now()
        start_of_week = today - timedelta(days=today.weekday())
        
        weekly_total = 0
        for i in range(7):
            day = start_of_week + timedelta(days=i)
            day_fees = db.session.query(func.sum(StudentFee.amount)).filter(
                func.date(StudentFee.payment_date) == day.date(),
                StudentFee.payment_date.isnot(None),
                StudentFee.is_paid == True
            ).scalar() or 0.0
            
            day_name = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'][i]
            print(f"{day_name} ({day.strftime('%Y-%m-%d')}): {day_fees:,.0f} EGP")
            weekly_total += day_fees
        
        print(f"\nTotal This Week: {weekly_total:,.0f} EGP")
        
        # 6. عدد الطلاب والسجلات
        total_records = StudentFee.query.count()
        paid_records = StudentFee.query.filter(StudentFee.is_paid == True).count()
        print(f"\nTotal Fee Records: {total_records}")
        print(f"Paid Records: {paid_records}")

if __name__ == '__main__':
    check_current_data()
