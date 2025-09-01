#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from app import create_app, db
from sqlalchemy import text

app = create_app()

def update_expense_table():
    """تحديث جدول المصروفات لإضافة الحقول الجديدة"""
    with app.app_context():
        try:
            # Check if table exists
            with db.engine.connect() as conn:
                result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='expenses'"))
                if not result.fetchone():
                    print("Expenses table not found, creating...")
                    db.create_all()
                    print("All tables created successfully.")
                    return
            
            # Check for new columns
            columns_to_add = [
                ('name', 'VARCHAR(200)'),
                ('recipient_name', 'VARCHAR(200)'),
                ('reason', 'VARCHAR(500)'),
                ('notes', 'TEXT')
            ]
            
            with db.engine.connect() as conn:
                for column_name, column_type in columns_to_add:
                    try:
                        # Try to add column
                        conn.execute(text(f"ALTER TABLE expenses ADD COLUMN {column_name} {column_type}"))
                        conn.commit()
                        print(f"Added column {column_name} successfully.")
                    except Exception as e:
                        if "duplicate column name" in str(e).lower():
                            print(f"Column {column_name} already exists.")
                        else:
                            print(f"Error adding column {column_name}: {e}")
            
            # Update existing data if any
            try:
                with db.engine.connect() as conn:
                    # Check for existing data
                    result = conn.execute(text("SELECT COUNT(*) FROM expenses"))
                    count = result.fetchone()[0]
                    
                    if count > 0:
                        print(f"Found {count} existing expenses.")
                        # Update empty data with default values
                        conn.execute(text("""
                            UPDATE expenses 
                            SET name = COALESCE(name, description, 'مصروف غير محدد'),
                                recipient_name = COALESCE(recipient_name, 'غير محدد'),
                                reason = COALESCE(reason, description, 'غير محدد'),
                                notes = COALESCE(notes, '')
                            WHERE name IS NULL OR recipient_name IS NULL OR reason IS NULL
                        """))
                        conn.commit()
                        print("Updated existing data with default values.")
                    else:
                        print("No data found in expenses table.")
                        
            except Exception as e:
                print(f"Error updating data: {e}")
            
            print("Expense table updated successfully!")
            
        except Exception as e:
            print(f"General error updating expense table: {e}")
            db.session.rollback()

if __name__ == "__main__":
    print("Starting expense table update...")
    update_expense_table()
    print("Expense table update completed.")
