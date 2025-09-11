import os
import re
import requests
from flask import current_app
from app import db
from app.models.classroom import Classroom

API_BASE = "https://graph.facebook.com/v19.0"


def _env(key: str, default: str = None):
    return os.environ.get(key) or current_app.config.get(key, default)


def normalize_ar_text(s: str) -> str:
    return (s or '').strip()


def build_class_availability_message(level_type: str, class_grade: str) -> str:
    """
    Build Arabic message listing classrooms for the same level_type and class_grade
    with availability status and fees.
    """
    level = normalize_ar_text(level_type)
    grade = normalize_ar_text(class_grade)

    if not level or not grade:
        return (
            "يرجى إرسال الطلب بصيغة منظمة كما في الرسالة المرسلة من النموذج:\n"
            "النوع: ابتدائي/متوسط\n"
            "الصف: الأول/الثاني/...\n"
            "وسنرسل لك الفصول المتاحة في نفس المستوى والصف مع الرسوم."
        )

    rows = Classroom.query.filter_by(type=level, grade=grade).order_by(Classroom.name.asc()).all()
    if not rows:
        return f"لا توجد فصول مطابقة للنوع: {level} والصف: {grade} حالياً."

    out = [f"حالة الفصول ({level} - {grade}):"]
    for c in rows:
        max_s = int(c.max_students or 0)
        cur = int(c.student_count or 0)
        remaining = max(0, max_s - cur)
        status = 'شاغر' if remaining > 0 else 'ممتلئ'
        fee = int(c.fee or 0)
        out.append(f"- {c.name}: {status} | المقاعد المتبقية: {remaining} | الرسوم: {fee} ألف")
    return "\n".join(out)


def parse_level_and_grade_from_text(text: str):
    """Extract level_type and class_grade from Arabic labeled lines in text.
    Looks for lines like: 'النوع: ابتدائي' and 'الصف: الأول'.
    """
    level = None
    grade = None
    if not text:
        return None, None
    try:
        # Normalize newlines
        t = text.replace('\r\n', '\n')
        # regex capture
        m1 = re.search(r"^\s*النوع\s*:\s*(.+)$", t, re.MULTILINE)
        m2 = re.search(r"^\s*الصف\s*:\s*(.+)$", t, re.MULTILINE)
        if m1:
            level = m1.group(1).strip()
        if m2:
            grade = m2.group(1).strip()
    except Exception:
        pass
    return level, grade


def send_whatsapp_reply(to_number: str, text: str) -> bool:
    """
    Send WhatsApp message via Cloud API if configured.
    Requires env/config: WHATSAPP_TOKEN, WHATSAPP_PHONE_ID
    """
    token = _env('WHATSAPP_TOKEN')
    phone_id = _env('WHATSAPP_PHONE_ID')
    if not token or not phone_id:
        # Not configured - log only
        try:
            current_app.logger.info("WhatsApp not configured. Reply would be:\n" + text)
        except Exception:
            pass
        return False
    url = f"{API_BASE}/{phone_id}/messages"
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json'
    }
    payload = {
        'messaging_product': 'whatsapp',
        'to': to_number,
        'type': 'text',
        'text': {'body': text}
    }
    try:
        r = requests.post(url, json=payload, headers=headers, timeout=10)
        ok = r.status_code in (200, 201)
        if not ok:
            current_app.logger.error(f"WhatsApp send failed {r.status_code}: {r.text}")
        return ok
    except Exception as e:
        current_app.logger.error(f"WhatsApp send exception: {str(e)}")
        return False
