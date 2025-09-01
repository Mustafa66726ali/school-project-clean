from app import create_app, db
app = create_app()
from sqlalchemy import Table, Column, Integer, ForeignKey, MetaData

with app.app_context():
    # 1. إنشاء جدول الربط إذا لم يكن موجوداً
    connection = db.engine.connect()
    metadata = MetaData()
    metadata.reflect(bind=db.engine)
    if 'teacher_subjects' not in metadata.tables:
        teacher_subjects = Table(
            'teacher_subjects', metadata,
            Column('teacher_id', Integer, ForeignKey('teachers.id'), primary_key=True),
            Column('subject_id', Integer, ForeignKey('subjects.id'), primary_key=True)
        )
        teacher_subjects.create(db.engine)
        print("تم إنشاء جدول الربط teacher_subjects بنجاح.")
    else:
        print("جدول الربط teacher_subjects موجود مسبقاً.")

    # 2. حذف عمود teacher_id من جدول subjects إذا كان موجوداً
    try:
        db.engine.execute('ALTER TABLE subjects DROP COLUMN teacher_id')
        print("تم حذف العمود teacher_id من جدول subjects.")
    except Exception as e:
        print("لم يتم حذف العمود teacher_id (قد يكون غير موجود أو قاعدة البيانات SQLite):", e)
