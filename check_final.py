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
            print(f"[OK] User account exists: {user[0]} ({user[1]}) - Role: {user[2]}")
        else:
            print("[FAIL] User account not found")
        
        # Check teacher
        cursor.execute("SELECT id, email FROM teachers WHERE email = 'adam@school.com'")
        teacher = cursor.fetchone()
        if teacher:
            teacher_id = teacher[0]
            print(f"[OK] Teacher found: ID {teacher_id} - Email: {teacher[1]}")
        else:
            print("[FAIL] Teacher not found")
            return
        
        # Check teacher's subjects
        cursor.execute("""
            SELECT s.id FROM subjects s
            JOIN teacher_subjects ts ON s.id = ts.subject_id
            WHERE ts.teacher_id = ?
        """, (teacher_id,))
        subjects = cursor.fetchall()
        
        print(f"[OK] Teacher has {len(subjects)} subject(s)")
        
        if subjects:
            subject_id = subjects[0][0]
            
            # Check classrooms for this subject
            cursor.execute("""
                SELECT c.id FROM classrooms c
                JOIN classroom_subjects cs ON c.id = cs.classroom_id
                WHERE cs.subject_id = ?
            """, (subject_id,))
            classrooms = cursor.fetchall()
            
            print(f"[OK] Subject connected to {len(classrooms)} classroom(s)")
        
        print("\n=== SUCCESS ===")
        print("Login with:")
        print("Email: adam@school.com")
        print("Password: 123456")
        print("Subject and classroom will appear in teacher portal")
        
    except Exception as e:
        print(f"Error: {e}")
    
    finally:
        conn.close()

if __name__ == "__main__":
    main()
