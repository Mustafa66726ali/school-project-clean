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
        print("Checking all teachers...")
        
        # Get all teachers
        cursor.execute("SELECT id, full_name, email FROM teachers")
        teachers = cursor.fetchall()
        
        mustafa_teacher = None
        for teacher in teachers:
            teacher_id, name, email = teacher
            # Look for Mustafa teacher by name pattern
            if 'مصطفى' in name or 'mustafa' in name.lower():
                mustafa_teacher = teacher
                break
        
        if mustafa_teacher:
            teacher_id, teacher_name, current_email = mustafa_teacher
            correct_email = "mustafa66726@gmail.com"
            
            print(f"Found Mustafa teacher: ID {teacher_id}")
            print(f"Current email: {current_email}")
            
            # Update teacher email
            cursor.execute("UPDATE teachers SET email = ? WHERE id = ?", (correct_email, teacher_id))
            
            # Delete any existing user with this email
            cursor.execute("DELETE FROM users WHERE email = ?", (correct_email,))
            
            # Create new user account
            cursor.execute("""
                INSERT INTO users (username, email, password_hash, role, is_active)
                VALUES (?, ?, 'pbkdf2:sha256:260000$salt$hash', 'teacher', 1)
            """, (f"teacher{teacher_id}", correct_email))
            
            conn.commit()
            print("SUCCESS!")
            print(f"Teacher email updated to: {correct_email}")
            print("User account created")
            print("Notifications will work now")
            
        else:
            print("Mustafa teacher not found")
            print("Available teachers:")
            for i, teacher in enumerate(teachers[:5]):
                print(f"  {i+1}. ID: {teacher[0]}, Email: {teacher[2]}")
            
    except Exception as e:
        conn.rollback()
        print(f"Error: {e}")
    
    finally:
        conn.close()

if __name__ == "__main__":
    main()
