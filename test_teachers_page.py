# -*- coding: utf-8 -*-
import requests
from flask import session
import json
import sys
import io

# تعيين الترميز للإخراج
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# URL الأساسي
base_url = "http://127.0.0.1:5000"

# إنشاء جلسة
s = requests.Session()

# تسجيل الدخول أولاً
login_data = {
    'username': 'admin',
    'password': 'admin123'
}

print("محاولة تسجيل الدخول...")
login_response = s.post(f"{base_url}/login", data=login_data, allow_redirects=False)
print(f"حالة تسجيل الدخول: {login_response.status_code}")

if login_response.status_code in [302, 200]:
    print("تم تسجيل الدخول بنجاح!")
    
    # الوصول لصفحة المدرسين
    print("\nمحاولة الوصول لصفحة المدرسين...")
    teachers_response = s.get(f"{base_url}/teachers")
    
    if teachers_response.status_code == 200:
        print("✓ تم الوصول لصفحة المدرسين بنجاح!")
        
        # التحقق من وجود عناصر الصفحة الأساسية
        content = teachers_response.text
        
        checks = [
            ("عنوان الصفحة", "إدارة المدرسين" in content),
            ("زر إضافة مدرس", "إضافة مدرس جديد" in content),
            ("جدول المدرسين", "<table" in content),
            ("أعمدة الجدول", "اسم المدرس" in content and "المرتب الشهري" in content),
            ("CSS التصميم", "background: linear-gradient" in content),
            ("JavaScript", "addEventListener" in content)
        ]
        
        print("\nفحص مكونات الصفحة:")
        for check_name, result in checks:
            status = "✓" if result else "✗"
            print(f"  {status} {check_name}")
        
        # حفظ الصفحة للمراجعة
        with open("teachers_page_output.html", "w", encoding="utf-8") as f:
            f.write(content)
        print("\nتم حفظ محتوى الصفحة في teachers_page_output.html")
        
    else:
        print(f"✗ فشل الوصول لصفحة المدرسين. الكود: {teachers_response.status_code}")
        print(f"المحتوى: {teachers_response.text[:500]}")
else:
    print("✗ فشل تسجيل الدخول!")
    print(f"المحتوى: {login_response.text[:500]}")
