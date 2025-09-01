#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import requests
import sys

def test_accounting_page():
    """اختبار صفحة المحاسبة"""
    try:
        # محاولة الوصول إلى الصفحة الرئيسية أولاً
        response = requests.get('http://127.0.0.1:5000/', timeout=5)
        print(f"الصفحة الرئيسية: {response.status_code}")
        
        # محاولة الوصول إلى صفحة المحاسبة
        response = requests.get('http://127.0.0.1:5000/accounting/', timeout=5)
        print(f"صفحة المحاسبة: {response.status_code}")
        
        if response.status_code == 500:
            print("خطأ 500 - Internal Server Error")
            print("محتوى الاستجابة:")
            print(response.text[:500])
        elif response.status_code == 302:
            print("إعادة توجيه - ربما يحتاج تسجيل دخول")
        elif response.status_code == 200:
            print("نجح الوصول إلى الصفحة!")
        else:
            print(f"كود الاستجابة: {response.status_code}")
            
    except requests.exceptions.ConnectionError:
        print("خطأ: لا يمكن الاتصال بالخادم")
    except Exception as e:
        print(f"خطأ: {e}")

if __name__ == "__main__":
    test_accounting_page()
