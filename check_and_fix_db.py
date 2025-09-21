#!/usr/bin/env python3
"""
سكريبت للتحقق من قاعدة البيانات وإصلاح ربط المدرّس بالمادة والفصل
"""

import sqlite3
import os

def main():
    db_path = os.path.join("instance", "school.db")
    
    if not os.path.exists(db_path):
        print(f"❌ قاعدة البيانات غير موجودة: {db_path}")
        return
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        print("=== التحقق من بيانات المدرّس والمادة والفصل ===")
        
        # 1. البحث عن المدرّس
        teacher_name = "مصطفى الهادي شرف الدين"
        cursor.execute("SELECT id, full_name, email FROM teachers WHERE full_name LIKE ?", (f'%{teacher_name}%',))
        teacher_result = cursor.fetchone()
        
        if not teacher_result:
            print(f"❌ لم يتم العثور على المدرّس: {teacher_name}")
            # البحث بجزء من الاسم
            cursor.execute("SELECT id, full_name, email FROM teachers WHERE full_name LIKE ?", ('%مصطفى%',))
            teachers = cursor.fetchall()
            if teachers:
                print("المدرّسون المتاحون الذين يحتوون على 'مصطفى':")
                for t in teachers:
                    print(f"  - ID: {t[0]}, الاسم: {t[1]}, البريد: {t[2]}")
            return
        
        teacher_id, teacher_full_name, teacher_email = teacher_result
        print(f"✅ تم العثور على المدرّس:")
        print(f"   ID: {teacher_id}")
        print(f"   الاسم: {teacher_full_name}")
        print(f"   البريد: {teacher_email}")
        
        # 2. التحقق من حساب المستخدم
        target_email = "adam@school.com"
        cursor.execute("SELECT id, username, email, role FROM users WHERE email = ? AND role = 'teacher'", (target_email,))
        user_result = cursor.fetchone()
        
        if not user_result:
            print(f"❌ لم يتم العثور على مستخدم بالبريد {target_email} ودور teacher")
            print("سأنشئ حساب مستخدم جديد...")
            
            # إنشاء حساب مستخدم جديد
            from werkzeug.security import generate_password_hash
            password_hash = generate_password_hash('123456')
            cursor.execute("""
                INSERT INTO users (username, email, password_hash, role, is_active)
                VALUES (?, ?, ?, 'teacher', 1)
            """, (f"teacher{teacher_id}", target_email, password_hash))
            print(f"✅ تم إنشاء حساب مستخدم جديد: {target_email}")
        else:
            print(f"✅ تم العثور على حساب المستخدم: {target_email}")
        
        # 3. تحديث بريد المدرّس ليطابق حساب المستخدم
        if teacher_email != target_email:
            print(f"🔄 تحديث بريد المدرّس من '{teacher_email}' إلى '{target_email}'")
            cursor.execute("UPDATE teachers SET email = ? WHERE id = ?", (target_email, teacher_id))
        
        # 4. البحث عن المادة أو إنشاؤها
        subject_name = "ثقافة عامة"
        cursor.execute("SELECT id, name FROM subjects WHERE name = ?", (subject_name,))
        subject_result = cursor.fetchone()
        
        if not subject_result:
            print(f"❌ لم يتم العثور على المادة: {subject_name}")
            print("سأنشئ المادة الجديدة...")
            cursor.execute("INSERT INTO subjects (name) VALUES (?)", (subject_name,))
            subject_id = cursor.lastrowid
            print(f"✅ تم إنشاء المادة: {subject_name} (ID: {subject_id})")
        else:
            subject_id, subject_name_db = subject_result
            print(f"✅ تم العثور على المادة: {subject_name_db} (ID: {subject_id})")
        
        # 5. البحث عن الفصل
        classroom_name = "الخامس ب"
        cursor.execute("SELECT id, name FROM classrooms WHERE name = ?", (classroom_name,))
        classroom_result = cursor.fetchone()
        
        if not classroom_result:
            print(f"❌ لم يتم العثور على الفصل: {classroom_name}")
            # عرض الفصول المتاحة
            cursor.execute("SELECT id, name FROM classrooms LIMIT 10")
            classrooms = cursor.fetchall()
            print("الفصول المتاحة:")
            for c in classrooms:
                print(f"  - ID: {c[0]}, الاسم: {c[1]}")
            return
        
        classroom_id, classroom_name_db = classroom_result
        print(f"✅ تم العثور على الفصل: {classroom_name_db} (ID: {classroom_id})")
        
        # 6. ربط المدرّس بالمادة
        cursor.execute("SELECT * FROM teacher_subjects WHERE teacher_id = ? AND subject_id = ?", (teacher_id, subject_id))
        teacher_subject_link = cursor.fetchone()
        
        if not teacher_subject_link:
            print("🔗 ربط المدرّس بالمادة...")
            cursor.execute("INSERT INTO teacher_subjects (teacher_id, subject_id) VALUES (?, ?)", (teacher_id, subject_id))
            print("✅ تم ربط المدرّس بالمادة")
        else:
            print("✅ المدرّس مربوط بالمادة مسبقاً")
        
        # 7. ربط المادة بالفصل
        cursor.execute("SELECT * FROM classroom_subjects WHERE classroom_id = ? AND subject_id = ?", (classroom_id, subject_id))
        classroom_subject_link = cursor.fetchone()
        
        if not classroom_subject_link:
            print("🔗 ربط المادة بالفصل...")
            cursor.execute("INSERT INTO classroom_subjects (classroom_id, subject_id) VALUES (?, ?)", (classroom_id, subject_id))
            print("✅ تم ربط المادة بالفصل")
        else:
            print("✅ المادة مربوطة بالفصل مسبقاً")
        
        # 8. تحديث عداد المواد في الفصل
        cursor.execute("SELECT COUNT(*) FROM classroom_subjects WHERE classroom_id = ?", (classroom_id,))
        subjects_count = cursor.fetchone()[0]
        cursor.execute("UPDATE classrooms SET subjects_count = ? WHERE id = ?", (subjects_count, classroom_id))
        
        # 9. حفظ التغييرات
        conn.commit()
        print("\n🎉 تم حفظ جميع التغييرات بنجاح!")
        
        # 10. التحقق النهائي
        print("\n=== التحقق النهائي ===")
        
        # مواد المدرّس
        cursor.execute("""
            SELECT s.name FROM subjects s
            JOIN teacher_subjects ts ON s.id = ts.subject_id
            WHERE ts.teacher_id = ?
        """, (teacher_id,))
        teacher_subjects = cursor.fetchall()
        print(f"المدرّس '{teacher_full_name}' مربوط بالمواد التالية:")
        for s in teacher_subjects:
            print(f"  - {s[0]}")
        
        # فصول المادة
        cursor.execute("""
            SELECT c.name FROM classrooms c
            JOIN classroom_subjects cs ON c.id = cs.classroom_id
            WHERE cs.subject_id = ?
        """, (subject_id,))
        subject_classrooms = cursor.fetchall()
        print(f"المادة '{subject_name}' مربوطة بالفصول التالية:")
        for c in subject_classrooms:
            print(f"  - {c[0]}")
        
        # مدرّسو المادة
        cursor.execute("""
            SELECT t.full_name FROM teachers t
            JOIN teacher_subjects ts ON t.id = ts.teacher_id
            WHERE ts.subject_id = ?
        """, (subject_id,))
        subject_teachers = cursor.fetchall()
        print(f"المادة '{subject_name}' مربوطة بالمدرّسين التاليين:")
        for t in subject_teachers:
            print(f"  - {t[0]}")
            
        print(f"\n✅ يمكن للمدرّس الآن تسجيل الدخول بالبريد: {target_email}")
        print("   كلمة المرور الافتراضية: 123456")
        print("   ستظهر المادة والفصل في بوابة المدرّس تلقائياً.")
        
    except Exception as e:
        conn.rollback()
        print(f"❌ خطأ في العملية: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        conn.close()

if __name__ == "__main__":
    main()
