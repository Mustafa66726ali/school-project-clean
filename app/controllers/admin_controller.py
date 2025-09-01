from flask import Blueprint, render_template, session, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.models import Student
from functools import wraps

admin_bp = Blueprint('admin', __name__)

from app.models import Subject, Classroom
from app import db

# تم حذف الدالة المكررة - ستبقى الدالة الأصلية في نهاية الملف

import requests
from flask import jsonify
from datetime import datetime
from app.models.admin_notification import AdminNotification
from app.models.attendance import Attendance


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('يجب تسجيل الدخول كمدير للوصول لهذه الصفحة', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/admin/api/messages/<int:message_id>/delete', methods=['POST'])
@admin_required
def api_delete_message_admin(message_id):
    """حذف رسالة في محادثة الإدارة إن كان المرسل هو المستخدم الحالي (المدير).

    ملاحظات:
    - لا نسمح للمدير بحذف رسائل الطرف الآخر (المدرّس) لأمان السجل.
    - الحذف دائم.
    """
    from app.models.message import Message
    m = Message.query.get_or_404(message_id)
    # لا يُسمح إلا بحذف الرسائل التي أرسلها هذا المدير
    if m.sender_user_id != current_user.id:
        return jsonify({'ok': False, 'error': 'غير مسموح بحذف هذه الرسالة'}), 403
    try:
        db.session.delete(m)
        db.session.commit()
        return jsonify({'ok': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'ok': False, 'error': str(e)}), 500

@admin_bp.route('/admin/api/messages/<int:message_id>/like', methods=['POST'])
@admin_required
def api_like_message_admin(message_id):
    """إرسال إعجاب (👍) كردّ فوري من المدير على رسالة في المحادثة.

    المنطق:
    - إذا كانت الرسالة من المدرّس إلى الإدارة (to_role='admin'): نرسل 👍 إلى ذلك المدرّس (to_role='teacher' + recipient_user_id=teacher_user_id).
    - إذا كانت الرسالة من المدير إلى المدرّس: أيضًا نرسل 👍 إلى نفس المدرّس (مستلم الرسالة الأصلية).
    """
    from app.models.message import Message
    m = Message.query.get_or_404(message_id)
    # تحديد هوية المدرّس (المستقبل)
    teacher_user_id = None
    if m.to_role == 'admin':
        # المرسل مدرس، وبالتالي المعرف هو sender_user_id
        teacher_user_id = m.sender_user_id
    elif m.to_role == 'teacher':
        # رسالة من المدير إلى المدرس، المعرف في recipient_user_id
        teacher_user_id = m.recipient_user_id
    if not teacher_user_id:
        return jsonify({'ok': False, 'error': 'تعذّر تحديد الطرف المستقبل'}), 400
    try:
        # إنشاء رسالة إعجاب من المدير إلى المدرس
        like_msg = Message(
            sender_user_id=current_user.id,
            recipient_user_id=teacher_user_id,
            to_role='teacher',
            subject='👍',
            body='👍',
            is_read=False
        )
        db.session.add(like_msg)
        db.session.commit()
        return jsonify({'ok': True, 'message_id': like_msg.id})
    except Exception as e:
        db.session.rollback()
        return jsonify({'ok': False, 'error': str(e)}), 500

@admin_bp.route('/admin/timetable/add', methods=['GET', 'POST'])
@admin_required
def timetable_add():
    from app.models import Subject, Classroom, Timetable
    from app import db
    subjects = Subject.query.all()
    classes = Classroom.query.all()
    if request.method == 'POST':
        # استقبل البيانات من النموذج
        classroom_id = request.form.get('classroom')
        schedule = {}
        for key in request.form:
            if key.startswith('schedule['):
                # schedule[اليوم][الحصة]
                day_period = key[len('schedule['):-1]
                day, period = day_period.split('][')
                value = request.form[key]
                import json
                try:
                    value_obj = json.loads(value) if value else {}
                except Exception:
                    value_obj = {}
                schedule.setdefault(day, {})[period] = value_obj
        period_times = {}
        for key in request.form:
            if key.startswith('period_times['):
                period = key[len('period_times['):-1]
                value = request.form[key]
                import json
                try:
                    value_obj = json.loads(value) if value else {}
                except Exception:
                    value_obj = {}
                period_times[period] = value_obj
        # احفظ بيانات الجدول في حقل name بشكل JSON مؤقتاً
        import json
        timetable_data = {
            'schedule': schedule,
            'period_times': period_times
        }
        # احصل على اسم الفصل المختار
        classroom_name = None
        for c in classes:
            if str(c.id) == str(classroom_id):
                classroom_name = c.name
                break
        name = f"جدول الفصل {classroom_name}" if classroom_name else "جدول جديد"
        # نحفظ البيانات في حقل منفصل إذا تم تعديل قاعدة البيانات مستقبلاً، حالياً نستخدم فقط name للعرض
        # لكن البيانات الفعلية محفوظة في الجدول الجديد (يجب لاحقاً نقلها لحقل منفصل)
        # إذا كنت تريد حفظ البيانات في حقل آخر، أضف حقلاً جديداً في النموذج
        new_tt = Timetable(
            classroom_id=classroom_id,
            name=name,
            schedule=json.dumps(schedule, ensure_ascii=False),
            period_times=json.dumps(period_times, ensure_ascii=False)
        )
        db.session.add(new_tt)
        db.session.commit()
        flash('تم حفظ الجدول بنجاح','success')
        return redirect(url_for('admin.timetables_list'))
    subjects = Subject.query.all()
    classes = Classroom.query.all()
    return render_template('admin/timetable_add.html', subjects=subjects, classes=classes)

@admin_bp.route('/admin/timetable/<int:timetable_id>')
@admin_required
def timetable_info(timetable_id):
    from app.models import Timetable, Subject, Classroom
    import json
    timetable = Timetable.query.get_or_404(timetable_id)
    schedule = {}
    period_times = {}
    # استخرج بيانات الجدول وأوقات الحصص من الحقول الجديدة
    try:
        schedule = json.loads(timetable.schedule) if timetable.schedule else {}
    except Exception:
        schedule = {}
    try:
        period_times = json.loads(timetable.period_times) if timetable.period_times else {}
    except Exception:
        period_times = {}
    # جلب أسماء المواد المستخدمة في الجدول
    subject_ids = set()
    for day_data in schedule.values():
        for cell in day_data.values():
            if isinstance(cell, dict) and 'subject_id' in cell and cell['subject_id']:
                subject_ids.add(str(cell['subject_id']))
    subjects = Subject.query.filter(Subject.id.in_(subject_ids)).all() if subject_ids else []
    subject_map = {str(s.id): s.name for s in subjects}
    # جلب جميع مواد الفصل المرتبط بهذا الجدول
    classroom = Classroom.query.get(timetable.classroom_id)
    classroom_subjects = classroom.subjects if classroom else []
    return render_template('admin/timetable_info.html', timetable=timetable, schedule=schedule, period_times=period_times, subject_map=subject_map, classroom_subjects=classroom_subjects)

@admin_bp.route('/admin/timetable/<int:timetable_id>/edit_cell', methods=['POST'])
@admin_required
def edit_timetable_cell(timetable_id):
    from app.models import Timetable
    from app import db
    import json
    timetable = Timetable.query.get_or_404(timetable_id)
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'error': 'No data provided'}), 400
    edit_type = data.get('type')  # 'subject' or 'time'
    day = data.get('day')
    period = data.get('period')
    if edit_type == 'subject':
        subject_id = data.get('subject_id')
        # Allow subject_id to be empty string ("غير مخصص")
        if not (day and period):
            return jsonify({'success': False, 'error': 'Missing required fields'}), 400
        try:
            schedule = json.loads(timetable.schedule) if timetable.schedule else {}
        except Exception:
            schedule = {}
        # Ensure the day and period exist
        if day not in schedule:
            schedule[day] = {}
        if period not in schedule[day]:
            schedule[day][period] = {}
        schedule[day][period]['subject_id'] = subject_id if subject_id else None
        timetable.schedule = json.dumps(schedule, ensure_ascii=False)
        db.session.commit()
        # Get subject name for UI update
        from app.models import Subject
        subject_name = 'غير مخصص'
        if subject_id:
            subj = Subject.query.get(subject_id)
            if subj:
                subject_name = subj.name
        return jsonify({'success': True, 'subject_id': subject_id, 'subject_name': subject_name}), 200
    elif edit_type == 'time':
        start = data.get('start')
        end = data.get('end')
        if not (period and start is not None and end is not None):
            return jsonify({'success': False, 'error': 'Missing required fields'}), 400
        try:
            period_times = json.loads(timetable.period_times) if timetable.period_times else {}
        except Exception:
            period_times = {}
        period_times[period] = {'start': start, 'end': end}
        timetable.period_times = json.dumps(period_times, ensure_ascii=False)
        db.session.commit()
        return jsonify({'success': True, 'period': period, 'start': start, 'end': end}), 200
    else:
        return jsonify({'success': False, 'error': 'Invalid edit type'}), 400

