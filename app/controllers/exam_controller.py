from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from app import db
from app.models.exam_schedule import ExamSchedule, ExamScheduleHistory
from app.models.subject import Subject
from app.models.classroom import Classroom
from app.models.teacher import Teacher
from datetime import datetime, date, time
from sqlalchemy import or_, and_

# إنشاء البلوبرينت
exam_bp = Blueprint('exam', __name__, url_prefix='/exam')

@exam_bp.route('/')
@login_required
def index():
    """الصفحة الرئيسية لجداول الامتحانات"""
    # إحصائيات سريعة
    total_exams = ExamSchedule.query.count()
    upcoming_exams = ExamSchedule.query.filter(
        ExamSchedule.exam_date >= date.today(),
        ExamSchedule.status == 'مجدول'
    ).count()
    today_exams = ExamSchedule.query.filter(
        ExamSchedule.exam_date == date.today()
    ).count()
    
    # الامتحانات القريبة (الأسبوع القادم)
    from datetime import timedelta
    next_week = date.today() + timedelta(days=7)
    recent_exams = ExamSchedule.query.filter(
        and_(
            ExamSchedule.exam_date >= date.today(),
            ExamSchedule.exam_date <= next_week,
            ExamSchedule.status == 'مجدول'
        )
    ).order_by(ExamSchedule.exam_date, ExamSchedule.start_time).limit(5).all()
    
    return render_template('exam/index.html',
                         total_exams=total_exams,
                         upcoming_exams=upcoming_exams,
                         today_exams=today_exams,
                         recent_exams=recent_exams)

@exam_bp.route('/list')
@login_required
def exam_list():
    """قائمة جداول الامتحانات مع البحث والفلترة"""
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    # بناء الاستعلام الأساسي
    query = ExamSchedule.query
    
    # البحث النصي
    search = request.args.get('search', '').strip()
    if search:
        query = query.join(Subject).join(Classroom).join(Teacher).filter(
            or_(
                ExamSchedule.name.contains(search),
                Subject.name.contains(search),
                Classroom.name.contains(search),
                Teacher.name.contains(search)
            )
        )
    
    # فلترة بالحالة
    status_filter = request.args.get('status', '')
    if status_filter:
        query = query.filter(ExamSchedule.status == status_filter)
    
    # فلترة بالفصل
    classroom_filter = request.args.get('classroom_id', '', type=int)
    if classroom_filter:
        query = query.filter(ExamSchedule.classroom_id == classroom_filter)
    
    # فلترة بالمادة
    subject_filter = request.args.get('subject_id', '', type=int)
    if subject_filter:
        query = query.filter(ExamSchedule.subject_id == subject_filter)
    
    # فلترة بتاريخ الإضافة
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')
    if date_from:
        try:
            date_from_obj = datetime.strptime(date_from, '%Y-%m-%d').date()
            query = query.filter(ExamSchedule.created_at >= date_from_obj)
        except ValueError:
            pass
    if date_to:
        try:
            date_to_obj = datetime.strptime(date_to, '%Y-%m-%d').date()
            query = query.filter(ExamSchedule.created_at <= date_to_obj)
        except ValueError:
            pass
    
    # فلترة بتاريخ الامتحان
    exam_date_from = request.args.get('exam_date_from', '')
    exam_date_to = request.args.get('exam_date_to', '')
    if exam_date_from:
        try:
            exam_date_from_obj = datetime.strptime(exam_date_from, '%Y-%m-%d').date()
            query = query.filter(ExamSchedule.exam_date >= exam_date_from_obj)
        except ValueError:
            pass
    if exam_date_to:
        try:
            exam_date_to_obj = datetime.strptime(exam_date_to, '%Y-%m-%d').date()
            query = query.filter(ExamSchedule.exam_date <= exam_date_to_obj)
        except ValueError:
            pass
    
    # الترتيب
    sort_by = request.args.get('sort', 'exam_date')
    if sort_by == 'name':
        query = query.order_by(ExamSchedule.name)
    elif sort_by == 'created_at':
        query = query.order_by(ExamSchedule.created_at.desc())
    else:  # exam_date
        query = query.order_by(ExamSchedule.exam_date, ExamSchedule.start_time)
    
    # التصفح
    exams = query.paginate(page=page, per_page=per_page, error_out=False)
    
    # بيانات للفلاتر
    subjects = Subject.query.all()
    classrooms = Classroom.query.all()
    statuses = ['مجدول', 'جاري', 'منتهي', 'ملغي']
    
    return render_template('exam/list.html',
                         exams=exams,
                         subjects=subjects,
                         classrooms=classrooms,
                         statuses=statuses,
                         search=search,
                         status_filter=status_filter,
                         classroom_filter=classroom_filter,
                         subject_filter=subject_filter,
                         date_from=date_from,
                         date_to=date_to,
                         exam_date_from=exam_date_from,
                         exam_date_to=exam_date_to,
                         sort_by=sort_by)

