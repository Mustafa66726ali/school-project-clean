#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models.financial import StudentFee, Expense
from datetime import datetime, timedelta
import random

def create_large_amounts_test_data():
    """إنشاء بيانات اختبار بمبالغ كبيرة تصل إلى الملايين"""
    app = create_app()
    with app.app_context():
        print("=== Creating Large Amounts Test Data ===")
        
        # حذف البيانات القديمة
        print("Clearing existing data...")
        StudentFee.query.delete()
        Expense.query.delete()
        db.session.commit()
        
        # إنشاء رسوم طلاب بمبالغ كبيرة
        print("Creating large student fees...")
        
        today = datetime.now()
        start_of_week = today - timedelta(days=today.weekday())
        
        # رسوم طلاب كبيرة موزعة على أيام الأسبوع
        large_fees_data = [
            # الاثنين - مبالغ كبيرة
            {'amount': 2500000, 'count': 5},  # 2.5 مليون × 5 = 12.5 مليون
            {'amount': 1800000, 'count': 3},  # 1.8 مليون × 3 = 5.4 مليون
            
            # الثلاثاء - مبالغ متوسطة إلى كبيرة
            {'amount': 3200000, 'count': 4},  # 3.2 مليون × 4 = 12.8 مليون
            {'amount': 950000, 'count': 8},   # 950 ألف × 8 = 7.6 مليون
            
            # الأربعاء - مبالغ متنوعة
            {'amount': 5000000, 'count': 2},  # 5 مليون × 2 = 10 مليون
            {'amount': 750000, 'count': 6},   # 750 ألف × 6 = 4.5 مليون
            
            # الخميس - مبالغ كبيرة جداً
            {'amount': 8000000, 'count': 2},  # 8 مليون × 2 = 16 مليون
            {'amount': 1200000, 'count': 5},  # 1.2 مليون × 5 = 6 مليون
            
            # الجمعة - أكبر المبالغ
            {'amount': 12000000, 'count': 1}, # 12 مليون × 1 = 12 مليون
            {'amount': 4500000, 'count': 3},  # 4.5 مليون × 3 = 13.5 مليون
            
            # السبت - مبالغ متوسطة
            {'amount': 2200000, 'count': 4},  # 2.2 مليون × 4 = 8.8 مليون
            {'amount': 850000, 'count': 7},   # 850 ألف × 7 = 5.95 مليون
            
            # الأحد - مبالغ كبيرة
            {'amount': 6500000, 'count': 2},  # 6.5 مليون × 2 = 13 مليون
            {'amount': 1500000, 'count': 4},  # 1.5 مليون × 4 = 6 مليون
        ]
        
        student_id = 1
        total_income = 0
        
        for day_offset in range(7):
            day = start_of_week + timedelta(days=day_offset)
            day_total = 0
            
            # إنشاء رسوم لهذا اليوم
            fees_for_day = large_fees_data[day_offset * 2:(day_offset + 1) * 2]
            
            for fee_data in fees_for_day:
                for i in range(fee_data['count']):
                    # إضافة تنويع عشوائي صغير للمبلغ
                    variation = random.randint(-50000, 50000)
                    amount = fee_data['amount'] + variation
                    
                    student_fee = StudentFee(
                        student_id=student_id,
                        amount=amount,
                        is_paid=True,
                        payment_date=day + timedelta(hours=random.randint(8, 17))
                    )
                    db.session.add(student_fee)
                    day_total += amount
                    student_id += 1
            
            day_name = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'][day_offset]
            print(f"{day_name}: {day_total:,.0f} EGP ({day_total/1000000:.1f} million)")
            total_income += day_total
        
        # إنشاء مصروفات كبيرة
        print("\nCreating large expenses...")
        
        large_expenses_data = [
            # مصروفات كبيرة موزعة على الأسبوع
            {'name': 'توسعة المدرسة - المرحلة الأولى', 'amount': 8500000, 'day': 0},
            {'name': 'شراء معدات تكنولوجيا حديثة', 'amount': 3200000, 'day': 1},
            {'name': 'تجديد المختبرات العلمية', 'amount': 4800000, 'day': 2},
            {'name': 'بناء ملاعب رياضية جديدة', 'amount': 6200000, 'day': 3},
            {'name': 'تطوير نظام الأمان والمراقبة', 'amount': 2800000, 'day': 4},
            {'name': 'شراء حافلات مدرسية جديدة', 'amount': 5500000, 'day': 5},
            {'name': 'تجديد المكتبة والقاعات', 'amount': 3900000, 'day': 6},
        ]
        
        total_expenses = 0
        
        for expense_data in large_expenses_data:
            day = start_of_week + timedelta(days=expense_data['day'])
            
            expense = Expense(
                name=expense_data['name'],
                amount=expense_data['amount'],
                category='Infrastructure',
                recipient_name='إدارة المشاريع',
                reason='تطوير وتحسين المدرسة',
                expense_date=day + timedelta(hours=random.randint(9, 16))
            )
            db.session.add(expense)
            total_expenses += expense_data['amount']
        
        # حفظ جميع البيانات
        db.session.commit()
        
        print(f"\n=== Test Data Created Successfully ===")
        print(f"Total Student Fees: {total_income:,.0f} EGP ({total_income/1000000:.1f} million)")
        print(f"Total Expenses: {total_expenses:,.0f} EGP ({total_expenses/1000000:.1f} million)")
        print(f"Available Balance: {(total_income - total_expenses):,.0f} EGP ({(total_income - total_expenses)/1000000:.1f} million)")
        print(f"Created {student_id - 1} student fee records")
        print(f"Created {len(large_expenses_data)} expense records")
        
        print("\nNow the charts should display amounts up to 20+ million EGP!")
        print("The system can handle:")
        print("- Amounts in thousands (ألف)")
        print("- Amounts in millions (مليون)")
        print("- Dynamic scaling up to 20 million EGP")

if __name__ == '__main__':
    create_large_amounts_test_data()