@admin_bp.route('/admin/timetable/<int:timetable_id>/delete', methods=['POST'])
@admin_required
def timetable_delete(timetable_id):
    from app.models import Timetable
    from app import db
    timetable = Timetable.query.get_or_404(timetable_id)
    db.session.delete(timetable)
    db.session.commit()
    flash('تم حذف الجدول بنجاح', 'success')
    return redirect(url_for('admin.timetables_list'))

@admin_bp.route('/admin/translator')
@admin_required
def translator_page():
    return render_template('admin/translator.html')

# ===================== إدارة الحضور =====================
@admin_bp.route('/admin/attendance')
@admin_required
def attendance_page():
    try:
        from app.models.teacher import Teacher
        teachers = Teacher.query.order_by(Teacher.full_name.asc()).all()
    except Exception:
        teachers = []
    classes = Classroom.query.order_by(Classroom.name.asc()).all()
    subjects = Subject.query.order_by(Subject.name.asc()).all()
    import json
    subjects_json = json.dumps([{'id': s.id, 'name': s.name} for s in subjects])
    return render_template('admin/attendance.html', classes=classes, subjects=subjects, subjects_json=subjects_json, teachers=teachers)

@admin_bp.route('/admin/results')
@admin_required
def results_page():
    try:
        from app.models.teacher import Teacher
        teachers = Teacher.query.order_by(Teacher.full_name.asc()).all()
    except Exception:
        teachers = []
    classes = Classroom.query.order_by(Classroom.name.asc()).all()
    subjects = Subject.query.order_by(Subject.name.asc()).all()
    import json
    subjects_json = json.dumps([{'id': s.id, 'name': s.name} for s in subjects])
    classes_json = json.dumps([{'id': c.id, 'name': c.name, 'type': c.type, 'grade': c.grade} for c in classes])
    return render_template('admin/results.html', classes=classes, subjects=subjects, subjects_json=subjects_json, classes_json=classes_json, teachers=teachers)

@admin_bp.route('/admin/api/attendance')
@admin_required
def api_attendance_list():
    """إرجاع قائمة الطلاب مع حالة الحضور لليوم/المادة/الفصل المحددة."""
    from datetime import date as _date, datetime as _dt
    day_str = (request.args.get('day') or '').strip()
    classroom_id = request.args.get('classroom_id', type=int)
    subject_id = request.args.get('subject_id', type=int)
    teacher_id = request.args.get('teacher_id', type=int)
    # اليوم الافتراضي: اليوم الحالي
    try:
        day = _dt.strptime(day_str, '%Y-%m-%d').date() if day_str else _date.today()
    except Exception:
        day = _date.today()

    # جلب الطلاب حسب الفصل إن وجد
    students = []
    if classroom_id:
        students = Student.query.filter_by(classroom_id=classroom_id).order_by(Student.id.asc()).all()
    else:
        students = Student.query.order_by(Student.id.asc()).limit(200).all()

    # جلب سجلات الحضور لهذا اليوم والمادة (إن وُجدت)
    att_query = Attendance.query.filter_by(day=day)
    if subject_id:
        att_query = att_query.filter_by(subject_id=subject_id)
    if classroom_id:
        att_query = att_query.filter_by(classroom_id=classroom_id)
    if teacher_id:
        att_query = att_query.filter_by(teacher_id=teacher_id)
    att_rows = att_query.all()
    att_map = {(r.student_id, r.subject_id, r.day): r for r in att_rows}

    payload = []
    for s in students:
        key = (s.id, subject_id, day) if subject_id else None
        r = att_map.get(key) if key else None
        payload.append({
            'student_id': s.id,
            'student_name': getattr(s, 'name', f'طالب #{s.id}'),
            'status': r.status if r else None,
            'notes': r.notes if r else '',
        })
    return jsonify({
        'day': day.isoformat(),
        'classroom_id': classroom_id,
        'subject_id': subject_id,
        'teacher_id': teacher_id,
        'records': payload
    })

