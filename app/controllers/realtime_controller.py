from flask import Blueprint, Response
from flask_login import current_user, login_required
from app.realtime import broadcaster
import json
import time

realtime_bp = Blueprint('realtime', __name__, url_prefix='/realtime')


def sse_format(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


@realtime_bp.route('/stream')
@login_required
def stream():
    # اشتراك حسب المستخدم الحالي
    user_id = current_user.id
    q = broadcaster.subscribe(user_id)

    def gen():
        try:
            # أرسل رسالة ترحيبية فورية
            yield sse_format({"kind": "hello", "ts": int(time.time())})
            # حلقة الاستماع
            while True:
                try:
                    payload = q.get(timeout=15)
                    yield sse_format(payload)
                except Exception:
                    # keep-alive
                    yield ": keep-alive\n\n"
        finally:
            broadcaster.unsubscribe(user_id, q)

    return Response(gen(), mimetype='text/event-stream', headers={
        'Cache-Control': 'no-cache',
        'X-Accel-Buffering': 'no'
    })
