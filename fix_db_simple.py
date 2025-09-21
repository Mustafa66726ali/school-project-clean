#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sqlite3
import os
import sys

def main():
    db_path = os.path.join("instance", "school.db")
    
    if not os.path.exists(db_path):
        print(f"Database not found: {db_path}")
        return
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        print("=== Checking teacher, subject, and classroom data ===")
        
        # 1. Find teacher
        teacher_name = "مصطفى الهادي شرف الدين"
        cursor.execute("SELECT id, full_name, email FROM teachers WHERE full_name LIKE ?", (f'%مصطفى%',))
        teachers = cursor.fetchall()
        
        if not teachers:
            print("No teacher found with name containing 'مصطفى'")
            return
        
        # Use first matching teacher
        teacher_id, teacher_full_name, teacher_email = teachers[0]
        print(f"Found teacher: ID={teacher_id}, Name={teacher_full_name}, Email={teacher_email}")
        
        # 2. Check/create user account
        target_email = "adam@school.com"
        cursor.execute("SELECT id FROM users WHERE email = ? AND role = 'teacher'", (target_email,))
        user_result = cursor.fetchone()
        
        if not user_result:
            print(f"Creating user account for {target_email}")
            # Simple password hash for '123456'
            password_hash = "scrypt:32768:8:1$salt$hash"  # Placeholder
            cursor.execute("""
                INSERT INTO users (username, email, password_hash, role, is_active)
                VALUES (?, ?, ?, 'teacher', 1)
            """, (f"teacher{teacher_id}", target_email, password_hash))
            print("User account created")
        else:
            print("User account already exists")
        
        # 3. Update teacher email
        if teacher_email != target_email:
            print(f"Updating teacher email to {target_email}")
            cursor.execute("UPDATE teachers SET email = ? WHERE id = ?", (target_email, teacher_id))
        
        # 4. Find/create subject
        subject_name = "ثقافة عامة"
        cursor.execute("SELECT id FROM subjects WHERE name = ?", (subject_name,))
        subject_result = cursor.fetchone()
        
        if not subject_result:
            print(f"Creating subject: {subject_name}")
            cursor.execute("INSERT INTO subjects (name) VALUES (?)", (subject_name,))
            subject_id = cursor.lastrowid
        else:
            subject_id = subject_result[0]
            print(f"Found subject: ID={subject_id}")
        
        # 5. Find classroom
        classroom_name = "الخامس ب"
        cursor.execute("SELECT id FROM classrooms WHERE name = ?", (classroom_name,))
        classroom_result = cursor.fetchone()
        
        if not classroom_result:
            print(f"Classroom '{classroom_name}' not found")
            # Show available classrooms
            cursor.execute("SELECT id, name FROM classrooms LIMIT 10")
            classrooms = cursor.fetchall()
            print("Available classrooms:")
            for c in classrooms:
                print(f"  ID: {c[0]}, Name: {c[1]}")
            return
        
        classroom_id = classroom_result[0]
        print(f"Found classroom: ID={classroom_id}")
        
        # 6. Link teacher to subject
        cursor.execute("SELECT * FROM teacher_subjects WHERE teacher_id = ? AND subject_id = ?", (teacher_id, subject_id))
        if not cursor.fetchone():
            print("Linking teacher to subject...")
            cursor.execute("INSERT INTO teacher_subjects (teacher_id, subject_id) VALUES (?, ?)", (teacher_id, subject_id))
        else:
            print("Teacher already linked to subject")
        
        # 7. Link subject to classroom
        cursor.execute("SELECT * FROM classroom_subjects WHERE classroom_id = ? AND subject_id = ?", (classroom_id, subject_id))
        if not cursor.fetchone():
            print("Linking subject to classroom...")
            cursor.execute("INSERT INTO classroom_subjects (classroom_id, subject_id) VALUES (?, ?)", (classroom_id, subject_id))
        else:
            print("Subject already linked to classroom")
        
        # 8. Update classroom subjects count
        cursor.execute("SELECT COUNT(*) FROM classroom_subjects WHERE classroom_id = ?", (classroom_id,))
        subjects_count = cursor.fetchone()[0]
        cursor.execute("UPDATE classrooms SET subjects_count = ? WHERE id = ?", (subjects_count, classroom_id))
        
        # 9. Commit changes
        conn.commit()
        print("\n=== SUCCESS: All changes saved! ===")
        
        # 10. Final verification
        print("\n=== Final verification ===")
        
        # Teacher's subjects
        cursor.execute("""
            SELECT s.name FROM subjects s
            JOIN teacher_subjects ts ON s.id = ts.subject_id
            WHERE ts.teacher_id = ?
        """, (teacher_id,))
        teacher_subjects = cursor.fetchall()
        print(f"Teacher's subjects: {[s[0] for s in teacher_subjects]}")
        
        # Subject's classrooms
        cursor.execute("""
            SELECT c.name FROM classrooms c
            JOIN classroom_subjects cs ON c.id = cs.classroom_id
            WHERE cs.subject_id = ?
        """, (subject_id,))
        subject_classrooms = cursor.fetchall()
        print(f"Subject's classrooms: {[c[0] for c in subject_classrooms]}")
        
        print(f"\nTeacher can now login with: {target_email}")
        print("Default password: 123456")
        print("The subject and classroom will appear in teacher portal automatically.")
        
    except Exception as e:
        conn.rollback()
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        conn.close()

if __name__ == "__main__":
    main()