@admin_bp.route('/admin/api/attendance/save', methods=['POST'])
@admin_required
def api_attendance_save():
    """حفظ الحضور (إضافة أو تحديث) بناءً على قيد فريد: الطالب+المادة+اليوم."""
    from datetime import datetime as _dt
    data = request.get_json(silent=True) or {}
    day_str = (data.get('day') or '').strip()
    classroom_id = data.get('classroom_id')
    subject_id = data.get('subject_id')
    teacher_id = data.get('teacher_id')
    records = data.get('records') or []
    try:
        day = _dt.strptime(day_str, '%Y-%m-%d').date() if day_str else _dt.utcnow().date()
    except Exception:
        return jsonify({'success': False, 'message': 'تنسيق تاريخ غير صالح'}), 400
    if not subject_id or not classroom_id:
        return jsonify({'success': False, 'message': 'المادة والفصل مطلوبان'}), 400
    try:
        for rec in records:
            sid = rec.get('student_id')
            status = (rec.get('status') or '').strip() or None
            notes = (rec.get('notes') or '').strip() or None
            if not sid:
                continue
            row = Attendance.query.filter_by(student_id=sid, subject_id=subject_id, day=day).first()
            if row:
                row.status = status or row.status or 'present'
                row.notes = notes
                row.teacher_id = teacher_id or row.teacher_id
                row.classroom_id = classroom_id or row.classroom_id
            else:
                row = Attendance(
                    student_id=sid,
                    classroom_id=classroom_id,
                    subject_id=subject_id,
                    teacher_id=teacher_id or 0,
                    day=day,
                    status=status or 'present',
                    notes=notes
                )
                db.session.add(row)
        db.session.commit()
        
        # Send notification about attendance recording
        from app.services.notification_service import NotificationTriggers
        from app.models.subject import Subject
        from app.models.classroom import Classroom
        subject = Subject.query.get(subject_id)
        classroom = Classroom.query.get(classroom_id)
        subject_name = subject.name if subject else f"المادة {subject_id}"
        classroom_name = classroom.name if classroom else f"الفصل {classroom_id}"
        NotificationTriggers.attendance_recorded(subject_name, classroom_name, current_user.id)
        
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@admin_bp.route('/api/translate', methods=['POST'])
def api_translate():
    data = request.get_json()
    text = data.get('text','')
    target = data.get('target','en')
    if not text:
        return jsonify({'translated': ''})
    
    # تقسيم النص الطويل إلى أجزاء أصغر
    def split_text(text, max_length=4000):
        if len(text) <= max_length:
            return [text]
        
        # تقسيم النص على الجمل أو الفقرات
        sentences = text.replace('\n\n', '\n\n|SPLIT|').replace('. ', '. |SPLIT|').replace('! ', '! |SPLIT|').replace('? ', '? |SPLIT|')
        parts = sentences.split('|SPLIT|')
        
        chunks = []
        current_chunk = ''
        
        for part in parts:
            if len(current_chunk + part) <= max_length:
                current_chunk += part
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = part
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks
    
    def translate_chunk(chunk, target_lang):
        url = 'https://translate.googleapis.com/translate_a/single'
        params = {
            'client': 'gtx',
            'sl': 'auto',
            'tl': target_lang,
            'dt': 't',
            'q': chunk
        }
        try:
            resp = requests.get(url, params=params, timeout=10)
            if resp.status_code == 200:
                result = resp.json()
                translated = ''.join([item[0] for item in result[0] if item[0]])
                return translated
            else:
                return None
        except Exception:
            return None
    
    try:
        # تقسيم النص إلى أجزاء
        text_chunks = split_text(text)
        translated_chunks = []
        
        for chunk in text_chunks:
            if not chunk.strip():
                continue
                
            translated_chunk = translate_chunk(chunk, target)
            if translated_chunk:
                translated_chunks.append(translated_chunk)
            else:
                # في حالة فشل ترجمة جزء معين، نحاول مرة أخرى بجزء أصغر
                if len(chunk) > 1000:
                    smaller_chunks = split_text(chunk, 1000)
                    for small_chunk in smaller_chunks:
                        small_translated = translate_chunk(small_chunk, target)
                        if small_translated:
                            translated_chunks.append(small_translated)
                        else:
                            translated_chunks.append('[خطأ في ترجمة هذا الجزء]')
                else:
                    translated_chunks.append('[خطأ في ترجمة هذا الجزء]')
        
        final_translation = ' '.join(translated_chunks)
        return jsonify({'translated': final_translation})
        
    except Exception as e:
        return jsonify({'translated': 'حدث خطأ في الترجمة. يرجى المحاولة مرة أخرى.', 'error': str(e)})

@admin_bp.route('/api/detect-language', methods=['POST'])
def api_detect_language():
    data = request.get_json()
    text = data.get('text', '')
    if not text:
        return jsonify({'language': 'unknown'})
    
    url = 'https://translate.googleapis.com/translate_a/single'
    params = {
        'client': 'gtx',
        'sl': 'auto',
        'tl': 'en',
        'dt': 't',
        'q': text[:100]  # أول 100 حرف فقط لاكتشاف اللغة
    }
    try:
        resp = requests.get(url, params=params, timeout=3)
        if resp.status_code == 200:
            result = resp.json()
            # اللغة المكتشفة تكون في result[2]
            if len(result) > 2 and result[2]:
                detected_lang = result[2]
                return jsonify({'language': detected_lang})
            else:
                return jsonify({'language': 'unknown'})
        else:
            return jsonify({'language': 'unknown'})
    except Exception as e:
        return jsonify({'language': 'unknown'})

# ===================== رسائل الإدارة =====================
@admin_bp.route('/admin/messages')
@admin_required
def messages_inbox():
    """صندوق الوارد للمدير مع فلاتر (الكل/غير مقروء/مقروء) وتجميع حسب المُرسل"""
    from app.models.message import Message
    from app.models.user import User
    status = request.args.get('status', 'all')  # all | unread | read
    base_q = Message.query.filter_by(to_role='admin').order_by(Message.created_at.desc())
    if status == 'unread':
        base_q = base_q.filter_by(is_read=False)
    elif status == 'read':
        base_q = base_q.filter_by(is_read=True)

    msgs = base_q.all()
    # تجميع حسب المُرسل (المدرس)
    threads = {}
    for m in msgs:
        sender_id = m.sender_user_id
        th = threads.setdefault(sender_id, {
            'teacher_user': None,
            'last_message': None,
            'unread_count': 0,
            'total': 0,
        })
        if th['last_message'] is None:
            th['last_message'] = m
        if not m.is_read:
            th['unread_count'] += 1
        th['total'] += 1
    # جلب بيانات المستخدمين + حقن الاسم الكامل من جدول المدرسين (إن وُجد)
    user_ids = list(threads.keys())
    users = User.query.filter(User.id.in_(user_ids)).all() if user_ids else []
    user_map = {u.id: u for u in users}

    # ربط المستخدم بالمدرس عبر البريد الإلكتروني لاستخراج الاسم الكامل
    try:
        from app.models.teacher import Teacher
        # اجلب كل المعلمين ذوي بريد مطابق لأي مستخدم في القائمة
        emails = [u.email for u in users if getattr(u, 'email', None)]
        teachers = Teacher.query.filter(Teacher.email.in_(emails)).all() if emails else []
        teacher_by_email = {t.email: t for t in teachers if getattr(t, 'email', None)}
        # احقن full_name مؤقتًا داخل كائن User ليتاح في Jinja
        for u in users:
            t = teacher_by_email.get(getattr(u, 'email', None))
            if t and getattr(t, 'full_name', None):
                setattr(u, 'full_name', t.full_name)
    except Exception:
        # في حال أي خلل، نستمر بدون حقن
        pass

    for uid, th in threads.items():
        th['teacher_user'] = user_map.get(uid)

    # تحويل إلى قائمة مرتبة حسب آخر رسالة
    thread_list = sorted(threads.values(), key=lambda t: t['last_message'].created_at if t['last_message'] else datetime.min, reverse=True)
    return render_template('admin/messages/index.html', threads=thread_list, status=status)