@exam_bp.route('/add', methods=['GET', 'POST'])
@login_required
def add_exam():
    """إضافة جدول امتحان جديد"""
    if request.method == 'POST':
        try:
            # استلام البيانات من النموذج
            name = request.form.get('name')
            subject_id = request.form.get('subject_id', type=int)
            classroom_id = request.form.get('classroom_id', type=int)
            teacher_id = request.form.get('teacher_id', type=int)
            exam_date = datetime.strptime(request.form.get('exam_date'), '%Y-%m-%d').date()
            start_time = datetime.strptime(request.form.get('start_time'), '%H:%M').time()
            end_time = datetime.strptime(request.form.get('end_time'), '%H:%M').time()
            exam_room = request.form.get('exam_room')
            exam_type = request.form.get('exam_type', 'تجريبي')
            status = request.form.get('status', 'مجدول')
            syllabus = request.form.get('syllabus', '')
            allowed_materials = request.form.get('allowed_materials', '')
            notes = request.form.get('notes', '')
            
            # التحقق من صحة الأوقات
            if end_time <= start_time:
                flash('خطأ: وقت البداية يجب أن يكون أقل من وقت النهاية', 'error')
                # إعادة تحميل الصفحة مع البيانات
                subjects = Subject.query.all()
                classrooms = Classroom.query.all()
                teachers = Teacher.query.all()  # جلب جميع المدرسين من قاعدة البيانات
                return render_template('exam/add.html', 
                                     subjects=subjects, 
                                     classrooms=classrooms, 
                                     teachers=teachers,
                                     form_data=request.form)
            
            # حساب مدة الامتحان بالدقائق
            start_datetime = datetime.combine(exam_date, start_time)
            end_datetime = datetime.combine(exam_date, end_time)
            duration_minutes = int((end_datetime - start_datetime).total_seconds() / 60)
            
            # التحقق من التعارضات
            conflicts = check_conflicts(classroom_id, teacher_id, exam_date, start_time, end_time)
            if conflicts:
                flash(f'تعارض في الجدول: {conflicts}', 'warning')
                # إعادة تحميل الصفحة مع البيانات
                subjects = Subject.query.all()
                classrooms = Classroom.query.all()
                teachers = Teacher.query.all()  # جلب جميع المدرسين من قاعدة البيانات
                return render_template('exam/add.html', 
                                     subjects=subjects, 
                                     classrooms=classrooms, 
                                     teachers=teachers,
                                     form_data=request.form)
            
            # إنشاء جدول امتحان جديد
            exam = ExamSchedule(
                name=name,
                subject_id=subject_id,
                classroom_id=classroom_id,
                teacher_id=teacher_id,
                exam_date=exam_date,
                start_time=start_time,
                end_time=end_time,
                duration_minutes=duration_minutes,
                exam_room=exam_room,
                exam_type=exam_type,
                status=status,
                syllabus=syllabus,
                allowed_materials=allowed_materials,
                notes=notes,
                created_by=current_user.id
            )
            
            db.session.add(exam)
            db.session.commit()
            
            # تسجيل الإضافة في السجل
            log_exam_change(exam.id, 'إضافة', {}, exam.to_dict(), current_user.id)
            
            flash('تم إضافة جدول الامتحان بنجاح', 'success')
            return redirect(url_for('exam.view_exam', exam_id=exam.id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'حدث خطأ: {str(e)}', 'error')
    
    # عرض نموذج الإضافة
    subjects = Subject.query.all()
    classrooms = Classroom.query.all()
    teachers = Teacher.query.all()  # جلب جميع المدرسين من قاعدة البيانات
    
    return render_template('exam/add.html', 
                         subjects=subjects, 
                         classrooms=classrooms, 
                         teachers=teachers)

@exam_bp.route('/edit/<int:exam_id>', methods=['GET', 'POST'])
@login_required
def edit_exam(exam_id):
    """تعديل جدول امتحان"""
    exam = ExamSchedule.query.get_or_404(exam_id)
    
    if request.method == 'POST':
        try:
            # حفظ البيانات القديمة للسجل
            old_data = exam.to_dict()
            
            # تحديث البيانات
            exam.name = request.form.get('name', '').strip()
            exam.subject_id = request.form.get('subject_id', type=int)
            exam.classroom_id = request.form.get('classroom_id', type=int)
            exam.teacher_id = request.form.get('teacher_id', type=int)
            exam.exam_date = datetime.strptime(request.form.get('exam_date'), '%Y-%m-%d').date()
            exam.start_time = datetime.strptime(request.form.get('start_time'), '%H:%M').time()
            exam.end_time = datetime.strptime(request.form.get('end_time'), '%H:%M').time()
            exam.exam_room = request.form.get('exam_room', '').strip()
            exam.exam_type = request.form.get('exam_type', 'تحريري')
            exam.status = request.form.get('status', 'مجدول')
            exam.syllabus = request.form.get('syllabus', '').strip()
            exam.allowed_materials = request.form.get('allowed_materials', '').strip()
            exam.notes = request.form.get('notes', '').strip()
            
            # حساب مدة الامتحان بالدقائق
            start_datetime = datetime.combine(exam.exam_date, exam.start_time)
            end_datetime = datetime.combine(exam.exam_date, exam.end_time)
            exam.duration_minutes = int((end_datetime - start_datetime).total_seconds() / 60)
            
            # التحقق من صحة الأوقات
            if exam.end_time <= exam.start_time:
                flash('خطأ: وقت البداية يجب أن يكون أقل من وقت النهاية', 'error')
                # إعادة تحميل الصفحة مع البيانات
                subjects = Subject.query.all()
                classrooms = Classroom.query.all()
                teachers = Teacher.query.all()
                exam_types = ['تحريري', 'شفهي', 'عملي', 'مشروع']
                statuses = ['مجدول', 'جاري', 'منتهي', 'ملغي']
                return render_template('exam/edit.html',
                                     exam=exam,
                                     subjects=subjects,
                                     classrooms=classrooms,
                                     teachers=teachers,
                                     exam_types=exam_types,
                                     statuses=statuses)
            
            # التحقق من التعارضات (مع استثناء الامتحان الحالي)
            conflicts = check_conflicts(exam.classroom_id, exam.teacher_id, exam.exam_date, exam.start_time, exam.end_time, exam.id)
            if conflicts:
                flash(f'تعارض في الجدول: {conflicts}', 'warning')
                # إعادة تحميل الصفحة مع البيانات
                subjects = Subject.query.all()
                classrooms = Classroom.query.all()
                teachers = Teacher.query.all()
                exam_types = ['تحريري', 'شفهي', 'عملي', 'مشروع']
                statuses = ['مجدول', 'جاري', 'منتهي', 'ملغي']
                return render_template('exam/edit.html',
                                     exam=exam,
                                     subjects=subjects,
                                     classrooms=classrooms,
                                     teachers=teachers,
                                     exam_types=exam_types,
                                     statuses=statuses)
            
            db.session.commit()
            
            # تسجيل التعديل في السجل
            log_exam_change(exam.id, 'تعديل', old_data, exam.to_dict(), current_user.id)
            
            flash('تم تحديث جدول الامتحان بنجاح', 'success')
            
            # إذا كان الطلب AJAX، إرجاع JSON
            if request.headers.get('Content-Type') == 'application/json' or request.is_json:
                return jsonify({
                    'success': True,
                    'message': 'تم تحديث جدول الامتحان بنجاح',
                    'exam': exam.to_dict(),
                    'calendar_update': True  # إشارة لتحديث التقويم
                })
            
            return redirect(url_for('exam.exam_list'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'حدث خطأ: {str(e)}', 'error')
    
    # GET request - عرض النموذج
    subjects = Subject.query.all()
    classrooms = Classroom.query.all()
    teachers = Teacher.query.all()
    exam_types = ['تحريري', 'شفهي', 'عملي', 'مشروع']
    statuses = ['مجدول', 'جاري', 'منتهي', 'ملغي']
    
    return render_template('exam/edit.html',
                         exam=exam,
                         subjects=subjects,
                         classrooms=classrooms,
                         teachers=teachers,
                         exam_types=exam_types,
                         statuses=statuses)

@exam_bp.route('/view/<int:exam_id>')
@login_required
def view_exam(exam_id):
    """عرض تفاصيل جدول امتحان"""
    exam = ExamSchedule.query.get_or_404(exam_id)
    history = ExamScheduleHistory.query.filter_by(exam_schedule_id=exam_id).order_by(ExamScheduleHistory.changed_at.desc()).all()
    
    return render_template('exam/view.html', exam=exam, history=history)

@exam_bp.route('/delete/<int:exam_id>', methods=['POST'])
@login_required
def delete_exam(exam_id):
    """حذف جدول امتحان"""
    exam = ExamSchedule.query.get_or_404(exam_id)
    
    try:
        # تسجيل الحذف في السجل
        log_exam_change(exam.id, 'حذف', exam.to_dict(), {}, current_user.id)
        
        db.session.delete(exam)
        db.session.commit()
        
        flash('تم حذف جدول الامتحان بنجاح', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'حدث خطأ: {str(e)}', 'error')
    
    return redirect(url_for('exam.exam_list'))

@exam_bp.route('/calendar')
@login_required
def calendar():
    """عرض الامتحانات في تقويم"""
    # الحصول على الشهر والسنة من الطلب
    month = request.args.get('month', date.today().month, type=int)
    year = request.args.get('year', date.today().year, type=int)
    
    # الحصول على امتحانات الشهر
    from calendar import monthrange
    start_date = date(year, month, 1)
    end_date = date(year, month, monthrange(year, month)[1])
    
    exams = ExamSchedule.query.filter(
        and_(
            ExamSchedule.exam_date >= start_date,
            ExamSchedule.exam_date <= end_date
        )
    ).order_by(ExamSchedule.exam_date, ExamSchedule.start_time).all()
    
    # تحويل الامتحانات إلى قواميس للـ JSON
    exams_dict = [exam.to_dict() for exam in exams]
    
    return render_template('exam/calendar.html',
                         exams=exams_dict,
                         current_month=month,
                         current_year=year)

@exam_bp.route('/calendar/data')
@login_required
def calendar_data():
    """إرجاع بيانات الامتحانات كـ JSON للتحديث الديناميكي"""
    # الحصول على الشهر والسنة من الطلب
    month = request.args.get('month', date.today().month, type=int)
    year = request.args.get('year', date.today().year, type=int)
    
    # الحصول على امتحانات الشهر
    from calendar import monthrange
    start_date = date(year, month, 1)
    end_date = date(year, month, monthrange(year, month)[1])
    
    exams = ExamSchedule.query.filter(
        and_(
            ExamSchedule.exam_date >= start_date,
            ExamSchedule.exam_date <= end_date
        )
    ).order_by(ExamSchedule.exam_date, ExamSchedule.start_time).all()
    
    # تحويل الامتحانات إلى قواميس مع الحالة الديناميكية
    exams_dict = []
    for exam in exams:
        exam_dict = exam.to_dict()
        # إضافة الحالة الديناميكية
        exam_dict['dynamic_status'] = exam.calculate_dynamic_status()
        exam_dict['status'] = exam_dict['dynamic_status']  # استخدام الحالة الديناميكية
        exams_dict.append(exam_dict)
    
    return jsonify(exams_dict)

@exam_bp.route('/update_status', methods=['POST'])
@login_required
def update_status():
    """تحديث سريع لحالة الامتحان"""
    try:
        data = request.get_json()
        exam_id = data.get('exam_id')
        new_status = data.get('status')
        
        exam = ExamSchedule.query.get_or_404(exam_id)
        old_status = exam.status
        
        # حفظ البيانات القديمة
        old_data = exam.to_dict()
        
        # تحديث الحالة
        exam.status = new_status
        exam.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        # تسجيل التغيير
        log_exam_change(exam.id, 'تغيير الحالة', old_data, exam.to_dict(), current_user.id)
        
        return jsonify({
            'success': True,
            'message': f'تم تغيير الحالة من {old_status} إلى {new_status}',
            'exam': exam.to_dict(),
            'old_status': old_status,
            'new_status': new_status
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'حدث خطأ: {str(e)}'
        }), 500

# دوال مساعدة
def check_conflicts(classroom_id, teacher_id, exam_date, start_time, end_time, exclude_id=None):
    """التحقق من التعارضات في الجداول"""
    conflicts = []
    
    # التحقق من تعارض الفصل
    classroom_conflict = ExamSchedule.query.filter(
        ExamSchedule.classroom_id == classroom_id,
        ExamSchedule.exam_date == exam_date,
        ExamSchedule.status != 'ملغي',
        or_(
            and_(ExamSchedule.start_time <= start_time, ExamSchedule.end_time > start_time),
            and_(ExamSchedule.start_time < end_time, ExamSchedule.end_time >= end_time),
            and_(ExamSchedule.start_time >= start_time, ExamSchedule.end_time <= end_time)
        )
    )
    
    if exclude_id:
        classroom_conflict = classroom_conflict.filter(ExamSchedule.id != exclude_id)
    
    if classroom_conflict.first():
        conflicts.append('الفصل محجوز في نفس الوقت')
    
    # التحقق من تعارض المدرس
    teacher_conflict = ExamSchedule.query.filter(
        ExamSchedule.teacher_id == teacher_id,
        ExamSchedule.exam_date == exam_date,
        ExamSchedule.status != 'ملغي',
        or_(
            and_(ExamSchedule.start_time <= start_time, ExamSchedule.end_time > start_time),
            and_(ExamSchedule.start_time < end_time, ExamSchedule.end_time >= end_time),
            and_(ExamSchedule.start_time >= start_time, ExamSchedule.end_time <= end_time)
        )
    )
    
    if exclude_id:
        teacher_conflict = teacher_conflict.filter(ExamSchedule.id != exclude_id)
    
    if teacher_conflict.first():
        conflicts.append('المدرس لديه امتحان آخر في نفس الوقت')
    
    return ', '.join(conflicts) if conflicts else None

def log_exam_change(exam_id, action, old_data, new_data, user_id):
    """تسجيل التغييرات في السجل"""
    history = ExamScheduleHistory(
        exam_schedule_id=exam_id,
        action=action,
        old_data=old_data,
        new_data=new_data,
        changed_by=user_id
    )
    db.session.add(history)
    db.session.commit()
