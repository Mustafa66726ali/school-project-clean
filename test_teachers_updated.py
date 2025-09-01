# -*- coding: utf-8 -*-
import sys
import os
import webbrowser
from time import sleep

# تعيين الترميز
if sys.platform == "win32":
    os.system("chcp 65001 > nul")

# إضافة مسار المشروع
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app
from app.models import Teacher, Classroom
from flask import url_for
import threading

def test_teachers_page():
    """اختبار صفحة المدرسين المحدثة"""
    
    print("بدء اختبار صفحة المدرسين المحدثة...")
    
    app = create_app()
    
    with app.app_context():
        try:
            # اختبار جلب بيانات المدرسين
            teachers = Teacher.query.all()
            classes = Classroom.query.all()
            
            print(f"تم العثور على {len(teachers)} مدرس")
            print(f"تم العثور على {len(classes)} فصل دراسي")
            
            # عرض إحصائيات المدرسين
            active_teachers = [t for t in teachers if getattr(t, 'is_active', True)]
            permanent_contracts = [t for t in teachers if getattr(t, 'contract_type', '') == 'دائم']
            temporary_contracts = [t for t in teachers if getattr(t, 'contract_type', '') == 'مؤقت']
            
            print(f"إحصائيات المدرسين:")
            print(f"   - المدرسين النشطين: {len(active_teachers)}")
            print(f"   - العقود الدائمة: {len(permanent_contracts)}")
            print(f"   - العقود المؤقتة: {len(temporary_contracts)}")
            
            # اختبار الدرجات العلمية المختلفة
            degrees = {}
            for teacher in teachers:
                degree = getattr(teacher, 'academic_degree', 'غير محدد')
                degrees[degree] = degrees.get(degree, 0) + 1
            
            print(f"توزيع الدرجات العلمية:")
            for degree, count in degrees.items():
                print(f"   - {degree}: {count}")
            
            # اختبار توزيع المدرسين على الفصول
            class_distribution = {}
            for teacher in teachers:
                class_name = getattr(teacher, 'class_name', 'غير محدد')
                class_distribution[class_name] = class_distribution.get(class_name, 0) + 1
            
            print(f"توزيع المدرسين على الفصول:")
            for class_name, count in class_distribution.items():
                print(f"   - {class_name}: {count}")
            
            print("جميع البيانات جاهزة للعرض في الصفحة")
            
        except Exception as e:
            print(f"خطأ في اختبار البيانات: {str(e)}")
            return False
    
    return True

def start_server_and_open_page():
    """تشغيل الخادم وفتح صفحة المدرسين"""
    
    app = create_app()
    
    def run_server():
        app.run(debug=True, port=5000, use_reloader=False)
    
    # تشغيل الخادم في thread منفصل
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()
    
    # انتظار تشغيل الخادم
    sleep(3)
    
    # فتح صفحة المدرسين في المتصفح
    teachers_url = "http://localhost:5000/teachers"
    print(f"فتح صفحة المدرسين: {teachers_url}")
    webbrowser.open(teachers_url)
    
    print("تم فتح صفحة المدرسين في المتصفح")
    print("اختبر الوظائف التالية:")
    print("   - شريط البحث باسم المدرس")
    print("   - تصفية حسب الفصل")
    print("   - تصفية حسب الدرجة العلمية")
    print("   - تصفية حسب نوع العقد")
    print("   - الرسم البياني لتوزيع المدرسين")
    print("   - أزرار العرض والتعديل والحذف")
    print("   - التصميم المتجاوب")
    
    input("\nاضغط Enter للإنهاء...")

if __name__ == "__main__":
    print("=" * 60)
    print("اختبار صفحة المدرسين المحدثة")
    print("=" * 60)
    
    # اختبار البيانات أولاً
    if test_teachers_page():
        print("\nبدء تشغيل الخادم...")
        start_server_and_open_page()
    else:
        print("فشل في اختبار البيانات")
