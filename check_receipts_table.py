from app import create_app, db
from sqlalchemy import inspect

app = create_app()

if __name__ == "__main__":
    with app.app_context():
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        print("Tables in the database:")
        for t in tables:
            print(f"- {t}")
        if 'receipts' in tables:
            print("\n✅ Table 'receipts' exists.")
        else:
            print("\n❌ Table 'receipts' does NOT exist!")
