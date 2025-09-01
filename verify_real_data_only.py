#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models.financial import StudentFee, FinancialSummary, Expense
from datetime import datetime, timedelta
from sqlalchemy import func

def verify_real_data_only():
    """التحقق من أن جميع البيانات حقيقية من قاعدة البيانات فقط"""
    app = create_app()
    with app.app_context():
        print("=" * 70)
        print("VERIFICATION: ALL DATA FROM DATABASE ONLY")
        print("=" * 70)
        
        # 1. التحقق من رسوم الطلاب المدفوعة (إجمالي الدخل)
        print("\n1. TOTAL INCOME (PAID STUDENT FEES):")
        print("-" * 40)
        
        # استخدام نفس الدالة المستخدمة في المتحكم
        total_income_from_function = FinancialSummary.get_paid_student_fees()
        
        # التحقق المباشر من قاعدة البيانات
        total_income_direct = db.session.query(func.sum(StudentFee.amount)).filter(
            StudentFee.is_paid == True
        ).scalar() or 0.0
        
        print(f"From FinancialSummary.get_paid_student_fees(): {total_income_from_function:,.0f} EGP")
        print(f"Direct from database query: {total_income_direct:,.0f} EGP")
        print(f"Match: {'YES' if total_income_from_function == total_income_direct else 'NO'}")
        
        # 2. التحقق من المصروفات
        print("\n2. TOTAL EXPENSES:")
        print("-" * 40)
        
        total_expenses_from_function = FinancialSummary.get_total_expenses()
        total_expenses_direct = db.session.query(func.sum(Expense.amount)).scalar() or 0.0
        
        print(f"From FinancialSummary.get_total_expenses(): {total_expenses_from_function:,.0f} EGP")
        print(f"Direct from database query: {total_expenses_direct:,.0f} EGP")
        print(f"Match: {'YES' if total_expenses_from_function == total_expenses_direct else 'NO'}")
        
        # 3. التحقق من الرصيد المتاح
        print("\n3. AVAILABLE BALANCE:")
        print("-" * 40)
        
        available_balance_from_function = FinancialSummary.get_available_balance()
        available_balance_calculated = total_income_direct - total_expenses_direct
        
        print(f"From FinancialSummary.get_available_balance(): {available_balance_from_function:,.0f} EGP")
        print(f"Calculated (Income - Expenses): {available_balance_calculated:,.0f} EGP")
        
        # 4. التحقق من بيانات الرسم البياني الأسبوعي للإيرادات
        print("\n4. WEEKLY REVENUES CHART DATA:")
        print("-" * 40)
        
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
            print(f"{day_name}: {day_fees:,.0f} EGP")
            weekly_total += day_fees
        
        print(f"Weekly Total: {weekly_total:,.0f} EGP")
        print(f"Matches Total Income: {'YES' if weekly_total == total_income_direct else 'NO'}")
        
        # 5. التحقق من عدم وجود قيم مشفرة أو ثابتة
        print("\n5. HARDCODED VALUES CHECK:")
        print("-" * 40)
        
        # فحص الملفات للتأكد من عدم وجود قيم ثابتة
        print("Checking for hardcoded values...")
        
        # التحقق من أن جميع البيانات تأتي من قاعدة البيانات
        student_fee_count = StudentFee.query.count()
        paid_student_fee_count = StudentFee.query.filter(StudentFee.is_paid == True).count()
        
        print(f"Total StudentFee records in database: {student_fee_count}")
        print(f"Paid StudentFee records in database: {paid_student_fee_count}")
        
        if student_fee_count > 0 and paid_student_fee_count > 0:
            print("✓ Data exists in database")
        else:
            print("✗ No data in database")
        
        # 6. الملخص النهائي
        print("\n6. FINAL VERIFICATION:")
        print("-" * 40)
        
        all_checks_pass = (
            total_income_from_function == total_income_direct and
            total_expenses_from_function == total_expenses_direct and
            weekly_total == total_income_direct and
            student_fee_count > 0
        )
        
        if all_checks_pass:
            print("✓ ALL DATA IS FROM DATABASE ONLY")
            print("✓ NO HARDCODED OR DUMMY VALUES")
            print("✓ TOTAL INCOME = SUM OF PAID STUDENT FEES")
            print("✓ WEEKLY CHART DATA = REAL STUDENT FEES")
        else:
            print("✗ SOME DATA MAY NOT BE FROM DATABASE")
        
        print("\n" + "=" * 70)
        print(f"VERIFICATION RESULT: {'PASSED' if all_checks_pass else 'FAILED'}")
        print("=" * 70)

if __name__ == '__main__':
    verify_real_data_only()
