from flask import Blueprint, render_template, session, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.models import Student
from functools import wraps

admin_bp = Blueprint('admin', __name__)

from app.models import Subject, Classroom
from app import db

import requests
from flask import jsonify

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get('user_role') != 'admin':
            flash('يجب تسجيل الدخول كمدير للوصول لهذه الصفحة', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/admin/translator')
@admin_required
def translator_page():
    return render_template('admin/translator.html')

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

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get('user_role') != 'admin':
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
            'teacher_name': '-',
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
    teachers = []  # لاحقًا: المدرسون المرتبطون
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
    classrooms = Classroom.query.all()
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        classroom_ids = request.form.get('classrooms', '')
        classroom_ids = [cid for cid in classroom_ids.split(',') if cid.strip()]
        if not name or not classroom_ids:
            flash('يرجى إدخال اسم المادة واختيار فصل واحد على الأقل', 'danger')
            return render_template('admin/subject_add.html', classrooms=classrooms)
        subject = Subject(name=name)
        for class_id in classroom_ids:
            classroom = Classroom.query.get(int(class_id))
            if classroom:
                subject.classrooms.append(classroom)
        db.session.add(subject)
        db.session.commit()
        # تحديث عدد المواد لكل فصل تمت إضافة المادة له
        for class_id in classroom_ids:
            classroom = Classroom.query.get(int(class_id))
            if classroom:
                classroom.subjects_count = len(classroom.subjects)
        db.session.commit()
        # تجهيز أسماء الفصول لعرضها في الرسالة
        classroom_names = [Classroom.query.get(int(cid)).name for cid in classroom_ids if Classroom.query.get(int(cid))]
        return render_template('admin/subject_add.html', classrooms=classrooms, success_subject=name, success_classrooms=classroom_names)
    return render_template('admin/subject_add.html', classrooms=classrooms)

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get('user_role') != 'admin':
            flash('يجب تسجيل الدخول كمدير للوصول لهذه الصفحة', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/admin/dashboard')
@admin_required
def dashboard():
    # يمكن لاحقاً تمرير بيانات إحصائية حقيقية
    stats = {
        'attendance_today': 92,
        'attendance_percentage': 96,
        'total_students': 320,
        'absent_today': 13
    }
    return render_template('admin/dashboard.html', stats=stats)

@admin_bp.route('/admin/student/add', methods=['GET', 'POST'])
@admin_required
def student_add():
    from app.models import Student, Classroom
    from app import db
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        age = request.form.get('age') or None
        address = request.form.get('address', '').strip()
        guardian_phone = request.form.get('guardian_phone', '').strip()
        classroom_id = int(request.form.get('classroom'))
        classroom_obj = Classroom.query.get(classroom_id)
        class_fee = classroom_obj.fee if classroom_obj else 0
        academic_notes = request.form.get('academic_notes', '').strip()
        attendance_percent = request.form.get('attendance_percent') or None
        absence_percent = request.form.get('absence_percent') or None
        fees_amount = float(request.form.get('fees_amount') or 0)
        fees_paid = fees_amount >= class_fee
        paid_percent = round((fees_amount/class_fee)*100, 2) if class_fee else 0
        remaining_fee = max(class_fee - fees_amount, 0)
        student = Student(
            name=name,
            age=age,
            address=address,
            guardian_phone=guardian_phone,
            classroom_id=classroom_id,
            class_fee=class_fee,
            fees_amount=fees_amount,
            fees_paid=fees_paid,
            paid_percent=paid_percent,
            remaining_fee=remaining_fee,
            academic_notes=academic_notes,
            attendance_percent=attendance_percent,
            absence_percent=absence_percent
        )
        db.session.add(student)
        # زيادة عدد الطلاب في الفصل المرتبط
        if classroom_obj:
            if hasattr(classroom_obj, 'student_count'):
                classroom_obj.student_count = (classroom_obj.student_count or 0) + 1
            else:
                # إذا لم يوجد الحقل student_count، أضفه في قاعدة البيانات والموديل أولاً
                pass
        db.session.commit()
        flash('تم إضافة الطالب بنجاح', 'success')
        return redirect(url_for('admin.students'))
    # جلب قائمة الفصول من قاعدة البيانات
    classes = Classroom.query.all()
    return render_template('admin/student_add.html', classes=classes)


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
    return render_template('admin/classes.html', classes=classes)

@admin_bp.route('/admin/class/<int:class_id>')
@admin_required
def class_detail(class_id):
    from app.models import Classroom
    class_ = Classroom.query.get_or_404(class_id)
    # تحديث عدد المواد وأسمائها ديناميكياً من العلاقة
    class_.subject_count = len(class_.subjects)
    class_.subject_names = [subject.name for subject in class_.subjects]
    # جلب أسماء الطلاب المرتبطين بهذا الفصل
    student_names = [student.name for student in class_.students]
    # تمرير كل المواد للفصل
    subjects = class_.subjects
    return render_template('admin/class_detail.html', class_=class_, student_names=student_names, subjects=subjects)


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
    return render_template('admin/add_class.html')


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
