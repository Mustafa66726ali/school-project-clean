#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models.financial import StudentFee, Expense, Revenue
from app.models.student import Student
from app.models.teacher import Teacher
from app.models.worker import Worker
from app.models.user import User
from datetime import datetime, timedelta
import random

def create_sample_financial_data():
    """إنشاء بيانات مالية تجريبية"""
    
    app = create_app()
    
    with app.app_context():
        print("Creating sample financial data...")
        
        # إنشاء الجداول الجديدة
        db.create_all()
        
        # الحصول على المستخدم المدير
        admin_user = User.query.filter_by(role='admin').first()
        if not admin_user:
            print("Admin user not found. Please create admin account first.")
            return
        
        # إنشاء رسوم طلاب تجريبية
        students = Student.query.all()
        if students:
            print(f"Creating fees for {len(students)} students...")
            
            for student in students:
                # رسوم دراسية أساسية
                fee1 = StudentFee(
                    student_id=student.id,
                    amount=random.randint(1000, 3000),
                    fee_type='رسوم دراسية',
                    description=f'رسوم دراسية للفصل الدراسي - {student.name}',
                    is_paid=random.choice([True, False]),
                    payment_date=datetime.now() - timedelta(days=random.randint(1, 60)) if random.choice([True, False]) else None,
                    created_at=datetime.now() - timedelta(days=random.randint(1, 30))
                )
                db.session.add(fee1)
                
                # رسوم إضافية (كتب، أنشطة، إلخ)
                if random.choice([True, False]):
                    fee2 = StudentFee(
                        student_id=student.id,
                        amount=random.randint(200, 800),
                        fee_type=random.choice(['رسوم كتب', 'رسوم أنشطة', 'رسوم مختبر', 'رسوم نقل']),
                        description=f'رسوم إضافية - {student.name}',
                        is_paid=random.choice([True, False]),
                        payment_date=datetime.now() - timedelta(days=random.randint(1, 45)) if random.choice([True, False]) else None,
                        created_at=datetime.now() - timedelta(days=random.randint(1, 20))
                    )
                    db.session.add(fee2)
        
        # إنشاء مصروفات تجريبية
        print("Creating sample expenses...")
        
        # مصروفات رواتب المدرسين
        teachers = Teacher.query.all()
        for teacher in teachers[:5]:  # أول 5 مدرسين
            expense = Expense(
                category='رواتب',
                subcategory='رواتب المدرسين',
                amount=random.randint(3000, 8000),
                description=f'راتب شهري - {teacher.name}',
                recipient_type='teacher',
                recipient_id=teacher.id,
                expense_date=datetime.now() - timedelta(days=random.randint(1, 30)),
                created_by=admin_user.id
            )
            db.session.add(expense)
        
        # مصروفات رواتب العمال
        workers = Worker.query.all()
        for worker in workers[:3]:  # أول 3 عمال
            expense = Expense(
                category='رواتب',
                subcategory='رواتب العمال',
                amount=random.randint(1500, 4000),
                description=f'راتب شهري - {worker.name}',
                recipient_type='worker',
                recipient_id=worker.id,
                expense_date=datetime.now() - timedelta(days=random.randint(1, 30)),
                created_by=admin_user.id
            )
            db.session.add(expense)
        
        # حوافز المدرسين
        for i in range(3):
            teacher = random.choice(teachers)
            expense = Expense(
                category='حوافز',
                subcategory='حوافز المدرسين',
                amount=random.randint(500, 2000),
                description=f'حافز أداء متميز - {teacher.name}',
                recipient_type='teacher',
                recipient_id=teacher.id,
                expense_date=datetime.now() - timedelta(days=random.randint(1, 20)),
                created_by=admin_user.id
            )
            db.session.add(expense)
        
        # مصروفات تشغيلية
        operational_expenses = [
            ('كهرباء', 'فاتورة الكهرباء الشهرية', random.randint(800, 1500)),
            ('مياه', 'فاتورة المياه الشهرية', random.randint(200, 500)),
            ('صيانة', 'صيانة أجهزة الكمبيوتر', random.randint(500, 1200)),
            ('قرطاسية', 'شراء أدوات مكتبية', random.randint(300, 800)),
            ('تنظيف', 'مواد التنظيف والتعقيم', random.randint(200, 600)),
            ('إنترنت', 'فاتورة الإنترنت الشهرية', random.randint(300, 700)),
            ('وقود', 'وقود المولد الكهربائي', random.randint(400, 900)),
            ('أمن', 'خدمات الحراسة', random.randint(1000, 2000))
        ]
        
        for subcategory, description, amount in operational_expenses:
            expense = Expense(
                category='تشغيلية',
                subcategory=subcategory,
                amount=amount,
                description=description,
                expense_date=datetime.now() - timedelta(days=random.randint(1, 25)),
                created_by=admin_user.id
            )
            db.session.add(expense)
        
        # إيرادات إضافية
        print("Creating additional revenues...")
        
        additional_revenues = [
            ('تبرعات', 'تبرع من أولياء الأمور', random.randint(1000, 5000)),
            ('إيجار قاعة', 'إيجار قاعة للمناسبات', random.randint(500, 1500)),
            ('بيع كتب', 'بيع كتب مستعملة', random.randint(200, 800)),
            ('رسوم تأخير', 'رسوم تأخير دفع الرسوم', random.randint(100, 500)),
            ('دورات تدريبية', 'دورات تدريبية للطلاب', random.randint(800, 2000))
        ]
        
        for source, description, amount in additional_revenues:
            revenue = Revenue(
                source=source,
                amount=amount,
                description=description,
                revenue_date=datetime.now() - timedelta(days=random.randint(1, 30)),
                created_by=admin_user.id
            )
            db.session.add(revenue)
        
        # حفظ جميع البيانات
        try:
            db.session.commit()
            print("✅ Sample financial data created successfully!")
            
            # طباعة ملخص البيانات
            from app.models.financial import FinancialSummary
            summary = FinancialSummary.get_financial_summary()
            
            print("\n📊 Financial Summary:")
            print(f"Total Revenues: {summary['total_revenues']:,.0f} EGP")
            print(f"Total Expenses: {summary['total_consumed_balance']:,.0f} EGP")
            print(f"Available Balance: {summary['available_balance']:,.0f} EGP")
            print(f"Student Fees: {summary['total_student_fees']:,.0f} EGP")
            print(f"Paid Fees: {summary['paid_student_fees']:,.0f} EGP")
            print(f"Unpaid Fees: {summary['unpaid_student_fees']:,.0f} EGP")
            
        except Exception as e:
            db.session.rollback()
            print(f"❌ Error creating data: {str(e)}")

if __name__ == '__main__':
    create_sample_financial_data()
