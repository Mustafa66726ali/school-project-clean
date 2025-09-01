#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
إضافة مسار مؤقت لاختبار التقويم
"""

from flask import Flask, render_template, jsonify
from app import create_app, db
from app.models.exam_schedule import ExamSchedule
from datetime import date
from calendar import monthrange
from sqlalchemy import and_

# إنشاء تطبيق Flask منفصل للاختبار
test_app = Flask(__name__, 
                template_folder='app/templates',
                static_folder='app/static')
test_app.config['SECRET_KEY'] = 'test-key'

@test_app.route('/')
def test_calendar():
    """اختبار التقويم بدون تسجيل دخول"""
    
    # استخدام سياق التطبيق الأصلي للوصول لقاعدة البيانات
    main_app = create_app()
    with main_app.app_context():
        # الحصول على الشهر والسنة
        month = 8  # أغسطس
        year = 2025
        
        # الحصول على امتحانات الشهر
        start_date = date(year, month, 1)
        end_date = date(year, month, monthrange(year, month)[1])
        
        exams = ExamSchedule.query.filter(
            and_(
                ExamSchedule.exam_date >= start_date,
                ExamSchedule.exam_date <= end_date
            )
        ).order_by(ExamSchedule.exam_date, ExamSchedule.start_time).all()
        
        # تحويل الامتحانات إلى قواميس للـ JSON
        exams_dict = [exam.to_dict() for exam in exams]
        
        return render_template('exam/calendar.html',
                             exams=exams_dict,
                             current_month=month,
                             current_year=year)

@test_app.route('/exam-data')
def exam_data():
    """إرجاع بيانات الامتحانات كـ JSON"""
    main_app = create_app()
    with main_app.app_context():
        month = 8
        year = 2025
        
        start_date = date(year, month, 1)
        end_date = date(year, month, monthrange(year, month)[1])
        
        exams = ExamSchedule.query.filter(
            and_(
                ExamSchedule.exam_date >= start_date,
                ExamSchedule.exam_date <= end_date
            )
        ).order_by(ExamSchedule.exam_date, ExamSchedule.start_time).all()
        
        exams_dict = [exam.to_dict() for exam in exams]
        
        return jsonify({
            'exams': exams_dict,
            'count': len(exams_dict),
            'month': month,
            'year': year
        })

if __name__ == '__main__':
    print("Starting test calendar server on http://127.0.0.1:5001")
    print("Calendar: http://127.0.0.1:5001/")
    print("Exam data: http://127.0.0.1:5001/exam-data")
    test_app.run(debug=True, port=5001)
