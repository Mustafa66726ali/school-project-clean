#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
from datetime import datetime

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def check_exam_data():
    try:
        from app import create_app, db
        from app.models.exam_schedule import ExamSchedule
        
        app = create_app()
        with app.app_context():
            # عدد الامتحانات
            total_exams = ExamSchedule.query.count()
            print(f"Total exams in database: {total_exams}")
            
            if total_exams > 0:
                print("\nFirst 5 exams:")
                exams = ExamSchedule.query.limit(5).all()
                for i, exam in enumerate(exams, 1):
                    print(f"{i}. {exam.name}")
                    print(f"   Subject: {exam.subject}")
                    print(f"   Date: {exam.exam_date}")
                    print(f"   Status: {exam.status}")
                    print(f"   Dynamic Status: {exam.calculate_dynamic_status()}")
                    print("   ---")
                
                # إحصائيات الحالات
                print("\nStatus Statistics:")
                statuses = db.session.query(ExamSchedule.status, db.func.count(ExamSchedule.id)).group_by(ExamSchedule.status).all()
                for status, count in statuses:
                    print(f"- {status}: {count}")
                
                # إحصائيات ديناميكية
                print("\nDynamic Status Statistics:")
                dynamic_stats = {}
                for exam in ExamSchedule.query.all():
                    dynamic_status = exam.calculate_dynamic_status()
                    dynamic_stats[dynamic_status] = dynamic_stats.get(dynamic_status, 0) + 1
                
                for status, count in dynamic_stats.items():
                    print(f"- {status}: {count}")
                    
            else:
                print("No exam data found in database!")
                print("You may need to run the test data creation script.")
                
    except Exception as e:
        print(f"Error: {e}")
        return False
    
    return total_exams > 0

if __name__ == '__main__':
    check_exam_data()
