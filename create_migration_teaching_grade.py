#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from sqlalchemy import text

def add_teaching_grade_column():
    app = create_app()
    
    with app.app_context():
        try:
            # Check if column exists
            with db.engine.connect() as connection:
                result = connection.execute(text("PRAGMA table_info(teachers)"))
                columns = [row[1] for row in result.fetchall()]
                
                if 'teaching_grade' not in columns:
                    print("Adding teaching_grade column...")
                    connection.execute(text("ALTER TABLE teachers ADD COLUMN teaching_grade VARCHAR(20)"))
                    connection.commit()
                    print("teaching_grade column added successfully")
                else:
                    print("teaching_grade column already exists")
                    
        except Exception as e:
            print(f"Error adding column: {e}")

if __name__ == "__main__":
    add_teaching_grade_column()
