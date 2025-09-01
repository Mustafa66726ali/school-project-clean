import os
import sys
import json
from app import create_app, db
from app.models import Timetable

def migrate_old_timetable_data():
    app = create_app()
    with app.app_context():
        timetables = Timetable.query.all()
        migrated = 0
        for tt in timetables:
            # إذا كان هناك بيانات JSON في name
            if tt.name and '{' in tt.name:
                try:
                    json_start = tt.name.find('{')
                    data = json.loads(tt.name[json_start:])
                    schedule = data.get('schedule', {})
                    period_times = data.get('period_times', {})
                    tt.schedule = json.dumps(schedule, ensure_ascii=False)
                    tt.period_times = json.dumps(period_times, ensure_ascii=False)
                    # احذف JSON من الاسم ليبقى الاسم فقط واضحًا
                    tt.name = tt.name[:json_start].strip(' -')
                    migrated += 1
                except Exception as e:
                    print(f"خطأ في الجدول ID={tt.id}: {e}")
        db.session.commit()
        print(f"تم ترحيل بيانات {migrated} جدول بنجاح.")

if __name__ == "__main__":
    migrate_old_timetable_data()
