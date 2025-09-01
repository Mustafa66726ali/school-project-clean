# إعدادات التطبيق العامة
import os
import ssl
from urllib.parse import urlparse

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'your_secret_key')

    # أصل الـ URI من البيئة أو SQLite كافتراضي
    _raw_db_url = os.environ.get('DATABASE_URL', 'sqlite:///school.db')

    # استخدام psycopg2 بدل pg8000 عند PostgreSQL
    if _raw_db_url.startswith('postgres://'):
        # تطبيع صيغة قديمة إلى postgresql+psycopg2
        _db_url = _raw_db_url.replace('postgres://', 'postgresql+psycopg2://', 1)
    elif _raw_db_url.startswith('postgresql://') and '+psycopg2' not in _raw_db_url:
        _db_url = _raw_db_url.replace('postgresql://', 'postgresql+psycopg2://', 1)
    else:
        _db_url = _raw_db_url

    SQLALCHEMY_DATABASE_URI = _db_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # إعدادات الاتصال للمحركات البعيدة (PostgreSQL)
    if SQLALCHEMY_DATABASE_URI.startswith('postgresql+psycopg2://'):
        _timeout = int(os.environ.get('DB_CONNECT_TIMEOUT', '10') or '10')
        _ssl_verify = os.environ.get('DB_SSL_VERIFY', '1') == '1'

        _host = urlparse(SQLALCHEMY_DATABASE_URI).hostname or ''
        _is_local = _host in ('127.0.0.1', 'localhost')

        if _is_local:
            # اتصال محلي: بدون SSL
            SQLALCHEMY_ENGINE_OPTIONS = {
                'connect_args': {
                    'connect_timeout': _timeout,
                }
            }
        else:
            # اتصال بعيد: SSL حسب الإعداد
            _ctx = ssl.create_default_context()
            if not _ssl_verify:
                _ctx.check_hostname = False
                _ctx.verify_mode = ssl.CERT_NONE

            SQLALCHEMY_ENGINE_OPTIONS = {
                'connect_args': {
                    'sslmode': 'require' if _ssl_verify else 'disable',
                    'connect_timeout': _timeout,
                }
            }
