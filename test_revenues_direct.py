#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models.financial import StudentFee
from datetime import datetime, timedelta
from sqlalchemy import func

def test_revenues_direct():
    """اختبار API الإيرادات مباشرة من قاعدة البيانات"""
    app = create_app()
    with app.app_context():
        print("=== Testing Revenues API Logic ===")
        
        today = datetime.now()
        start_of_week = today - timedelta(days=today.weekday())
        
        weekly_data = []
        labels = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        
        print("Weekly Revenues Data:")
        for i in range(7):
            day = start_of_week + timedelta(days=i)
            
            # حساب إيرادات اليوم (رسوم الطلاب المدفوعة فقط)
            day_student_fees = db.session.query(func.sum(StudentFee.amount)).filter(
                func.date(StudentFee.payment_date) == day.date(),
                StudentFee.payment_date.isnot(None),
                StudentFee.is_paid == True
            ).scalar() or 0.0
            
            weekly_data.append(float(day_student_fees))
            print(f"{labels[i]} ({day.strftime('%Y-%m-%d')}): {day_student_fees:,.0f} EGP")
        
        print(f"\nTotal Weekly Revenue: {sum(weekly_data):,.0f} EGP")
        
        # إنشاء JSON response كما يفعل API
        api_response = {
            'labels': labels,
            'data': weekly_data
        }
        
        print(f"\nAPI Response would be:")
        print(f"Labels: {api_response['labels']}")
        print(f"Data: {api_response['data']}")
        
        return api_response

if __name__ == '__main__':
    test_revenues_direct()
