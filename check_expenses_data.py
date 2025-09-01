#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from app import create_app, db
from app.models.financial import Expense
from datetime import datetime

app = create_app()

def check_expenses_data():
    """فحص بيانات المصروفات في قاعدة البيانات"""
    with app.app_context():
        try:
            # عدد المصروفات الإجمالي
            total_expenses = Expense.query.count()
            print(f"Total expenses: {total_expenses}")
            
            # المصروفات حسب النوع
            from sqlalchemy import func
            expense_by_type = db.session.query(
                Expense.category,
                func.sum(Expense.amount).label('total'),
                func.count(Expense.id).label('count')
            ).group_by(Expense.category).all()
            
            print("\nExpenses by type:")
            for category, total, count in expense_by_type:
                try:
                    print(f"- {category}: {total:,} EGP ({count} items)")
                except UnicodeEncodeError:
                    print(f"- [Category]: {total:,} EGP ({count} items)")
            
            # آخر 5 مصروفات
            recent_expenses = Expense.query.order_by(Expense.expense_date.desc()).limit(5).all()
            print(f"\nRecent 5 expenses:")
            for exp in recent_expenses:
                try:
                    print(f"- {exp.name}: {exp.amount:,} EGP ({exp.category}) - {exp.expense_date.strftime('%Y-%m-%d')}")
                except UnicodeEncodeError:
                    print(f"- [Name]: {exp.amount:,} EGP ([Category]) - {exp.expense_date.strftime('%Y-%m-%d')}")
            
            # إجمالي المبلغ
            total_amount = db.session.query(func.sum(Expense.amount)).scalar() or 0
            print(f"\nTotal amount: {total_amount:,} EGP")
            
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    check_expenses_data()
