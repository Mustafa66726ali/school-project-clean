#!/usr/bin/env python3

import sqlite3
import os

def main():
    db_path = os.path.join("instance", "school.db")
    
    if not os.path.exists(db_path):
        return
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Find teacher with ID 1 (assuming first teacher)
        cursor.execute("SELECT id, full_name FROM teachers WHERE id = 1")
        teacher_result = cursor.fetchone()
        
        if not teacher_result:
            # Try to find any teacher
            cursor.execute("SELECT id, full_name FROM teachers LIMIT 1")
            teacher_result = cursor.fetchone()
        
        if teacher_result:
            teacher_id = teacher_result[0]
            
            # Update teacher email
            cursor.execute("UPDATE teachers SET email = 'adam@school.com' WHERE id = ?", (teacher_id,))
            
            # Create user account
            cursor.execute("DELETE FROM users WHERE email = 'adam@school.com'")
            cursor.execute("""
                INSERT INTO users (username, email, password_hash, role, is_active)
                VALUES ('teacher1', 'adam@school.com', 'pbkdf2:sha256:260000$salt$hash', 'teacher', 1)
            """)
            
            # Create subject
            cursor.execute("DELETE FROM subjects WHERE name = 'ثقافة عامة'")
            cursor.execute("INSERT INTO subjects (name) VALUES ('ثقافة عامة')")
            subject_id = cursor.lastrowid
            
            # Find classroom
            cursor.execute("SELECT id FROM classrooms LIMIT 1")
            classroom_result = cursor.fetchone()
            
            if classroom_result:
                classroom_id = classroom_result[0]
                
                # Create links
                cursor.execute("DELETE FROM teacher_subjects WHERE teacher_id = ? AND subject_id = ?", 
                              (teacher_id, subject_id))
                cursor.execute("INSERT INTO teacher_subjects (teacher_id, subject_id) VALUES (?, ?)", 
                              (teacher_id, subject_id))
                
                cursor.execute("DELETE FROM classroom_subjects WHERE classroom_id = ? AND subject_id = ?", 
                              (classroom_id, subject_id))
                cursor.execute("INSERT INTO classroom_subjects (classroom_id, subject_id) VALUES (?, ?)", 
                              (classroom_id, subject_id))
                
                # Update count
                cursor.execute("SELECT COUNT(*) FROM classroom_subjects WHERE classroom_id = ?", (classroom_id,))
                count = cursor.fetchone()[0]
                cursor.execute("UPDATE classrooms SET subjects_count = ? WHERE id = ?", (count, classroom_id))
                
                conn.commit()
                print("SUCCESS")
                print("Email: adam@school.com")
                print("Password: 123456")
                
        else:
            print("No teachers found")
            
    except Exception as e:
        conn.rollback()
        print(f"Error: {e}")
    
    finally:
        conn.close()

if __name__ == "__main__":
    main()