@admin_bp.route('/admin/messages/<int:teacher_user_id>', methods=['GET', 'POST'])
@admin_required
def messages_thread(teacher_user_id):
    """عرض محادثة المدير مع مدرس محدد + الرد من الإدارة"""
    from app.models.message import Message
    from app.models.user import User
    from werkzeug.utils import secure_filename
    import os

    teacher_user = User.query.get_or_404(teacher_user_id)
    teacher_id = None
    # احصل على الاسم الكامل من جدول المدرسين عند الإمكان
    try:
        from app.models.teacher import Teacher
        t = Teacher.query.filter_by(email=teacher_user.email).first()
        if t:
            if getattr(t, 'full_name', None):
                setattr(teacher_user, 'full_name', t.full_name)
            teacher_id = t.id
    except Exception:
        pass

    if request.method == 'POST':
        body = (request.form.get('body') or '').strip()
        if not body:
            flash('يرجى كتابة محتوى الرد', 'danger')
            return redirect(url_for('admin.messages_thread', teacher_user_id=teacher_user_id))

        # مرفق اختياري (نفس نهج صفحة المدرس)
        attach_marker = ''
        file = request.files.get('attachment')
        if file and file.filename:
            filename = secure_filename(file.filename)
            ext = (os.path.splitext(filename)[1] or '').lower()
            allowed = {'.png', '.jpg', '.jpeg', '.gif', '.pdf'}
            if ext not in allowed:
                flash('نوع الملف غير مدعوم. المسموح: صور أو PDF', 'danger')
                return redirect(url_for('admin.messages_thread', teacher_user_id=teacher_user_id))
            static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')
            upload_dir = os.path.join(static_dir, 'uploads', 'messages')
            os.makedirs(upload_dir, exist_ok=True)
            ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
            safe_name = f"{ts}_{filename}"
            save_path = os.path.join(upload_dir, safe_name)
            file.save(save_path)
            attachment_url = url_for('static', filename=f'uploads/messages/{safe_name}')
            attach_marker = f"\nATTACHMENT: {attachment_url}\n"

        auto_subject = (body[:60] + '…') if len(body) > 60 else (body or 'بدون عنوان')
        msg = Message(
            sender_user_id=current_user.id,
            recipient_user_id=teacher_user.id,
            to_role='teacher',
            subject=auto_subject,
            body=body + attach_marker,
            is_read=False
        )
        db.session.add(msg)
        db.session.commit()
        
        # Send notification about admin reply
        from app.services.notification_service import NotificationTriggers
        NotificationTriggers.admin_reply(teacher_user.name, current_user.id, teacher_user_id)
        
        flash('تم إرسال الرد للمدرس', 'success')
        return redirect(url_for('admin.messages_thread', teacher_user_id=teacher_user_id))

    # جلب المحادثة: رسائل المدرس إلى الإدارة + ردود الإدارة إلى المدرس
    convo = Message.query.filter(
        (
            (Message.sender_user_id == teacher_user_id) & (Message.to_role == 'admin')
        ) |
        (
            (Message.sender_user_id == current_user.id) & (Message.recipient_user_id == teacher_user_id) & (Message.to_role == 'teacher')
        )
    ).order_by(Message.created_at.asc()).all()

    # تعليم رسائل المدرس غير المقروءة كمقروءة عند فتح المحادثة
    updated = False
    for m in convo:
        if m.sender_user_id == teacher_user_id and m.to_role == 'admin' and not m.is_read:
            m.is_read = True
            m.read_at = datetime.utcnow()
            updated = True
    if updated:
        db.session.commit()

    return render_template('admin/messages/thread.html', teacher_user=teacher_user, messages=convo, teacher_id=teacher_id)

@admin_bp.route('/admin/api/teachers')
@admin_required
def api_teachers():
    """واجهة API تعيد جميع المدرّسين الذين لديهم حسابات دخول (role=teacher, is_active=True).

    الربط يتم عبر مطابقة البريد الإلكتروني بين Teacher.email و User.email.
    """
    try:
        from app.models.teacher import Teacher
        from app.models.user import User
        # جلب جميع المستخدمين من نوع teacher وفعّالين
        users_q = User.query.filter_by(role='teacher', is_active=True).all()
        user_by_email = {u.email: u for u in users_q if getattr(u, 'email', None)}
        emails = list(user_by_email.keys())
        # جلب المعلّمين الذين بريدهم ضمن قائمة المستخدمين
        teachers = Teacher.query.filter(Teacher.email.in_(emails)).order_by(Teacher.full_name.asc()).all() if emails else []
        data = []
        for t in teachers:
            u = user_by_email.get(getattr(t, 'email', None))
            if not u:
                continue  # نتجاهل أي معلّم بلا حساب دخول مطابق
            data.append({
                'teacher_id': t.id,
                'teacher_name': t.full_name,
                'email': t.email,
                'teacher_user_id': u.id,
            })
        return jsonify({'teachers': data})
    except Exception as e:
        return jsonify({'teachers': [], 'error': str(e)}), 200

@admin_bp.route('/admin/api/messages/threads')
@admin_required
def api_messages_threads():
    """واجهة API تعيد قائمة المحادثات (للوارد) لتحديث فوري عبر استطلاع."""
    from app.models.message import Message
    from app.models.user import User
    status = request.args.get('status', 'all')  # all | unread | read
    base_q = Message.query.filter_by(to_role='admin').order_by(Message.created_at.desc())
    if status == 'unread':
        base_q = base_q.filter_by(is_read=False)
    elif status == 'read':
        base_q = base_q.filter_by(is_read=True)

    msgs = base_q.all()
    threads = {}
    for m in msgs:
        sender_id = m.sender_user_id
        th = threads.setdefault(sender_id, {
            'teacher_user': None,
            'last_message': None,
            'unread_count': 0,
            'total': 0,
        })
        if th['last_message'] is None:
            th['last_message'] = m
        if not m.is_read:
            th['unread_count'] += 1
        th['total'] += 1
    user_ids = list(threads.keys())
    users = User.query.filter(User.id.in_(user_ids)).all() if user_ids else []
    user_map = {u.id: u for u in users}

    # حقن الاسم الكامل من جدول المدرسين عبر مطابقة البريد الإلكتروني
    teacher_fullname_by_email = {}
    try:
        from app.models.teacher import Teacher
        emails = [u.email for u in users if getattr(u, 'email', None)]
        if emails:
            teachers = Teacher.query.filter(Teacher.email.in_(emails)).all()
            teacher_fullname_by_email = {t.email: t.full_name for t in teachers if getattr(t, 'email', None) and getattr(t, 'full_name', None)}
    except Exception:
        teacher_fullname_by_email = {}

    payload = []
    for uid, th in threads.items():
        u = user_map.get(uid)
        if not u:
            continue
        last_body = (th['last_message'].body or '') if th['last_message'] else ''
        # إزالة وسم المرفقات من المعاينة
        last_preview = last_body.replace('ATTACHMENT: ', '')[:90]
        # تحديد اسم المدرس ليكون الاسم الكامل إن توفر وإلا اسم المستخدم
        teacher_name = teacher_fullname_by_email.get(getattr(u, 'email', None)) or getattr(u, 'full_name', None) or getattr(u, 'username', f"مدرس #{u.id}")
        payload.append({
            'teacher_user_id': u.id,
            'teacher_name': teacher_name,
            'unread_count': th['unread_count'],
            'last_message_at': th['last_message'].created_at.isoformat() if th['last_message'] else None,
            'last_preview': last_preview,
        })
    # ترتيب تنازلي حسب آخر رسالة
    payload.sort(key=lambda x: x['last_message_at'] or '', reverse=True)
    return jsonify({'threads': payload})

