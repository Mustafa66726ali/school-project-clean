#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from app import create_app, db
from app.models.financial import Expense
from datetime import datetime, timedelta
import random

app = create_app()

def create_test_expenses():
    """إنشاء بيانات تجريبية للمصروفات"""
    with app.app_context():
        try:
            # حذف البيانات القديمة
            Expense.query.delete()
            db.session.commit()
            print("Old data deleted.")
            
            # بيانات تجريبية للمصروفات
            test_expenses = [
                {
                    'name': 'راتب المعلمين - يناير',
                    'category': 'رواتب',
                    'amount': 120000,  # 120 ألف جنيه
                    'recipient_name': 'قسم الموارد البشرية',
                    'reason': 'رواتب شهر يناير للمعلمين',
                    'notes': 'تم الصرف بموجب كشف الرواتب المعتمد'
                },
                {
                    'name': 'شراء أدوات قرطاسية',
                    'category': 'قرطاسية',
                    'amount': 15000,  # 15 ألف جنيه
                    'recipient_name': 'مكتبة الأندلس',
                    'reason': 'شراء أدوات قرطاسية للفصل الدراسي الثاني',
                    'notes': 'أقلام، دفاتر، أوراق طباعة'
                },
                {
                    'name': 'تنظيم حفل التخرج',
                    'category': 'فعاليات',
                    'amount': 25000,  # 25 ألف جنيه
                    'recipient_name': 'شركة الإبداع للفعاليات',
                    'reason': 'تنظيم حفل تخرج الطلاب',
                    'notes': 'يشمل الديكور والضيافة والتصوير'
                },
                {
                    'name': 'فاتورة الكهرباء',
                    'category': 'تشغيلية',
                    'amount': 8000,  # 8 آلاف جنيه
                    'recipient_name': 'الشركة السعودية للكهرباء',
                    'reason': 'فاتورة استهلاك الكهرباء لشهر يناير',
                    'notes': 'فاتورة رقم: 123456789'
                },
                {
                    'name': 'زكاة المال',
                    'category': 'زكاة',
                    'amount': 50000,  # 50 ألف جنيه
                    'recipient_name': 'جمعية البر الخيرية',
                    'reason': 'إخراج زكاة أموال المدرسة',
                    'notes': 'تم التحويل للجمعية المعتمدة'
                },
                {
                    'name': 'ضريبة القيمة المضافة',
                    'category': 'ضرائب',
                    'amount': 12000,  # 12 ألف جنيه
                    'recipient_name': 'هيئة الزكاة والضريبة والجمارك',
                    'reason': 'ضريبة القيمة المضافة للربع الأول',
                    'notes': 'إقرار ضريبي رقم: TAX2024Q1'
                },
                {
                    'name': 'صيانة أجهزة الكمبيوتر',
                    'category': 'صيانة',
                    'amount': 18000,  # 18 ألف جنيه
                    'recipient_name': 'شركة التقنية المتقدمة',
                    'reason': 'صيانة وتحديث أجهزة الكمبيوتر في المعامل',
                    'notes': 'يشمل تحديث البرامج وإصلاح الأعطال'
                },
                {
                    'name': 'تبرع للأيتام',
                    'category': 'تبرعات',
                    'amount': 30000,  # 30 ألف جنيه
                    'recipient_name': 'جمعية رعاية الأيتام',
                    'reason': 'تبرع شهري لرعاية الأيتام',
                    'notes': 'تبرع من إدارة المدرسة والمعلمين'
                },
                {
                    'name': 'جوائز الطلاب المتفوقين',
                    'category': 'جوائز',
                    'amount': 10000,  # 10 آلاف جنيه
                    'recipient_name': 'قسم شؤون الطلاب',
                    'reason': 'جوائز للطلاب المتفوقين في الاختبارات',
                    'notes': 'جوائز نقدية وعينية للطلاب المتميزين'
                }
            ]
            
            # إضافة المصروفات
            for i, expense_data in enumerate(test_expenses):
                # تاريخ عشوائي في آخر 30 يوم
                days_ago = random.randint(1, 30)
                expense_date = datetime.now() - timedelta(days=days_ago)
                
                expense = Expense(
                    name=expense_data['name'],
                    category=expense_data['category'],
                    amount=expense_data['amount'],
                    recipient_name=expense_data['recipient_name'],
                    reason=expense_data['reason'],
                    notes=expense_data['notes'],
                    expense_date=expense_date,
                    description=expense_data['reason']  # للتوافق مع النموذج القديم
                )
                
                db.session.add(expense)
                print(f"Added expense: {expense_data['name']} - {expense_data['amount']:,} EGP")
            
            db.session.commit()
            print(f"\nSuccessfully created {len(test_expenses)} test expenses!")
            
            # عرض إجمالي المصروفات
            total_amount = sum(expense['amount'] for expense in test_expenses)
            print(f"Total expenses: {total_amount:,} EGP ({total_amount/1000:,.0f} thousand EGP)")
            
        except Exception as e:
            print(f"Error creating test data: {e}")
            db.session.rollback()

if __name__ == "__main__":
    print("Starting test expense data creation...")
    create_test_expenses()
    print("Test data creation completed.")
