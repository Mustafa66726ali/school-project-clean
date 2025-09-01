#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
اختبار صفحة التقويم مباشرة
"""

from app import create_app, db
from app.models.exam_schedule import ExamSchedule
from datetime import date
import json

def test_calendar_data():
    app = create_app()
    with app.app_context():
        # الحصول على امتحانات الشهر الحالي
        today = date.today()
        month = today.month
        year = today.year
        
        # نفس المنطق المستخدم في calendar route
        from calendar import monthrange
        start_date = date(year, month, 1)
        end_date = date(year, month, monthrange(year, month)[1])
        
        exams = ExamSchedule.query.filter(
            ExamSchedule.exam_date >= start_date,
            ExamSchedule.exam_date <= end_date
        ).order_by(ExamSchedule.exam_date, ExamSchedule.start_time).all()
        
        print(f"Found {len(exams)} exams for {month}/{year}")
        
        # تحويل إلى قواميس
        exams_dict = [exam.to_dict() for exam in exams]
        
        print("Exam data as JSON:")
        for exam_dict in exams_dict:
            print(f"- {exam_dict['subject']} on {exam_dict['exam_date']} (status: {exam_dict['status']})")
        
        # إنشاء HTML بسيط لاختبار التقويم
        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>اختبار التقويم</title>
    <style>
        .exam-item {{ 
            background: #4e54c8; 
            color: white; 
            padding: 2px 4px; 
            border-radius: 3px; 
            margin: 2px; 
            font-size: 12px;
        }}
        .exam-item.status-مجدول {{ background: #3498db; }}
        .exam-item.status-جاري {{ background: #f39c12; }}
        .exam-item.status-منتهي {{ background: #27ae60; }}
        .exam-item.status-ملغي {{ background: #e74c3c; }}
    </style>
</head>
<body>
    <h1>اختبار بيانات التقويم</h1>
    <div id="exam-list"></div>
    
    <script>
        const exams = {json.dumps(exams_dict, ensure_ascii=False)};
        console.log('عدد الامتحانات:', exams.length);
        console.log('بيانات الامتحانات:', exams);
        
        const examList = document.getElementById('exam-list');
        exams.forEach(exam => {{
            const div = document.createElement('div');
            div.className = `exam-item status-${{exam.status}}`;
            div.textContent = `${{exam.subject}} - ${{exam.exam_date}} (${{exam.status}})`;
            examList.appendChild(div);
        }});
    </script>
</body>
</html>
        """
        
        # حفظ الملف
        with open('test_calendar.html', 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        print("Created test_calendar.html file")

if __name__ == '__main__':
    try:
        test_calendar_data()
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
