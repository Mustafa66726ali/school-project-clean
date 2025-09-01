#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from app import create_app, db
from sqlalchemy import text
from datetime import datetime

app = create_app()

def create_simple_test_expenses():
    """إنشاء بيانات تجريبية بسيطة للمصروفات"""
    with app.app_context():
        try:
            # حذف البيانات القديمة
            with db.engine.connect() as conn:
                conn.execute(text("DELETE FROM expenses"))
                conn.commit()
                print("Old data deleted.")
                
                # إدراج بيانات تجريبية متنوعة
                test_data = [
                    ("Meals", "وجبات", 120000, "School Cafeteria", "Student meals", "Monthly cafeteria expenses"),
                    ("Stationery", "قرطاسية", 15000, "Al-Andalus Bookstore", "School supplies", "Pens, notebooks, papers"),
                    ("Events", "فعاليات", 25000, "Creative Events Co", "Graduation ceremony", "Decoration, catering, photography"),
                    ("Operations", "تشغيلية", 8000, "Saudi Electricity Co", "January electricity bill", "Bill #123456789"),
                    ("Zakat", "زكاة", 50000, "Charity Association", "School money zakat", "Transferred to approved charity"),
                    ("Taxes", "ضرائب", 12000, "ZATCA", "VAT Q1", "Tax return #TAX2024Q1"),
                    ("Maintenance", "صيانة", 18000, "Advanced Tech Co", "Computer maintenance", "Software updates and repairs"),
                    ("Donations", "تبرعات", 30000, "Orphan Care Society", "Monthly orphan donation", "From school and teachers"),
                    ("Awards", "جوائز", 10000, "Student Affairs", "Excellence awards", "Cash and material awards")
                ]
                
                for name, category, amount, recipient, reason, notes in test_data:
                    conn.execute(text("""
                        INSERT INTO expenses (name, category, amount, recipient_name, reason, notes, expense_date, created_at, description)
                        VALUES (:name, :category, :amount, :recipient, :reason, :notes, :expense_date, :created_at, :description)
                    """), {
                        'name': name,
                        'category': category,
                        'amount': amount,
                        'recipient': recipient,
                        'reason': reason,
                        'notes': notes,
                        'expense_date': datetime.now(),
                        'created_at': datetime.now(),
                        'description': reason
                    })
                    print(f"Added: {name} - {amount:,} EGP")
                
                conn.commit()
                print(f"\nSuccessfully created {len(test_data)} test expenses!")
                
                # عرض إجمالي المصروفات
                total_amount = sum(item[2] for item in test_data)
                print(f"Total: {total_amount:,} EGP ({total_amount/1000:,.0f} thousand EGP)")
                
        except Exception as e:
            print(f"Error: {e}")
            db.session.rollback()

if __name__ == "__main__":
    print("Creating test expenses...")
    create_simple_test_expenses()
    print("Done.")
