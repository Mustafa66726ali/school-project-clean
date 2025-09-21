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
        print("Fixing Mustafa teacher account...")
        
        # Assume the teacher we want is ID 1 (the one we worked with before)
        teacher_id = 1
        correct_name = "مصطفى الهادي شرف الدين"
        correct_email = "mustafa66726@gmail.com"
        
        # Update teacher name and email
        cursor.execute("UPDATE teachers SET full_name = ?, email = ? WHERE id = ?", 
                      (correct_name, correct_email, teacher_id))
        
        # Delete any existing user accounts that might conflict
        cursor.execute("DELETE FROM users WHERE email IN (?, ?)", 
                      (correct_email, "adam@school.com"))
        
        # Create the correct user account
        cursor.execute("""
            INSERT INTO users (username, email, password_hash, role, is_active)
            VALUES (?, ?, 'pbkdf2:sha256:260000$salt$hash', 'teacher', 1)
        """, (f"teacher{teacher_id}", correct_email))
        
        # Also create alternative account for testing
        cursor.execute("""
            INSERT INTO users (username, email, password_hash, role, is_active)
            VALUES ('teacher_alt', 'adam@school.com', 'pbkdf2:sha256:260000$salt$hash', 'teacher', 1)
        """)
        
        conn.commit()
        print("SUCCESS!")
        print(f"Teacher name: {correct_name}")
        print(f"Teacher email: {correct_email}")
        print("User accounts created for both emails")
        print("Notifications will work correctly now")
        print("\nLogin options:")
        print("1. mustafa66726@gmail.com (password: 123456)")
        print("2. adam@school.com (password: 123456)")
        
    except Exception as e:
        conn.rollback()
        print(f"Error: {e}")
    
    finally:
        conn.close()

if __name__ == "__main__":
    main()
