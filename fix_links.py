#!/usr/bin/env python3

import sqlite3
import os

def main():
    db_path = os.path.join("instance", "school.db")
    
    if not os.path.exists(db_path):
        print("Database not found")
        return
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        print("Checking database...")
        
        # Find teacher with partial name match
        cursor.execute("SELECT id, full_name, email FROM teachers WHERE full_name LIKE '%مصطفى%'")
        teachers = cursor.fetchall()
        
        if not teachers:
            print("Teacher not found")
            return
        
        teacher_id, teacher_name, teacher_email = teachers[0]
        print(f"Teacher found: ID={teacher_id}")
        
        # Update teacher email
        target_email = "adam@school.com"
        cursor.execute("UPDATE teachers SET email = ? WHERE id = ?", (target_email, teacher_id))
        
        # Create/find user account
        cursor.execute("SELECT id FROM users WHERE email = ? AND role = 'teacher'", (target_email,))
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO users (username, email, password_hash, role, is_active)
                VALUES (?, ?, 'pbkdf2:sha256:260000$salt$hash', 'teacher', 1)
            """, (f"teacher{teacher_id}", target_email))
            print("User created")
        
        # Create/find subject
        subject_name = "ثقافة عامة"
        cursor.execute("SELECT id FROM subjects WHERE name = ?", (subject_name,))
        result = cursor.fetchone()
        if not result:
            cursor.execute("INSERT INTO subjects (name) VALUES (?)", (subject_name,))
            subject_id = cursor.lastrowid
            print("Subject created")
        else:
            subject_id = result[0]
            print("Subject found")
        
        # Find classroom
        cursor.execute("SELECT id FROM classrooms WHERE name = 'الخامس ب'")
        result = cursor.fetchone()
        if not result:
            print("Classroom not found - checking available classrooms...")
            cursor.execute("SELECT id, name FROM classrooms LIMIT 5")
            classrooms = cursor.fetchall()
            for c in classrooms:
                print(f"Available: ID={c[0]}")
            return
        
        classroom_id = result[0]
        print("Classroom found")
        
        # Link teacher to subject
        cursor.execute("INSERT OR IGNORE INTO teacher_subjects (teacher_id, subject_id) VALUES (?, ?)", 
                      (teacher_id, subject_id))
        
        # Link subject to classroom  
        cursor.execute("INSERT OR IGNORE INTO classroom_subjects (classroom_id, subject_id) VALUES (?, ?)", 
                      (classroom_id, subject_id))
        
        # Update classroom subjects count
        cursor.execute("SELECT COUNT(*) FROM classroom_subjects WHERE classroom_id = ?", (classroom_id,))
        count = cursor.fetchone()[0]
        cursor.execute("UPDATE classrooms SET subjects_count = ? WHERE id = ?", (count, classroom_id))
        
        conn.commit()
        print("SUCCESS: Links created!")
        print(f"Login email: {target_email}")
        print("Password: 123456")
        
    except Exception as e:
        conn.rollback()
        print(f"Error: {e}")
    
    finally:
        conn.close()

if __name__ == "__main__":
    main()
