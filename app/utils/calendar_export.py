#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
أداة تصدير تقويم الامتحانات
تدعم تصدير التقويم بصيغ مختلفة (CSV, JSON, iCal)
"""

from app import create_app, db
from app.models.exam_schedule import ExamSchedule
from datetime import datetime, date
import json
import csv
import io
import logging

# إعداد السجل
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class CalendarExporter:
    """مُصدر تقويم الامتحانات"""
    
    def __init__(self):
        self.exams = []
    
    def load_exams(self, start_date=None, end_date=None):
        """تحميل الامتحانات من قاعدة البيانات"""
        query = ExamSchedule.query
        
        if start_date:
            query = query.filter(ExamSchedule.exam_date >= start_date)
        if end_date:
            query = query.filter(ExamSchedule.exam_date <= end_date)
        
        self.exams = query.order_by(
            ExamSchedule.exam_date, 
            ExamSchedule.start_time
        ).all()
        
        logger.info(f"تم تحميل {len(self.exams)} امتحان")
        return len(self.exams)
    
    def export_to_json(self, include_dynamic_status=True):
        """تصدير التقويم بصيغة JSON"""
        data = {
            'export_info': {
                'exported_at': datetime.now().isoformat(),
                'total_exams': len(self.exams),
                'include_dynamic_status': include_dynamic_status
            },
            'exams': []
        }
        
        for exam in self.exams:
            exam_data = {
                'id': exam.id,
                'subject': str(exam.subject),
                'classroom': str(exam.classroom),
                'teacher': str(exam.teacher),
                'exam_date': exam.exam_date.isoformat(),
                'start_time': exam.start_time.strftime('%H:%M'),
                'end_time': exam.end_time.strftime('%H:%M'),
                'exam_room': exam.exam_room,
                'exam_type': exam.exam_type,
                'status': exam.calculate_dynamic_status() if include_dynamic_status else exam.status,
                'created_at': exam.created_at.isoformat() if exam.created_at else None
            }
            data['exams'].append(exam_data)
        
        return json.dumps(data, ensure_ascii=False, indent=2)
    
    def export_to_csv(self, include_dynamic_status=True):
        """تصدير التقويم بصيغة CSV"""
        output = io.StringIO()
        
        fieldnames = [
            'المعرف', 'المادة', 'الصف', 'المدرس', 'تاريخ الامتحان',
            'وقت البداية', 'وقت النهاية', 'قاعة الامتحان', 'نوع الامتحان', 'الحالة'
        ]
        
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        
        for exam in self.exams:
            writer.writerow({
                'المعرف': exam.id,
                'المادة': str(exam.subject),
                'الصف': str(exam.classroom),
                'المدرس': str(exam.teacher),
                'تاريخ الامتحان': exam.exam_date.strftime('%Y-%m-%d'),
                'وقت البداية': exam.start_time.strftime('%H:%M'),
                'وقت النهاية': exam.end_time.strftime('%H:%M'),
                'قاعة الامتحان': exam.exam_room,
                'نوع الامتحان': exam.exam_type,
                'الحالة': exam.calculate_dynamic_status() if include_dynamic_status else exam.status
            })
        
        return output.getvalue()
    
    def export_to_ical(self):
        """تصدير التقويم بصيغة iCal (.ics)"""
        ical_content = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//School Management System//Exam Calendar//AR",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
            "X-WR-CALNAME:جدول الامتحانات",
            "X-WR-CALDESC:تقويم امتحانات المدرسة"
        ]
        
        for exam in self.exams:
            # تحويل التاريخ والوقت لصيغة iCal
            start_datetime = datetime.combine(exam.exam_date, exam.start_time)
            end_datetime = datetime.combine(exam.exam_date, exam.end_time)
            
            ical_content.extend([
                "BEGIN:VEVENT",
                f"UID:exam-{exam.id}@school-system",
                f"DTSTART:{start_datetime.strftime('%Y%m%dT%H%M%S')}",
                f"DTEND:{end_datetime.strftime('%Y%m%dT%H%M%S')}",
                f"SUMMARY:امتحان {str(exam.subject)} - {str(exam.classroom)}",
                f"DESCRIPTION:المادة: {str(exam.subject)}\\nالصف: {str(exam.classroom)}\\nالمدرس: {str(exam.teacher)}\\nالقاعة: {exam.exam_room}\\nالنوع: {exam.exam_type}\\nالحالة: {exam.calculate_dynamic_status()}",
                f"LOCATION:{exam.exam_room}",
                f"STATUS:CONFIRMED",
                f"CATEGORIES:EXAM,{exam.exam_type}",
                "BEGIN:VALARM",
                "TRIGGER:-PT30M",
                "ACTION:DISPLAY",
                f"DESCRIPTION:تذكير: امتحان {str(exam.subject)} خلال 30 دقيقة",
                "END:VALARM",
                "END:VEVENT"
            ])
        
        ical_content.append("END:VCALENDAR")
        return "\n".join(ical_content)
    
    def export_monthly_summary(self, year, month):
        """تصدير ملخص شهري للامتحانات"""
        # تصفية الامتحانات للشهر المحدد
        monthly_exams = [
            exam for exam in self.exams 
            if exam.exam_date.year == year and exam.exam_date.month == month
        ]
        
        # إحصائيات الشهر
        stats = {
            'total_exams': len(monthly_exams),
            'by_status': {},
            'by_subject': {},
            'by_classroom': {},
            'by_day': {}
        }
        
        for exam in monthly_exams:
            status = exam.calculate_dynamic_status()
            subject = exam.subject
            classroom = exam.classroom
            day = exam.exam_date.day
            
            # إحصائيات الحالة
            stats['by_status'][status] = stats['by_status'].get(status, 0) + 1
            
            # إحصائيات المادة
            stats['by_subject'][subject] = stats['by_subject'].get(subject, 0) + 1
            
            # إحصائيات الصف
            stats['by_classroom'][classroom] = stats['by_classroom'].get(classroom, 0) + 1
            
            # إحصائيات اليوم
            stats['by_day'][day] = stats['by_day'].get(day, 0) + 1
        
        return {
            'month': month,
            'year': year,
            'statistics': stats,
            'exams': [exam.to_dict() for exam in monthly_exams]
        }
    
    def save_export(self, content, filename, format_type):
        """حفظ التصدير في ملف"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(content)
            
            logger.info(f"تم حفظ التصدير في {filename}")
            return True
            
        except Exception as e:
            logger.error(f"خطأ في حفظ الملف {filename}: {str(e)}")
            return False

