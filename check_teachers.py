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
        cursor.execute("SELECT id, full_name, email FROM teachers LIMIT 10")
        teachers = cursor.fetchall()
        
        print(f"Found {len(teachers)} teachers:")
        for t in teachers:
            print(f"ID: {t[0]}, Name: {t[1]}, Email: {t[2]}")
        
        print("\nChecking subjects...")
        cursor.execute("SELECT id, name FROM subjects LIMIT 10")
        subjects = cursor.fetchall()
        
        print(f"Found {len(subjects)} subjects:")
        for s in subjects:
            print(f"ID: {s[0]}, Name: {s[1]}")
        
        print("\nChecking classrooms...")
        cursor.execute("SELECT id, name FROM classrooms LIMIT 10")
        classrooms = cursor.fetchall()
        
        print(f"Found {len(classrooms)} classrooms:")
        for c in classrooms:
            print(f"ID: {c[0]}, Name: {c[1]}")
        
    except Exception as e:
        print(f"Error: {e}")
    
    finally:
        conn.close()

if __name__ == "__main__":
    main()
