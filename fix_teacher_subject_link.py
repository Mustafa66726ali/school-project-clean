#!/usr/bin/env python3
"""
سكريبت لإصلاح ربط المدرّس "مصطفى الهادي شرف الدين" بمادة "ثقافة عامة" وفصل "الخامس ب"
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models.teacher import Teacher
from app.models.subject import Subject
from app.models.classroom import Classroom
from app.models.user import User

def main():
    app = create_app()
    
    with app.app_context():
        print("=== التحقق من بيانات المدرّس والمادة والفصل ===")
        
        # 1. البحث عن المدرّس
        teacher_name = "مصطفى الهادي شرف الدين"
        teacher = Teacher.query.filter(Teacher.full_name == teacher_name).first()
        
        if not teacher:
            print(f"❌ لم يتم العثور على المدرّس: {teacher_name}")
            # البحث بجزء من الاسم
            teachers = Teacher.query.filter(Teacher.full_name.ilike(f'%مصطفى%')).all()
            if teachers:
                print("المدرّسون المتاحون الذين يحتوون على 'مصطفى':")
                for t in teachers:
                    print(f"  - ID: {t.id}, الاسم: {t.full_name}, البريد: {t.email}")
            return
        
        print(f"✅ تم العثور على المدرّس:")
        print(f"   ID: {teacher.id}")
        print(f"   الاسم: {teacher.full_name}")
        print(f"   البريد: {teacher.email}")
        
        # 2. التحقق من حساب المستخدم
        target_email = "adam@school.com"
        user = User.query.filter(User.email == target_email, User.role == 'teacher').first()
        
        if not user:
            print(f"❌ لم يتم العثور على مستخدم بالبريد {target_email} ودور teacher")
            print("سأنشئ حساب مستخدم جديد...")
            
            # إنشاء حساب مستخدم جديد
            user = User(
                username=f"teacher{teacher.id}",
                email=target_email,
                role='teacher'
            )
            user.set_password('123456')  # كلمة مرور افتراضية
            db.session.add(user)
            print(f"✅ تم إنشاء حساب مستخدم جديد: {target_email}")
        else:
            print(f"✅ تم العثور على حساب المستخدم: {target_email}")
        
        # 3. تحديث بريد المدرّس ليطابق حساب المستخدم
        if teacher.email != target_email:
            print(f"🔄 تحديث بريد المدرّس من '{teacher.email}' إلى '{target_email}'")
            teacher.email = target_email
        
        # 4. البحث عن المادة أو إنشاؤها
        subject_name = "ثقافة عامة"
        subject = Subject.query.filter(Subject.name == subject_name).first()
        
        if not subject:
            print(f"❌ لم يتم العثور على المادة: {subject_name}")
            print("سأنشئ المادة الجديدة...")
            subject = Subject(name=subject_name)
            db.session.add(subject)
            db.session.flush()  # للحصول على ID
            print(f"✅ تم إنشاء المادة: {subject_name} (ID: {subject.id})")
        else:
            print(f"✅ تم العثور على المادة: {subject_name} (ID: {subject.id})")
        
        # 5. البحث عن الفصل
        classroom_name = "الخامس ب"
        classroom = Classroom.query.filter(Classroom.name == classroom_name).first()
        
        if not classroom:
            print(f"❌ لم يتم العثور على الفصل: {classroom_name}")
            # عرض الفصول المتاحة
            classrooms = Classroom.query.all()
            print("الفصول المتاحة:")
            for c in classrooms[:10]:  # أول 10 فصول
                print(f"  - ID: {c.id}, الاسم: {c.name}")
            return
        
        print(f"✅ تم العثور على الفصل: {classroom_name} (ID: {classroom.id})")
        
        # 6. ربط المدرّس بالمادة
        if teacher not in subject.teachers:
            print("🔗 ربط المدرّس بالمادة...")
            subject.teachers.add(teacher)
            print("✅ تم ربط المدرّس بالمادة")
        else:
            print("✅ المدرّس مربوط بالمادة مسبقاً")
        
        # 7. ربط المادة بالفصل
        if classroom not in subject.classrooms:
            print("🔗 ربط المادة بالفصل...")
            subject.classrooms.add(classroom)
            print("✅ تم ربط المادة بالفصل")
        else:
            print("✅ المادة مربوطة بالفصل مسبقاً")
        
        # 8. حفظ التغييرات
        try:
            db.session.commit()
            print("\n🎉 تم حفظ جميع التغييرات بنجاح!")
            
            # 9. التحقق النهائي
            print("\n=== التحقق النهائي ===")
            print(f"المدرّس '{teacher.full_name}' مربوط بالمواد التالية:")
            for s in teacher.subjects:
                print(f"  - {s.name}")
                
            print(f"المادة '{subject.name}' مربوطة بالفصول التالية:")
            for c in subject.classrooms:
                print(f"  - {c.name}")
                
            print(f"المادة '{subject.name}' مربوطة بالمدرّسين التاليين:")
            for t in subject.teachers:
                print(f"  - {t.full_name}")
                
        except Exception as e:
            db.session.rollback()
            print(f"❌ خطأ في حفظ التغييرات: {e}")

if __name__ == "__main__":
    main()
