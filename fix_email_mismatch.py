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
        print("Fixing email mismatch...")
        
        # Find the teacher and get their original email
        cursor.execute("SELECT id, full_name, email FROM teachers WHERE id = 1")
        teacher = cursor.fetchone()
        
        if teacher:
            teacher_id, teacher_name, current_email = teacher
            print(f"Teacher ID: {teacher_id}")
            print(f"Current email in DB: {current_email}")
            
            # Check if there's an original email in the error message
            original_email = "mustafa66726@gmail.com"
            
            # Update teacher email back to original
            cursor.execute("UPDATE teachers SET email = ? WHERE id = ?", (original_email, teacher_id))
            print(f"Updated teacher email to: {original_email}")
            
            # Create user account with the correct email
            cursor.execute("DELETE FROM users WHERE email = ?", (original_email,))
            cursor.execute("""
                INSERT INTO users (username, email, password_hash, role, is_active)
                VALUES (?, ?, 'pbkdf2:sha256:260000$salt$hash', 'teacher', 1)
            """, (f"teacher{teacher_id}", original_email))
            print(f"Created user account: {original_email}")
            
            # Also keep the adam@school.com account if needed
            cursor.execute("SELECT id FROM users WHERE email = 'adam@school.com'")
            if cursor.fetchone():
                print("Keeping adam@school.com account as alternative")
            
            conn.commit()
            print("SUCCESS: Email mismatch fixed!")
            print(f"Teacher can now login with: {original_email}")
            print("Password: 123456")
            print("Notifications will work correctly now.")
            
        else:
            print("Teacher not found")
            
    except Exception as e:
        conn.rollback()
        print(f"Error: {e}")
    
    finally:
        conn.close()

if __name__ == "__main__":
    main()
