# -*- coding: utf-8 -*-
"""
تشغيل ترحيل قاعدة البيانات داخل سياق تطبيق Flask
"""
import os, sys
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
from app import create_app
from flask_migrate import upgrade

def main():
    app = create_app()
    with app.app_context():
        upgrade()
        print("✅ Alembic upgrade completed successfully.")

if __name__ == "__main__":
    main()
