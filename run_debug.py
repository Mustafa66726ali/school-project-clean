#!/usr/bin/env python3
"""
تشغيل التطبيق مع تسجيل مفصل
"""
import os
from app import create_app

if __name__ == '__main__':
    # تشغيل في وضع التطوير مع تسجيل مفصل
    os.environ['FLASK_ENV'] = 'development'
    os.environ['FLASK_DEBUG'] = '1'
    
    app = create_app()
    
    print("=== Starting Flask App with Debug Mode ===")
    print("Login credentials:")
    print("Email: admin@school.com")
    print("Password: admin123")
    print("OR")
    print("Email: mustafa66726@gmail.com") 
    print("Password: admin123")
    print("=" * 50)
    
    app.run(host='127.0.0.1', port=5000, debug=True)