def export_calendar_with_app_context(format_type='json', filename=None, start_date=None, end_date=None):
    """تصدير التقويم مع سياق التطبيق"""
    app = create_app()
    with app.app_context():
        exporter = CalendarExporter()
        exporter.load_exams(start_date, end_date)
        
        if format_type.lower() == 'json':
            content = exporter.export_to_json()
            if not filename:
                filename = f"exam_calendar_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        elif format_type.lower() == 'csv':
            content = exporter.export_to_csv()
            if not filename:
                filename = f"exam_calendar_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        elif format_type.lower() == 'ical':
            content = exporter.export_to_ical()
            if not filename:
                filename = f"exam_calendar_{datetime.now().strftime('%Y%m%d_%H%M%S')}.ics"
        
        else:
            raise ValueError(f"صيغة غير مدعومة: {format_type}")
        
        if filename:
            exporter.save_export(content, filename, format_type)
        
        return content

if __name__ == "__main__":
    # تصدير تجريبي
    print("تصدير تقويم الامتحانات...")
    
    try:
        # تصدير JSON
        json_content = export_calendar_with_app_context('json', 'exam_calendar.json')
        print("✅ تم تصدير JSON بنجاح")
        
        # تصدير CSV
        csv_content = export_calendar_with_app_context('csv', 'exam_calendar.csv')
        print("✅ تم تصدير CSV بنجاح")
        
        # تصدير iCal
        ical_content = export_calendar_with_app_context('ical', 'exam_calendar.ics')
        print("✅ تم تصدير iCal بنجاح")
        
        print("\n📁 الملفات المُصدرة:")
        print("- exam_calendar.json")
        print("- exam_calendar.csv") 
        print("- exam_calendar.ics")
        
    except Exception as e:
        print(f"❌ خطأ في التصدير: {str(e)}")
