from app import create_app, db

app = create_app()

if __name__ == "__main__":
    with app.app_context():
        # إنشاء الجداول الناقصة فقط (SQLAlchemy لن يعيد إنشاء الجداول الموجودة)
        db.create_all()
        # Done without printing non-ASCII to avoid Windows console encoding issues
