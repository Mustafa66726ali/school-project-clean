#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import create_app
from app.controllers.accounting_controller import dashboard_revenues_weekly_api
from flask import Flask

def test_api_directly():
    """اختبار API مباشرة"""
    app = create_app()
    
    with app.app_context():
        with app.test_request_context():
            try:
                # محاكاة تسجيل دخول المستخدم
                from flask_login import login_user
                from app.models.user import User
                
                # البحث عن مستخدم أو إنشاء مستخدم تجريبي
                user = User.query.first()
                if user:
                    print(f"Found user: {user.username}")
                    # login_user(user)  # تعليق هذا لتجنب مشاكل الجلسة
                
                # استدعاء API مباشرة
                result = dashboard_revenues_weekly_api()
                
                if hasattr(result, 'get_json'):
                    data = result.get_json()
                    print("API Success!")
                    print(f"Labels: {data.get('labels', [])}")
                    print(f"Data: {data.get('data', [])}")
                    
                    total = sum(data.get('data', []))
                    print(f"Total Weekly Revenues: {total:,.0f} EGP")
                else:
                    print(f"API Result: {result}")
                    
            except Exception as e:
                print(f"Error: {e}")
                import traceback
                traceback.print_exc()

if __name__ == '__main__':
    test_api_directly()