@admin_bp.route('/admin/api/messages/thread/<int:teacher_user_id>')
@admin_required
def api_messages_thread(teacher_user_id):
    """واجهة API تعيد رسائل المحادثة لمدرس محدد، مع دعم since ISO للرسائل الجديدة فقط."""
    from app.models.message import Message
    from app.models.user import User
    from datetime import datetime
    since = request.args.get('since')
    try:
        since_dt = datetime.fromisoformat(since) if since else None
    except Exception:
        since_dt = None

    # تحقق من وجود المدرس
    u = User.query.get_or_404(teacher_user_id)

    q = Message.query.filter(
        (
            (Message.sender_user_id == teacher_user_id) & (Message.to_role == 'admin')
        ) |
        (
            (Message.sender_user_id == current_user.id) & (Message.recipient_user_id == teacher_user_id) & (Message.to_role == 'teacher')
        )
    )
    if since_dt is not None:
        q = q.filter(Message.created_at > since_dt)
    q = q.order_by(Message.created_at.asc())
    rows = q.all()

    def serialize(m):
        body = m.body or ''
        # تقسيم لاستخراج روابط المرفقات
        attachments = []
        clean_lines = []
        for ln in body.split('\n'):
            if ln.startswith('ATTACHMENT: '):
                url = ln.replace('ATTACHMENT: ', '').strip()
                if url:
                    attachments.append(url)
            else:
                clean_lines.append(ln)
        clean_body = '\n'.join(clean_lines)
        return {
            'id': m.id,
            'mine': m.sender_user_id == current_user.id,
            'created_at': m.created_at.isoformat(),
            'is_read': bool(m.is_read),
            'body': clean_body,
            'attachments': attachments,
        }

    data = [serialize(m) for m in rows]
    latest = data[-1]['created_at'] if data else since
    return jsonify({'messages': data, 'latest': latest})

# ===================== إشعارات الأدمن =====================
@admin_bp.route('/admin/api/notifications/unread_count')
@admin_required
def api_admin_notifications_unread_count():
    try:
        c = db.session.query(db.func.count(AdminNotification.id)) \
            .filter_by(recipient_user_id=current_user.id, is_read=False).scalar() or 0
        return jsonify({'unread': int(c)})
    except Exception as e:
        return jsonify({'unread': 0, 'error': str(e)})

@admin_bp.route('/admin/api/notifications/list')
@admin_required
def api_admin_notifications_list():
    try:
        limit = request.args.get('limit', default=10, type=int)
        rows = AdminNotification.query \
            .filter_by(recipient_user_id=current_user.id) \
            .order_by(AdminNotification.created_at.desc()) \
            .limit(limit).all()
        return jsonify({'notifications': [r.to_dict() for r in rows]})
    except Exception as e:
        return jsonify({'notifications': [], 'error': str(e)})

@admin_bp.route('/admin/api/notifications/mark_read/<int:nid>', methods=['POST'])
@admin_required
def api_admin_notifications_mark_read(nid: int):
    try:
        n = AdminNotification.query.get_or_404(nid)
        if n.recipient_user_id != current_user.id:
            return jsonify({'success': False, 'message': 'صلاحية غير كافية'}), 403
        if not n.is_read:
            n.is_read = True
            n.read_at = datetime.utcnow() if hasattr(n, 'read_at') else None
            db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@admin_bp.route('/admin/api/notifications/mark_all_read', methods=['POST'])
