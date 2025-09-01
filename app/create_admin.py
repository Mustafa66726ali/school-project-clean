import os
from dotenv import load_dotenv
from sqlalchemy import text

from app import create_app, db
from app.models.user import User

# تحميل متغيرات البيئة من .env
load_dotenv()

# قراءة بيانات الأدمن من البيئة مع قيم افتراضية مناسبة
ADMIN_EMAIL = os.getenv('ADMIN_EMAIL', 'admin@school.com')
ADMIN_USERNAME = os.getenv('ADMIN_USERNAME', 'admin')
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'admin1234')

app = create_app()

with app.app_context():
    # توسيع عمود كلمة المرور في PostgreSQL إذا كان أقصر من 512 لتجنّب تجاوز الطول
    try:
        eng = db.engine
        if eng.url.get_backend_name().startswith('postgresql'):
            with eng.connect() as conn:
                res = conn.execute(text(
                    """
                    SELECT character_maximum_length
                    FROM information_schema.columns
                    WHERE table_name = 'users' AND column_name = 'password_hash'
                    """
                ))
                maxlen = res.scalar()
                if maxlen is not None and maxlen < 512:
                    conn.execute(text("ALTER TABLE users ALTER COLUMN password_hash TYPE VARCHAR(512)"))
                    conn.commit()
                    print('[create_admin] تم توسيع users.password_hash إلى VARCHAR(512)')
    except Exception as e:
        print('[create_admin] تحذير: تعذّر فحص/توسيع عمود password_hash:', e)

    # إنشاء حساب المدير إن لم يكن موجودًا
    if not User.query.filter_by(email=ADMIN_EMAIL).first():
        admin = User(
            username=ADMIN_USERNAME,
            email=ADMIN_EMAIL,
            role='admin',
            is_active=True
        )
        admin.set_password(ADMIN_PASSWORD)
        db.session.add(admin)
        db.session.commit()
        print('تم إنشاء حساب المدير بنجاح:', ADMIN_EMAIL)
    else:
        print('حساب المدير موجود بالفعل:', ADMIN_EMAIL)
