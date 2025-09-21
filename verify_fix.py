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
        print("=== VERIFICATION RESULTS ===")
        
        # Check user account
        cursor.execute("SELECT username, email, role FROM users WHERE email = 'adam@school.com'")
        user = cursor.fetchone()
        if user:
            print(f"✓ User account exists: {user[0]} ({user[1]}) - Role: {user[2]}")
        else:
            print("✗ User account not found")
        
        # Check teacher
        cursor.execute("SELECT id, full_name, email FROM teachers WHERE email = 'adam@school.com'")
        teacher = cursor.fetchone()
        if teacher:
            teacher_id = teacher[0]
            print(f"✓ Teacher found: ID {teacher_id} - Email: {teacher[2]}")
        else:
            print("✗ Teacher not found")
            return
        
        # Check teacher's subjects
        cursor.execute("""
            SELECT s.id, s.name FROM subjects s
            JOIN teacher_subjects ts ON s.id = ts.subject_id
            WHERE ts.teacher_id = ?
        """, (teacher_id,))
        subjects = cursor.fetchall()
        
        print(f"✓ Teacher has {len(subjects)} subject(s):")
        for s in subjects:
            print(f"  - Subject ID {s[0]}: {s[1]}")
            
            # Check classrooms for this subject
            cursor.execute("""
                SELECT c.id, c.name FROM classrooms c
                JOIN classroom_subjects cs ON c.id = cs.classroom_id
                WHERE cs.subject_id = ?
            """, (s[0],))
            classrooms = cursor.fetchall()
            
            print(f"    Connected to {len(classrooms)} classroom(s):")
            for c in classrooms:
                print(f"    - Classroom ID {c[0]}: {c[1]}")
        
        print("\n=== LOGIN INSTRUCTIONS ===")
        print("1. Go to teacher portal login page")
        print("2. Email: adam@school.com")
        print("3. Password: 123456")
        print("4. Check 'My Subjects' and 'My Classes' sections")
        print("5. The subject and classroom should appear automatically")
        
    except Exception as e:
        print(f"Error: {e}")
    
    finally:
        conn.close()

if __name__ == "__main__":
    main()
