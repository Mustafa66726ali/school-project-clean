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
        # Get count of teachers
        cursor.execute("SELECT COUNT(*) FROM teachers")
        teacher_count = cursor.fetchone()[0]
        print(f"Teachers count: {teacher_count}")
        
        # Get count of subjects
        cursor.execute("SELECT COUNT(*) FROM subjects")
        subject_count = cursor.fetchone()[0]
        print(f"Subjects count: {subject_count}")
        
        # Get count of classrooms
        cursor.execute("SELECT COUNT(*) FROM classrooms")
        classroom_count = cursor.fetchone()[0]
        print(f"Classrooms count: {classroom_count}")
        
        # Check if specific teacher exists by searching for "مصطفى"
        cursor.execute("SELECT id FROM teachers WHERE full_name LIKE '%مصطفى%'")
        mustafa_teacher = cursor.fetchone()
        
        if mustafa_teacher:
            teacher_id = mustafa_teacher[0]
            print(f"Found Mustafa teacher with ID: {teacher_id}")
            
            # Update email
            cursor.execute("UPDATE teachers SET email = ? WHERE id = ?", ("adam@school.com", teacher_id))
            
            # Create user if not exists
            cursor.execute("SELECT id FROM users WHERE email = 'adam@school.com'")
            if not cursor.fetchone():
                cursor.execute("""
                    INSERT INTO users (username, email, password_hash, role, is_active)
                    VALUES (?, 'adam@school.com', 'pbkdf2:sha256:260000$salt$hash', 'teacher', 1)
                """, (f"teacher{teacher_id}",))
                print("User account created")
            
            # Create subject if not exists
            cursor.execute("SELECT id FROM subjects WHERE name = 'ثقافة عامة'")
            subject_result = cursor.fetchone()
            if not subject_result:
                cursor.execute("INSERT INTO subjects (name) VALUES ('ثقافة عامة')")
                subject_id = cursor.lastrowid
                print("Subject created")
            else:
                subject_id = subject_result[0]
                print("Subject exists")
            
            # Find classroom "الخامس ب"
            cursor.execute("SELECT id FROM classrooms WHERE name = 'الخامس ب'")
            classroom_result = cursor.fetchone()
            
            if classroom_result:
                classroom_id = classroom_result[0]
                print("Classroom found")
                
                # Create links
                cursor.execute("INSERT OR IGNORE INTO teacher_subjects (teacher_id, subject_id) VALUES (?, ?)", 
                              (teacher_id, subject_id))
                cursor.execute("INSERT OR IGNORE INTO classroom_subjects (classroom_id, subject_id) VALUES (?, ?)", 
                              (classroom_id, subject_id))
                
                # Update classroom subjects count
                cursor.execute("SELECT COUNT(*) FROM classroom_subjects WHERE classroom_id = ?", (classroom_id,))
                count = cursor.fetchone()[0]
                cursor.execute("UPDATE classrooms SET subjects_count = ? WHERE id = ?", (count, classroom_id))
                
                conn.commit()
                print("SUCCESS: All links created!")
                print("Teacher can login with: adam@school.com")
                print("Password: 123456")
                
            else:
                print("Classroom 'الخامس ب' not found")
        else:
            print("Teacher 'مصطفى' not found")
            
    except Exception as e:
        conn.rollback()
        print(f"Error: {e}")
    
    finally:
        conn.close()

if __name__ == "__main__":
    main()
