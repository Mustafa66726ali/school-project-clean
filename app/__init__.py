import os
from flask import Flask
from urllib.parse import urlparse
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from dotenv import load_dotenv
from sqlalchemy import inspect
try:
    # Alembic is optional; import if available for auto-migrate block below
    from alembic import command as alembic_command
    from alembic.config import Config as AlembicConfig
except Exception:
    alembic_command = None
    AlembicConfig = None

# تحميل متغيرات البيئة
load_dotenv()

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()

def create_app():
    app = Flask(__name__, instance_relative_config=True)

    # إعدادات التطبيق
    app.config.from_object('app.config.Config')
    app.config.from_pyfile('config.py', silent=True)

    # تطبيع URI لقاعدة البيانات
    uri = app.config.get('SQLALCHEMY_DATABASE_URI', '')
    if uri.startswith('postgres://'):
        uri = uri.replace('postgres://', 'postgresql+psycopg2://', 1)
    elif uri.startswith('postgresql://') and '+psycopg2' not in uri:
        uri = uri.replace('postgresql://', 'postgresql+psycopg2://', 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = uri

    # SSL عند الاتصال بقاعدة بعيدة (PostgreSQL فقط)
    # نضمن تنظيف الخيارات أولاً لتفادي تمرير sslmode لمحركات أخرى مثل SQLite
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {}
    if uri.startswith('postgresql'):
        host = urlparse(uri).hostname or ''
        is_local = host in ('localhost', '127.0.0.1')
        if not is_local:
            ssl_verify = os.environ.get('DB_SSL_VERIFY', '1') == '1'
            app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
                'connect_args': {
                    'sslmode': 'require' if ssl_verify else 'disable'
                }
            }

    # تهيئة الامتدادات
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'يجب تسجيل الدخول للوصول إلى هذه الصفحة'
    login_manager.login_message_category = 'info'

    # استيراد النماذج
    from app import models
    from app.models.user import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # تسجيل البلوبرينتات
    from app.controllers.main_controller import main_bp
    from app.controllers.auth_controller import auth_bp
    from app.controllers.admin_controller import admin_bp
    from app.controllers.teacher_controller import teacher_bp
    from app.controllers.exam_controller import exam_bp
    # أضف هنا أي Blueprints أخرى جديدة عندك

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(teacher_bp)
    app.register_blueprint(exam_bp)

    # إنشاء الجداول عند التشغيل إذا لم تكن موجودة
    with app.app_context():
        insp = inspect(db.engine)
        if not insp.get_table_names():
            db.create_all()
            print('[INIT] Created all database tables.')
        
    # تسجيل بلوبرينت إدارة المدرسين (مُسجل أعلاه)
    
    # تسجيل بلوبرينت لوحة المدرّس
    from app.controllers.teacher_portal import teacher_portal_bp
    app.register_blueprint(teacher_portal_bp)
    # DEBUG TEMP: تأكيد تسجيل مسار الحوافز وعرض خريطة المسارات
    try:
        print('\n[DEBUG] teacher_portal.bonuses registered =', 'teacher_portal.bonuses' in app.view_functions)
        print('[DEBUG] URL Map:')
        print(app.url_map, '\n')
    except Exception as e:
        print('[DEBUG] Error printing url_map:', e)
    
    # تسجيل بلوبرينت مرتبات المدرسين
    from app.controllers.teacher_salary_routes import salary_bp
    app.register_blueprint(salary_bp)

    # تسجيل بلوبرينت البث الفوري (SSE)
    from app.controllers.realtime_controller import realtime_bp
    app.register_blueprint(realtime_bp)

    # تسجيل بلوبرينت العمال
    from app.controllers.worker_controller import bp as workers_bp
    app.register_blueprint(workers_bp)

    # تسجيل بلوبرينت جداول الامتحانات (مُسجل أعلاه)

    # تسجيل بلوبرينت المحاسبة
    from app.controllers.accounting_controller import accounting_bp
    app.register_blueprint(accounting_bp)

    # تسجيل بلوبرينت الإيصالات
    from app.controllers.receipt_controller import receipt_bp
    app.register_blueprint(receipt_bp)

    # تسجيل بلوبرينت التقارير
    from app.controllers.reports_controller import reports_bp
    app.register_blueprint(reports_bp)

    # تمرير المتغير now إلى جميع القوالب
    @app.context_processor
    def inject_now():
        from datetime import datetime
        return {'now': datetime.utcnow()}

    # تمرير عدد الرسائل غير المقروءة لإظهار الشارة في التوب بار
    @app.context_processor
    def inject_unread_counts():
        try:
            from flask_login import current_user
            from app.models.message import Message
            count = 0
            if current_user.is_authenticated:
                # للمدير: رسائل واردة من المدرسين إلى الإدارة ولم تُقرأ
                if getattr(current_user, 'role', None) == 'admin':
                    count = Message.query.filter_by(to_role='admin', is_read=False).count()
                else:
                    # لغير المدير (مثلاً المدرس): رسائل موجهة له مباشرة ولم تُقرأ
                    count = Message.query.filter_by(recipient_user_id=current_user.id, is_read=False).count()
            return {'unread_messages_count': count}
        except Exception:
            return {'unread_messages_count': 0}
    
    # مسار favicon
    @app.route('/favicon.ico')
    def favicon():
        return app.send_static_file('favicon.ico')

    # مسار احتياطي للحضور لضمان عمل الرابط من الشريط الجانبي
    @app.route('/admin/attendance')
    def attendance_backup():
        from flask_login import current_user
        from app.controllers.admin_controller import admin_required
        from app.models import Subject, Classroom
        
        # تحقق من صلاحيات المدير
        if not current_user.is_authenticated or current_user.role != 'admin':
            from flask import redirect, url_for, flash
            flash('يجب تسجيل الدخول كمدير للوصول لهذه الصفحة', 'danger')
            return redirect(url_for('auth.login'))
        
        try:
            from app.models.teacher import Teacher
            teachers = Teacher.query.order_by(Teacher.full_name.asc()).all()
        except Exception:
            teachers = []
        
        classes = Classroom.query.order_by(Classroom.name.asc()).all()
        subjects = Subject.query.order_by(Subject.name.asc()).all()
        
        # تحويل المواد إلى JSON
        import json
        subjects_json = json.dumps([{'id': s.id, 'name': s.name} for s in subjects])
        
        from flask import render_template
        return render_template('admin/attendance.html', classes=classes, subjects=subjects, subjects_json=subjects_json, teachers=teachers)

    # مسار احتياطي لمركز الإشعارات لضمان عمل الرابط حتى لو تعطل تسجيل الـ blueprint
    @app.route('/admin/notifications')
    def notifications_backup():
        from flask_login import current_user
        # تحقق من صلاحيات المدير
        if not current_user.is_authenticated or getattr(current_user, 'role', None) != 'admin':
            from flask import redirect, url_for, flash
            flash('يجب تسجيل الدخول كمدير للوصول لهذه الصفحة', 'danger')
            return redirect(url_for('auth.login'))

        from flask import render_template
        return render_template('admin/notifications.html')

    # إنشاء الجداول مرة واحدة فقط عند أول تشغيل
    try:
        with app.app_context():
            run_once = os.getenv('INIT_DB_ONCE', '1') == '1'
            if run_once:
                insp = inspect(db.engine)
                existing = set(insp.get_table_names())
                if not existing:
                    db.create_all()
                    print('[INIT] Database tables created for the first time')
                else:
                    print(f'[INIT] Skipping table creation: {len(existing)} tables already exist')
            else:
                db.create_all()
                print('[INIT] Database tables created/updated (INIT_DB_ONCE=0)')
    except Exception as e:
        print('[INIT] Failed to initialize database tables:', str(e))

    # إنشاء حساب المدير تلقائيًا عند أول تشغيل إذا لم يكن موجودًا
    try:
        with app.app_context():
            insp = inspect(db.engine)
            if 'users' in insp.get_table_names():
                # تأجيل الاستيراد لتجنب الدائرة المرجعية
                from app.models.user import User
                admin_email = os.getenv('ADMIN_EMAIL', 'admin@school.com')
                admin_username = os.getenv('ADMIN_USERNAME', 'admin')
                admin_password = os.getenv('ADMIN_PASSWORD', 'admin1234')

                exists = User.query.filter_by(email=admin_email).first()
                if not exists:
                    admin = User(
                        username=admin_username,
                        email=admin_email,
                        role='admin',
                        is_active=True,
                    )
                    admin.set_password(admin_password)
                    db.session.add(admin)
                    db.session.commit()
                    print('⚙️ تم إنشاء حساب المدير تلقائيًا:', admin_email)
    except Exception as e:
        # لا نعطّل التطبيق إن فشل الإنشاء التلقائي (مثلاً قبل تشغيل الميغريشن)
        print('[INIT] تخطّي إنشاء الأدمن:', e)

    # ترقية Alembic تلقائيًا إلى head لضمان إنشاء/تحديث الجداول على الخادم
    try:
        # افتراضيًا معطل لأننا ننشئ الجداول مباشرة أعلاه
        auto_migrate = os.getenv('AUTO_MIGRATE', '0') == '1'
        if auto_migrate and alembic_command and AlembicConfig:
            with app.app_context():
                base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
                alembic_ini = os.path.join(base_dir, 'alembic.ini')
                script_location = os.path.join(base_dir, 'migrations')

                # قفل بسيط عبر ملف في instance لتجنّب التشغيل المتوازي
                lock_path = os.path.join(app.instance_path, 'migrate.lock')
                os.makedirs(app.instance_path, exist_ok=True)
                got_lock = False
                try:
                    # O_EXCL يضمن الفشل إذا كان الملف موجودًا بالفعل
                    fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                    os.write(fd, b'lock')
                    os.close(fd)
                    got_lock = True
                except FileExistsError:
                    print('[INIT] تخطّي الترقية التلقائية: قيد التنفيذ في عملية أخرى')

                if got_lock:
                    try:
                        cfg = AlembicConfig(alembic_ini)
                        cfg.set_main_option('script_location', script_location)
                        # نضمن استخدام URI الحالي من إعدادات التطبيق
                        cfg.set_main_option('sqlalchemy.url', app.config.get('SQLALCHEMY_DATABASE_URI', ''))
                        print('[INIT] تشغيل alembic upgrade head ...')
                        alembic_command.upgrade(cfg, 'head')
                        print('[INIT] تمت الترقية التلقائية لقاعدة البيانات بنجاح')
                    except Exception as e:
                        print('[INIT] فشل الترقية التلقائية عبر Alembic:', e)
                        # خيار اختياري: السماح بإنشاء الجداول مباشرة إذا فشلت الميغريشن
                        if os.getenv('ALLOW_CREATE_ALL', '0') == '1':
                            try:
                                db.create_all()
                                print('[INIT] تم إنشاء الجداول عبر db.create_all() كحل احتياطي')
                            except Exception as ee:
                                print('[INIT] فشل الحل الاحتياطي db.create_all():', ee)
                    finally:
                        try:
                            os.remove(lock_path)
                        except Exception:
                            pass
    except Exception as e:
        print('[INIT] تخطّي الترقية التلقائية:', e)

    return app
