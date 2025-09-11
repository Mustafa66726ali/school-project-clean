# -*- coding: utf-8 -*-
"""
دمج رؤوس Alembic المتعددة ثم الترقية إلى أحدث نسخة داخل سياق التطبيق.
"""
import os, sys
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import create_app
from alembic import command
from alembic.config import Config


def main():
    app = create_app()
    with app.app_context():
        # إعداد كائن إعدادات Alembic
        # استخدم ملف alembic.ini في جذر المشروع لأنه يحتوي على script_location الصحيح
        alembic_ini = os.path.join(PROJECT_ROOT, 'alembic.ini')
        cfg = Config(alembic_ini)
        # دمج جميع الرؤوس في رأس واحد
        try:
            command.merge(cfg, revisions='heads', message='Auto-merge heads before upgrade')
            print('Merge heads created successfully.')
        except Exception as e:
            print('Merge heads note:', str(e))
        # ترقية لآخر نسخة
        command.upgrade(cfg, 'head')
        print('Alembic upgrade completed successfully.')


if __name__ == '__main__':
    main()
