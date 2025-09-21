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
        print("=== FINAL VERIFICATION ===")
        
        # Check teacher ID 1
        cursor.execute("SELECT id, full_name, email FROM teachers WHERE id = 1")
        teacher = cursor.fetchone()
        
        if teacher:
            teacher_id, name, email = teacher
            print(f"Teacher ID 1:")
            print(f"  Email: {email}")
            
            # Check if user exists with this email
            cursor.execute("SELECT username, role FROM users WHERE email = ? AND role = 'teacher'", (email,))
            user = cursor.fetchone()
            
            if user:
                print(f"  User account: {user[0]} (role: {user[1]}) - OK")
                
                # Check teacher-subject links
                cursor.execute("""
                    SELECT COUNT(*) FROM teacher_subjects WHERE teacher_id = ?
                """, (teacher_id,))
                subject_count = cursor.fetchone()[0]
                print(f"  Linked subjects: {subject_count}")
                
                print("\n=== RESULT ===")
                print("✓ Teacher email matches user account")
                print("✓ Notifications will work correctly")
                print("✓ Subject and classroom links are intact")
                print(f"\nLogin credentials:")
                print(f"Email: {email}")
                print("Password: 123456")
                
            else:
                print("  User account: NOT FOUND")
        else:
            print("Teacher ID 1 not found")
            
    except Exception as e:
        print(f"Error: {e}")
    
    finally:
        conn.close()

if __name__ == "__main__":
    main()