@admin_required
def api_admin_notifications_mark_all_read():
    """تحديد كل إشعارات المدير الحالية كمقروءة."""
    try:
        # نحدّث كل سجلات هذا المدير غير المقروءة
        updated = AdminNotification.query \
            .filter_by(recipient_user_id=current_user.id, is_read=False) \
            .update({
                'is_read': True,
                'read_at': datetime.utcnow() if hasattr(AdminNotification, 'read_at') else None
            }, synchronize_session=False)
        db.session.commit()
        return jsonify({'success': True, 'updated': int(updated or 0)})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('يجب تسجيل الدخول كمدير للوصول لهذه الصفحة', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/admin/subjects')
@admin_required
def subjects_list():
    from app.models import Subject, Classroom
    # جلب الفلاتر
    search = request.args.get('q', '').strip()
    filter_type = request.args.get('type', 'name')
    filter_class = request.args.get('class', '')
    filter_teacher = request.args.get('teacher', '')
    # جلب المواد
    query = Subject.query
    if search:
        if filter_type == 'name':
            query = query.filter(Subject.name.ilike(f'%{search}%'))
        elif filter_type == 'id':
            if search.isdigit():
                query = query.filter(Subject.id == int(search))
        elif filter_type == 'teacher':
            # لاحقاً: البحث باسم المدرس
            pass
    subjects = query.all()
    data = []
    for subject in subjects:
        # تصفية حسب الفصل
        if filter_class:
            if not any(str(c.id) == filter_class for c in subject.classrooms):
                continue
        # تصفية حسب المدرس لاحقاً
        if filter_teacher:
            continue
        data.append({
            'id': subject.id,
            'name': subject.name,
            'class_count': len(subject.classrooms),
            'teacher_names': ', '.join([teacher.full_name for teacher in subject.teachers]) if subject.teachers else '-',
        })
    classes = Classroom.query.all()
    return render_template('admin/subjects.html', subjects=data, classes=classes, teachers=[])

@admin_bp.route('/admin/subjects/<int:subject_id>')
@admin_required
def subject_detail(subject_id):
    from app.models import Subject
    subject = Subject.query.get_or_404(subject_id)
    data = {
        'id': subject.id,
        'name': subject.name,
        'class_count': len(subject.classrooms)
    }
    classrooms = subject.classrooms  # قائمة الفصول المرتبطة
    teachers = subject.teachers  # المدرسون المرتبطون فعليًا
    return render_template('admin/subject_detail.html', subject=data, classrooms=classrooms, teachers=teachers)

@admin_bp.route('/admin/subjects/<int:subject_id>/delete', methods=['POST'])
@admin_required
def subject_delete(subject_id):
    from app.models import Subject
    subject = Subject.query.get_or_404(subject_id)
    from app import db
    db.session.delete(subject)
    db.session.commit()
    flash('تم حذف المادة بنجاح', 'success')
    return redirect(url_for('admin.subjects_list'))

@admin_bp.route('/admin/subjects/add', methods=['GET', 'POST'])
@admin_required
def subject_add():
    from app.models import Teacher, Subject
    classrooms = Classroom.query.all()
    teachers = Teacher.query.all()
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        classroom_ids = request.form.get('classrooms', '')
        classroom_ids = [cid for cid in classroom_ids.split(',') if cid.strip()]
        # إزالة التكرارات مع الحفاظ على الترتيب
        classroom_ids = list(dict.fromkeys(classroom_ids))
        teacher_ids = request.form.getlist('teacher_ids')  # قائمة المدرسين المختارين
        teacher_ids = list(dict.fromkeys([tid for tid in teacher_ids if str(tid).strip()]))
        if not name or not classroom_ids or not teacher_ids:
            flash('يرجى إدخال اسم المادة واختيار فصل واحد على الأقل واختيار مدرس واحد على الأقل', 'danger')
            return render_template('admin/subject_add.html', classrooms=classrooms, teachers=teachers)
        # إن كانت المادة موجودة بنفس الاسم نعيد استخدامها لتفادي التكرار
        subject = Subject.query.filter(Subject.name == name).first()
        created_new = False
        if not subject:
            subject = Subject(name=name)
            created_new = True
            db.session.add(subject)
        # تأكيد توفر معرّف للمادة الجديدة قبل استخدامه في استعلامات جدول الربط
        if created_new:
            db.session.flush()
        # ربط المدرسين بالمادة (بدون تكرار)
        for teacher_id in teacher_ids:
            teacher = Teacher.query.get(int(teacher_id))
            if teacher:
                # استخدام مجموعة يمنع التكرار تلقائيًا
                subject.teachers.add(teacher)
        # ربط الفصول بالمادة (بدون تكرار) مع فحص مباشر لجدول الربط
        from app.models.classroom_subjects import classroom_subjects
        # حوّل المعرفات إلى أعداد صحيحة وثبّت الترتيب مع إزالة التكرار
        classroom_ids = list(dict.fromkeys([int(cid) for cid in classroom_ids]))
        for class_id in classroom_ids:
            classroom = Classroom.query.get(class_id)
            if not classroom:
                continue
            # استعلام وجود مباشر على جدول الربط لتفادي أي إدراج مكرر
            exists = None
            if subject.id is not None:
                exists = db.session.query(classroom_subjects.c.classroom_id) \
                    .filter(
                        classroom_subjects.c.classroom_id == class_id,
                        classroom_subjects.c.subject_id == subject.id
                    ).first()
            if exists:
                continue
            # استخدام مجموعة يمنع التكرار تلقائيًا
            subject.classrooms.add(classroom)
        # حفظ مع التعامل مع أخطاء التكرار في جدول الربط
        try:
            db.session.commit()
        except Exception as e:
            from sqlalchemy.exc import IntegrityError
            db.session.rollback()
            if isinstance(e, IntegrityError):
                flash('هذه المادة مرتبطة بالفعل ببعض الفصول المحددة. لم يتم تكرار الربط المسبق.', 'warning')
            else:
                flash('حدث خطأ أثناء حفظ المادة. يرجى المحاولة مرة أخرى.', 'danger')
                return render_template('admin/subject_add.html', classrooms=classrooms, teachers=teachers)
        # تحديث عدد المواد لكل فصل تمت إضافة المادة له
        for class_id in classroom_ids:
            classroom = Classroom.query.get(int(class_id))
            if classroom:
                classroom.subjects_count = len(classroom.subjects)
        db.session.commit()
        # إنشاء إشعارات فورية للمدرسين المعينين بهذه المادة والفصول
        try:
            from app.models import User, TeacherNotification
            from app.models.admin_notification import AdminNotification
            # تجهيز خريطة الفصول لأسماء مقروءة
            selected_classes = [Classroom.query.get(int(cid)) for cid in classroom_ids]
            selected_classes = [c for c in selected_classes if c]
            class_names = [c.name for c in selected_classes]
            # رابط لواجهة المدرس لعرض الفصول/المواد
            notif_url = url_for('teacher_portal.classes')
            for teacher_id in teacher_ids:
                teacher = Teacher.query.get(int(teacher_id))
                if not teacher:
                    continue
                # إيجاد المستخدم المرتبط بالمدرس عبر البريد
                user = User.query.filter_by(email=teacher.email, role='teacher').first()
                if not user:
                    # سجل إشعارًا إداريًا لإبلاغ المدير بعدم وجود مستخدم للمدرّس
                    admin_title = f"تعذّر إرسال إشعار للمدرّس {teacher.full_name} (لا يوجد مستخدم Teacher مطابق)"
                    admin_body = f"المدرّس '{teacher.full_name}' بريدُه '{teacher.email or '-'}' ولا يوجد User بدور teacher مطابق. يرجى إنشاء حساب مستخدم لهذا المدرّس."
                    admin_url = url_for('admin.subject_detail', subject_id=subject.id)
                    db.session.add(AdminNotification(
                        recipient_user_id=current_user.id,
                        title=admin_title,
                        body=admin_body,
                        url=admin_url
                    ))
                    continue
                # إرسال إشعار لكل فصل محدد لزيادة الوضوح
                for c in selected_classes:
                    title = f"تم تعيينك لمادة {subject.name} في فصل {c.name}"
                    body = f"تم تعيينك لتدريس مادة {subject.name} في الفصل {c.name}. يمكنك عرض تفاصيل فصولك وموادك من صفحة الفصول."
                    n = TeacherNotification(
                        recipient_user_id=user.id,
                        title=title,
                        body=body,
                        url=notif_url
                    )
                    db.session.add(n)
            db.session.commit()
        except Exception as e:
            # لا نفشل العملية الأساسية إذا تعثّر إنشاء الإشعارات؛ نرجع بدون رفع الاستثناء
            db.session.rollback()
        # تجهيز أسماء الفصول لعرضها في الرسالة
        classroom_names = [Classroom.query.get(int(cid)).name for cid in classroom_ids if Classroom.query.get(int(cid))]
        return render_template('admin/subject_add.html', classrooms=classrooms, teachers=teachers, success_subject=name, success_classrooms=classroom_names)
    return render_template('admin/subject_add.html', classrooms=classrooms, teachers=teachers)

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('يجب تسجيل الدخول كمدير للوصول لهذه الصفحة', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/admin/dashboard')
@login_required
def dashboard():
    """لوحة تحكم المدير"""
    if current_user.role != 'admin':
        flash('غير مصرح لك بالوصول للوحة الإدارية', 'error')
        return redirect(url_for('auth.login'))
    
    # حساب الإحصائيات
    from app.models.teacher import Teacher
    
    total_teachers = Teacher.query.count()
    total_students = Student.query.count()
    
    # حساب الإشعارات غير المقروءة للمدير
    unread_notifications_count = AdminNotification.query.filter_by(
        recipient_user_id=current_user.id,
        is_read=False
    ).count()
    
    stats = {
        'attendance_today': 92,
        'attendance_percentage': 96,
        'total_students': total_students,
        'total_teachers': total_teachers,
        'absent_today': 13
    }
    return render_template('admin/dashboard.html', stats=stats, unread_notifications_count=unread_notifications_count)

# API endpoints للإشعارات
@admin_bp.route('/admin/api/notifications')
@login_required
@admin_required
def api_get_notifications():
    """الحصول على إشعارات المدير"""
    notifications = AdminNotification.query.filter_by(
        recipient_user_id=current_user.id
    ).order_by(AdminNotification.created_at.desc()).limit(20).all()
    
    return jsonify({
        'success': True,
        'notifications': [notif.to_dict() for notif in notifications]
    })

@admin_bp.route('/admin/api/notifications/count')
@login_required
@admin_required
def api_notifications_count():
    """عدد الإشعارات غير المقروءة"""
    count = AdminNotification.query.filter_by(
        recipient_user_id=current_user.id,
        is_read=False
    ).count()
    
    return jsonify({'count': count})


@admin_bp.route('/admin/api/notifications/mark-all-read', methods=['POST'])
@login_required
@admin_required
def api_mark_all_notifications_read():
    """تحديد جميع الإشعارات كمقروءة"""
    AdminNotification.query.filter_by(
        recipient_user_id=current_user.id,
        is_read=False
    ).update({'is_read': True})
    
    db.session.commit()
    
    return jsonify({'success': True})

@admin_bp.route('/admin/student/add', methods=['GET', 'POST'])
@admin_required
def student_add():
    from app.models import Student, Classroom
    from app.services.notification_service import NotificationTriggers
    from app import db
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        age = request.form.get('age') or None
        address = request.form.get('address', '').strip()
        guardian_phone = request.form.get('guardian_phone', '').strip()
        classroom_id = request.form.get('classroom_id') or None
        
        if not name:
            flash('اسم الطالب مطلوب', 'danger')
            return redirect(url_for('admin.student_add'))
        
        try:
            age = int(age) if age else None
        except ValueError:
            flash('العمر يجب أن يكون رقماً', 'danger')
            return redirect(url_for('admin.student_add'))
        
        try:
            classroom_id = int(classroom_id) if classroom_id else None
        except ValueError:
            flash('الفصل المختار غير صحيح', 'danger')
            return redirect(url_for('admin.student_add'))
        
        student = Student(
            name=name,
            age=age,
            address=address,
            guardian_phone=guardian_phone,
            classroom_id=classroom_id
        )
        
        db.session.add(student)
        db.session.commit()
        
        # Send notification about new student
        classroom = Classroom.query.get(classroom_id) if classroom_id else None
        classroom_name = classroom.name if classroom else 'غير محدد'
        NotificationTriggers.student_added(name, classroom_name, current_user.id)
        
        flash('تم إضافة الطالب بنجاح', 'success')
        return redirect(url_for('admin.students'))
    
    # GET request - show form
    classrooms = Classroom.query.all()
    return render_template('admin/student_add.html', classrooms=classrooms)


@admin_bp.route('/admin/maps')
@admin_required
def maps():
    return render_template('admin/maps.html')

from datetime import datetime

# قائمة الفصول الدراسية المؤقتة (تستخدم كذاكرة مؤقتة)
classes = [
    {'id': 1, 'name': 'الفصل الأول', 'student_count': 25, 'grade': 'الأول', 'fee': 2000, 'subject_count': 6, 'teacher_count': 4, 'type': 'ابتدائي', 'created_at': '2025-07-17'},
    {'id': 2, 'name': 'الفصل الثاني', 'student_count': 23, 'grade': 'الثاني', 'fee': 2100, 'subject_count': 7, 'teacher_count': 5, 'type': 'ابتدائي', 'created_at': '2025-07-17'},
    {'id': 3, 'name': 'الفصل الثالث', 'student_count': 20, 'grade': 'الثالث', 'fee': 2200, 'subject_count': 8, 'teacher_count': 5, 'type': 'ابتدائي', 'created_at': '2025-07-17'},
]

@admin_bp.route('/admin/classes')
@admin_required
def classes_list():
    from app.models import Classroom
    classes = Classroom.query.all()
    # تحديث عدد المواد لكل فصل ديناميكياً من العلاقة
    for class_ in classes:
        class_.subject_count = len(class_.subjects)
    
    # إعداد بيانات الرسم البياني
    chart_data = {
        'labels': [class_.name for class_ in classes],
        'data': [class_.student_count or 0 for class_ in classes]
    }
    
    return render_template('admin/classes.html', classes=classes, chart_data=chart_data)

@admin_bp.route('/admin/timetables')
@admin_required
def timetables_list():
    from app.models import Timetable, Classroom
    timetables = Timetable.query.order_by(Timetable.id.desc()).all()
    classes = Classroom.query.all()
    return render_template('admin/timetables.html', timetables=timetables, classes=classes)

@admin_bp.route('/admin/class/<int:class_id>')
@admin_required
def class_detail(class_id):
    from app.models import Classroom
    class_ = Classroom.query.get_or_404(class_id)
    # تحديث عدد المواد وأسمائها ديناميكياً من العلاقة
    class_.subject_count = len(class_.subjects)
    class_.subject_names = [subject.name for subject in class_.subjects]
    # حساب عدد المعلمين المرتبطين بهذا الفصل عبر المواد (بدون تكرار)
    try:
        teacher_ids = set()
        teacher_subjects_map = {}
        for subject in class_.subjects:
            for teacher in getattr(subject, 'teachers', []) or []:
                if hasattr(teacher, 'id'):
                    teacher_ids.add(teacher.id)
                    teacher_subjects_map.setdefault(teacher.id, set()).add(getattr(subject, 'name', ''))
        class_.teacher_count = len(teacher_ids)
        # تجهيز أسماء المعلمين وقائمة موادهم داخل هذا الفصل
        teacher_names = []
        teacher_details = []
        if teacher_ids:
            from app.models import teacher as teacher_model_module
            TeacherModel = getattr(teacher_model_module, 'Teacher', None)
            if TeacherModel is not None:
                teachers_q = TeacherModel.query.filter(TeacherModel.id.in_(teacher_ids)).all()
                for t in teachers_q:
                    display_name = getattr(t, 'full_name', getattr(t, 'name', f"مدرس #{t.id}"))
                    teacher_names.append(display_name)
                    subjects_for_teacher = sorted([s for s in teacher_subjects_map.get(t.id, set()) if s])
                    teacher_details.append({
                        'id': t.id,
                        'name': display_name,
                        'subjects': subjects_for_teacher,
                    })
    except Exception:
        class_.teacher_count = 0
        teacher_names = []
        teacher_details = []
    # جلب أسماء الطلاب المرتبطين بهذا الفصل
    student_names = [student.name for student in class_.students]
    # تمرير كل المواد للفصل
    subjects = class_.subjects
    return render_template('admin/class_detail.html', class_=class_, student_names=student_names, subjects=subjects, teacher_names=teacher_names, teacher_details=teacher_details)


@admin_bp.route('/admin/class/<int:class_id>/delete', methods=['GET', 'POST'])
@admin_required
def delete_class(class_id):
    from app.models import Classroom
    from app import db
    class_ = Classroom.query.get_or_404(class_id)
    db.session.delete(class_)
    db.session.commit()
    flash('تم حذف الفصل بنجاح', 'success')
    return redirect(url_for('admin.classes_list'))

@admin_bp.route('/admin/class/<int:class_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_class(class_id):
    from app.models import Classroom
    from app import db
    class_ = Classroom.query.get_or_404(class_id)
    # استخراج الاسم الإضافي من الاسم الحالي (إن وُجد)
    extra_name = ""
    if class_.name:
        base_name = f"{class_.grade} {class_.type}"
        if class_.name.startswith(base_name):
            extra_name = class_.name[len(base_name):].lstrip(" -")
    if request.method == 'POST':
        extra_name = request.form.get('name', '').strip()
        class_type = request.form.get('type', '').strip()
        grade = request.form.get('grade', '').strip()
        name = f"{grade} {class_type}"
        if extra_name:
            name = f"{name} - {extra_name}"
        class_.name = name
        class_.type = class_type
        class_.grade = grade
        class_.fee = int(request.form.get('fee', 0))
        class_.max_students = int(request.form.get('max_students', 0))
        db.session.commit()
        flash('تم تحديث معلومات الفصل بنجاح', 'success')
        return redirect(url_for('admin.classes_list'))
    return render_template('admin/edit_class.html', class_=class_, extra_name=extra_name)

@admin_bp.route('/admin/classes/add', methods=['GET', 'POST'])
@admin_required
def add_class():
    from app.models import Classroom
    from app import db
    if request.method == 'POST':
        extra_name = request.form.get('name', '').strip()
        class_type = request.form.get('type', '').strip()
        grade = request.form.get('grade', '').strip()
        name = f"{grade} {class_type}"
        if extra_name:
            name = f"{name} - {extra_name}"
        fee = int(request.form.get('fee', 0))
        max_students = int(request.form.get('max_students', 0))
        new_class = Classroom(
            name=name,
            type=class_type,
            grade=grade,
            fee=fee,
            max_students=max_students
        )
        db.session.add(new_class)
        db.session.commit()
        flash('تمت إضافة الفصل بنجاح', 'success')
        return redirect(url_for('admin.classes_list'))
    
    # جلب الفصول الموجودة لعرضها في القائمة المنسدلة
    existing_classes = Classroom.query.all()
    return render_template('admin/add_class.html', existing_classes=existing_classes)


@admin_bp.route('/admin/students')
@admin_required
def students():
    q = request.args.get('q', '').strip()
    classroom = request.args.get('classroom', '').strip()
    fees_paid = request.args.get('fees_paid', '')
    query = Student.query
    if q:
        query = query.filter(Student.name.ilike(f'%{q}%'))
    if classroom:
        # جلب الفصل بالاسم
        from app.models import Classroom
        classroom_obj = Classroom.query.filter_by(name=classroom).first()
        if classroom_obj:
            query = query.filter_by(classroom_id=classroom_obj.id)
        else:
            query = query.filter_by(classroom_id=0)  # لا يوجد فصل بهذا الاسم
    if fees_paid == '1':
        query = query.filter_by(fees_paid=True)
    elif fees_paid == '0':
        query = query.filter_by(fees_paid=False)
    students = query.order_by(Student.id.asc()).all()
    from app.models import Classroom
    classrooms = Classroom.query.all()
    return render_template('admin/students.html', students=students, classrooms=classrooms)

@admin_bp.route('/admin/student/<int:student_id>')
@admin_required
def student_detail(student_id):
    from app.models import Student
    student = Student.query.get(student_id)
    if not student:
        flash('الطالب غير موجود', 'danger')
        return redirect(url_for('admin.students'))
    # النتائج الأكاديمية (فارغة مؤقتاً)
    results = []
    return render_template('admin/student_detail.html', student=student, results=results)


@admin_bp.route('/admin/student/<int:student_id>/delete', methods=['POST'])
@admin_required
def student_delete(student_id):
    from app.models import Student
    student = Student.query.get_or_404(student_id)
    from app import db
    db.session.delete(student)
    db.session.commit()
    flash('تم حذف الطالب بنجاح', 'success')
    return redirect(url_for('admin.students'))

@admin_bp.route('/admin/student/<int:student_id>/edit', methods=['GET', 'POST'])
@admin_required
def student_edit(student_id):
    from app.models import Student
    student = Student.query.get_or_404(student_id)
    from app.models import Classroom
    if request.method == 'POST':
        student.name = request.form.get('name', '').strip()
        student.age = request.form.get('age') or None
        student.address = request.form.get('address', '').strip()
        student.guardian_phone = request.form.get('guardian_phone', '').strip()
        classroom_id = int(request.form.get('classroom'))
        student.classroom_id = classroom_id
        student.academic_notes = request.form.get('academic_notes', '').strip()
        student.attendance_percent = request.form.get('attendance_percent') or None
        student.absence_percent = request.form.get('absence_percent') or None
        # معالجة مبلغ الرسوم
        fees_amount_raw = request.form.get('fees_amount')
        try:
            fees_amount = float(fees_amount_raw) if fees_amount_raw else 0
        except ValueError:
            fees_amount = 0
        student.fees_amount = fees_amount
        # جلب رسوم الفصل
        class_fee = student.class_fee or 0
        # تحديث حالة السداد والمنطق المالي
        if fees_amount >= class_fee and class_fee > 0:
            student.fees_paid = True
            student.fees_amount = class_fee  # لا يتجاوز المبلغ
            student.remaining_fee = 0
            student.paid_percent = 100
        else:
            student.fees_paid = False
            student.remaining_fee = max(class_fee - fees_amount, 0)
            student.paid_percent = round((fees_amount / class_fee) * 100, 2) if class_fee else 0
        from app import db
        db.session.commit()
        flash('تم تحديث معلومات الطالب بنجاح', 'success')
        return redirect(url_for('admin.student_detail', student_id=student.id))
    classes = Classroom.query.all()
    return render_template('admin/student_edit.html', student=student, classes=classes)

@admin_bp.route('/admin/notifications')
@admin_required
def notifications_center():
    """صفحة مركز الإشعارات"""
    return render_template('admin/notifications.html')

@admin_bp.route('/admin/api/notifications/<int:notification_id>/read', methods=['POST'])
@admin_required
def api_mark_notification_read(notification_id):
    """تحديد إشعار واحد كمقروء"""
    try:
        from app.models.notification import Notification
        notification = Notification.query.filter_by(
            id=notification_id,
            recipient_user_id=current_user.id
        ).first_or_404()
        
        notification.mark_as_read()
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@admin_bp.route('/admin/api/notifications/<int:notification_id>', methods=['DELETE'])
@admin_required
def api_delete_notification(notification_id):
    """حذف إشعار واحد"""
    try:
        from app.models.notification import Notification
        notification = Notification.query.filter_by(
            id=notification_id,
            recipient_user_id=current_user.id
        ).first_or_404()
        
        db.session.delete(notification)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@admin_bp.route('/admin/api/notifications/bulk-read', methods=['POST'])
@admin_required
def api_bulk_mark_read():
    """تحديد عدة إشعارات كمقروءة"""
    try:
        from app.models.notification import Notification
        data = request.get_json()
        notification_ids = data.get('notification_ids', [])
        
        notifications = Notification.query.filter(
            Notification.id.in_(notification_ids),
            Notification.recipient_user_id == current_user.id
        ).all()
        
        for notification in notifications:
            notification.mark_as_read()
        
        db.session.commit()
        return jsonify({'success': True, 'marked_count': len(notifications)})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@admin_bp.route('/admin/api/notifications/bulk-delete', methods=['POST'])
@admin_required
def api_bulk_delete():
    """حذف عدة إشعارات"""
    try:
        from app.models.notification import Notification
        data = request.get_json()
        notification_ids = data.get('notification_ids', [])
        
        notifications = Notification.query.filter(
            Notification.id.in_(notification_ids),
            Notification.recipient_user_id == current_user.id
        ).all()
        
        for notification in notifications:
            db.session.delete(notification)
        
        db.session.commit()
        return jsonify({'success': True, 'deleted_count': len(notifications)})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500
