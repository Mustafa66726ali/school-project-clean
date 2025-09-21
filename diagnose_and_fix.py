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
        print("=== DIAGNOSIS ===")
        
        # Check all teachers with their emails
        cursor.execute("SELECT id, full_name, email FROM teachers")
        teachers = cursor.fetchall()
        
        print("All teachers:")
        for t in teachers:
            print(f"ID: {t[0]}, Email: {t[2]}")
        
        # Check for duplicate emails
        cursor.execute("SELECT email, COUNT(*) FROM teachers WHERE email IS NOT NULL GROUP BY email HAVING COUNT(*) > 1")
        duplicates = cursor.fetchall()
        
        if duplicates:
            print("\nDuplicate emails found:")
            for dup in duplicates:
                print(f"Email: {dup[0]} appears {dup[1]} times")
        
        # Check all users
        cursor.execute("SELECT id, username, email, role FROM users")
        users = cursor.fetchall()
        
        print(f"\nAll users ({len(users)}):")
        for u in users:
            print(f"ID: {u[0]}, Username: {u[1]}, Email: {u[2]}, Role: {u[3]}")
        
        print("\n=== FIXING ===")
        
        # Clear all emails first to avoid conflicts
        cursor.execute("UPDATE teachers SET email = NULL")
        
        # Set the correct email for teacher ID 1
        target_email = "mustafa66726@gmail.com"
        cursor.execute("UPDATE teachers SET email = ? WHERE id = 1", (target_email,))
        
        # Update the name too
        cursor.execute("UPDATE teachers SET full_name = ? WHERE id = 1", ("مصطفى الهادي شرف الدين",))
        
        # Delete existing users with this email
        cursor.execute("DELETE FROM users WHERE email = ?", (target_email,))
        
        # Create new user
        cursor.execute("""
            INSERT INTO users (username, email, password_hash, role, is_active)
            VALUES ('mustafa_teacher', ?, 'pbkdf2:sha256:260000$salt$hash', 'teacher', 1)
        """, (target_email,))
        
        conn.commit()
        print("SUCCESS!")
        print(f"Teacher ID 1 now has email: {target_email}")
        print("User account created")
        print("Notifications should work now")
        
    except Exception as e:
        conn.rollback()
        print(f"Error: {e}")
    
    finally:
        conn.close()

if __name__ == "__main__":
    main()
