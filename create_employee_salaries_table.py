#!/usr/bin/env python3
"""
سكريبت لإنشاء جدول employee_salaries يدوياً
"""
import sqlite3
import os

# مسار قاعدة البيانات
db_path = os.path.join(os.path.dirname(__file__), 'instance', 'school.db')

# الاتصال بقاعدة البيانات
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# إنشاء جدول employee_salaries
create_table_sql = """
CREATE TABLE IF NOT EXISTS employee_salaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_name VARCHAR(100) NOT NULL,
    employee_type VARCHAR(20) NOT NULL,
    employee_id INTEGER NOT NULL,
    base_salary DECIMAL(10, 2) NOT NULL,
    advances_deducted DECIMAL(10, 2) DEFAULT 0,
    net_salary DECIMAL(10, 2) NOT NULL,
    payment_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    notes TEXT,
    created_by INTEGER NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by) REFERENCES users (id)
);
"""

try:
    cursor.execute(create_table_sql)
    conn.commit()
    print("[SUCCESS] تم إنشاء جدول employee_salaries بنجاح!")
    
    # التحقق من وجود الجدول
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='employee_salaries';")
    result = cursor.fetchone()
    
    if result:
        print("[SUCCESS] تم التحقق من وجود الجدول في قاعدة البيانات")
        
        # عرض هيكل الجدول
        cursor.execute("PRAGMA table_info(employee_salaries);")
        columns = cursor.fetchall()
        print("\n[INFO] هيكل الجدول:")
        for col in columns:
            print(f"  - {col[1]} ({col[2]})")
    else:
        print("[ERROR] فشل في إنشاء الجدول")
        
except sqlite3.Error as e:
    print(f"[ERROR] خطأ في قاعدة البيانات: {e}")
    
finally:
    conn.close()
    print("\n[INFO] تم إغلاق الاتصال بقاعدة البيانات")
