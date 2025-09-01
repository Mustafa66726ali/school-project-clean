#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import subprocess
import time
import webbrowser
import os
import sys
from threading import Thread

def run_flask_server():
    """تشغيل خادم Flask"""
    try:
        # تغيير المجلد إلى مجلد المشروع
        os.chdir(r'd:\خاصتي\School')
        
        # تشغيل الخادم
        subprocess.run([sys.executable, 'run.py'], check=True)
    except subprocess.CalledProcessError as e:
        print(f"خطأ في تشغيل الخادم: {e}")
    except KeyboardInterrupt:
        print("\nتم إيقاف الخادم بواسطة المستخدم")

def open_add_teacher_page():
    """فتح صفحة إضافة المدرس في المتصفح"""
    time.sleep(3)  # انتظار تشغيل الخادم
    
    url = "http://127.0.0.1:5000/teachers/add"
    print(f"فتح صفحة إضافة المدرس: {url}")
    
    try:
        webbrowser.open(url)
        print("تم فتح الصفحة في المتصفح")
    except Exception as e:
        print(f"خطأ في فتح المتصفح: {e}")
        print(f"يرجى فتح الرابط يدوياً: {url}")

def main():
    print("=" * 60)
    print("Test Add Teacher Page")
    print("=" * 60)
    print()
    
    print("Required Tests:")
    print("1. Check form display with new design")
    print("2. Test required fields (teacher_number, full_name, academic_degree, contract_type)")
    print("3. Test optional fields (salary, phone, email, hire_date, address)")
    print("4. Test active status checkbox")
    print("5. Test error messages for empty required fields")
    print("6. Test error messages for duplicate teacher number")
    print("7. Test error messages for duplicate email")
    print("8. Test successful data saving")
    print("9. Test user account creation")
    print("10. Test return to teachers list")
    print()
    
    print("Starting Flask server...")
    
    # تشغيل الخادم في thread منفصل
    server_thread = Thread(target=run_flask_server, daemon=True)
    server_thread.start()
    
    # فتح الصفحة في المتصفح
    open_add_teacher_page()
    
    print()
    print("Test Instructions:")
    print("=" * 40)
    print("1. Check new form design appears correctly")
    print("2. Try adding new teacher with these data:")
    print("   - Teacher Number: T001")
    print("   - Full Name: Ahmed Mohamed Ali")
    print("   - Academic Degree: Bachelor")
    print("   - Contract Type: Permanent")
    print("   - Monthly Salary: 45.5")
    print("   - Phone: 0123456789")
    print("   - Email: ahmed@example.com")
    print("   - Hire Date: Today")
    print("   - Status: Active")
    print("   - Address: Khartoum, Sudan")
    print()
    print("3. Check success message with account details")
    print("4. Try adding another teacher with same number for error message")
    print("5. Try leaving required fields empty for validation")
    print()
    print("Important Notes:")
    print("- Make sure admin user exists to access the page")
    print("- If page doesn't open automatically: http://127.0.0.1:5000/teachers/add")
    print("- Press Ctrl+C to stop")
    print()
    
    try:
        # انتظار إيقاف المستخدم
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nTest completed")
        print("Thank you for testing!")

if __name__ == "__main__":
    main()
