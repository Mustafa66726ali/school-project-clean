from app import db
from datetime import datetime

class ExamSchedule(db.Model):
    """نموذج جداول الامتحانات"""
    __tablename__ = 'exam_schedules'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, comment='اسم الجدول')
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False, comment='المادة')
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'), nullable=False, comment='الفصل')
    teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'), nullable=False, comment='المدرس المسؤول')
    
    # معلومات الامتحان
    exam_date = db.Column(db.Date, nullable=False, comment='تاريخ الامتحان')
    start_time = db.Column(db.Time, nullable=False, comment='وقت البداية')
    end_time = db.Column(db.Time, nullable=False, comment='وقت النهاية')
    duration_minutes = db.Column(db.Integer, nullable=False, comment='المدة بالدقائق')
    
    # مكان الامتحان
    exam_room = db.Column(db.String(100), nullable=False, comment='قاعة الامتحان')
    exam_type = db.Column(db.String(50), nullable=False, default='تحريري', comment='نوع الامتحان')
    # تمييز صريح بين اختبار/امتحان
    is_test = db.Column(db.Boolean, nullable=False, default=False, comment='هل هو اختبار/كويز؟')
    
    # حالة الامتحان
    status = db.Column(db.String(20), nullable=False, default='مجدول', comment='حالة الامتحان')
    
    # تفاصيل إضافية
    syllabus = db.Column(db.Text, comment='المنهج المطلوب')
    allowed_materials = db.Column(db.Text, comment='الأدوات المسموحة')
    notes = db.Column(db.Text, comment='ملاحظات خاصة')
    # الدرجات
    min_mark = db.Column(db.Numeric(5,2), nullable=True, comment='الدرجة الصغرى')
    max_mark = db.Column(db.Numeric(5,2), nullable=True, comment='الدرجة الكبرى')
    
    # معلومات النظام
    created_at = db.Column(db.DateTime, default=datetime.utcnow, comment='تاريخ الإضافة')
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment='تاريخ التحديث')
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, comment='المستخدم الذي أضاف الجدول')
    
    # العلاقات
    subject = db.relationship('Subject', backref='exam_schedules', lazy=True)
    classroom = db.relationship('Classroom', backref='exam_schedules', lazy=True)
    teacher = db.relationship('Teacher', backref='exam_schedules', lazy=True)
    creator = db.relationship('User', backref='created_exam_schedules', lazy=True)
    
    def __repr__(self):
        return f'<ExamSchedule {self.name}>'
    
    @property
    def status_color(self):
        """إرجاع لون الحالة للعرض في الواجهة (باستخدام الحالة الديناميكية)"""
        colors = {
            'مجدول': '#3498db',
            'جاري': '#f39c12', 
            'منتهي': '#27ae60',
            'ملغي': '#e74c3c',
            'اليوم': '#9b59b6'  # لون بنفسجي للامتحانات اليوم
        }
        return colors.get(self.dynamic_status, '#95a5a6')
    
    @property
    def exam_datetime(self):
        """دمج التاريخ والوقت"""
        from datetime import datetime, time
        return datetime.combine(self.exam_date, self.start_time)
    
    def calculate_dynamic_status(self):
        """حساب الحالة الديناميكية بناءً على التاريخ والوقت الحالي"""
        from datetime import datetime, date, time
        
        # إذا كان ملغي يدوياً، يبقى ملغي
        if hasattr(self, '_is_cancelled') and self._is_cancelled:
            return 'ملغي'
        
        now = datetime.now()
        today = date.today()
        current_time = now.time()
        
        # دمج تاريخ ووقت بداية ونهاية الامتحان
        exam_start_datetime = datetime.combine(self.exam_date, self.start_time)
        exam_end_datetime = datetime.combine(self.exam_date, self.end_time)
        
        # منطق تحديد الحالة
        if exam_end_datetime < now:
            # انتهى الامتحان
            return 'منتهي'
        elif exam_start_datetime <= now <= exam_end_datetime:
            # الامتحان جاري الآن
            return 'جاري'
        elif self.exam_date == today and exam_start_datetime > now:
            # اليوم ولم يبدأ بعد
            return 'اليوم'
        elif exam_start_datetime > now:
            # مجدول في المستقبل
            return 'مجدول'
        else:
            # حالة افتراضية
            return 'مجدول'
    
    @property
    def dynamic_status(self):
        """الحالة الديناميكية الحالية"""
        return self.calculate_dynamic_status()
    
    def update_status(self):
        """تحديث حالة الامتحان في قاعدة البيانات"""
        new_status = self.calculate_dynamic_status()
        if self.status != new_status:
            self.status = new_status
            self.updated_at = datetime.utcnow()
            return True
        return False
    
    def cancel_exam(self):
        """إلغاء الامتحان"""
        self._is_cancelled = True
        self.status = 'ملغي'
        self.updated_at = datetime.utcnow()
    
    def reactivate_exam(self):
        """إعادة تفعيل الامتحان"""
        self._is_cancelled = False
        self.update_status()
    
    @property
    def is_upcoming(self):
        """التحقق من أن الامتحان قادم"""
        return self.dynamic_status in ['مجدول', 'اليوم']
    
    @property
    def is_today(self):
        """التحقق من أن الامتحان اليوم"""
        from datetime import date
        return self.exam_date == date.today()
    
    def to_dict(self):
        """تحويل البيانات إلى قاموس للـ JSON (باستخدام الحالة الديناميكية)"""
        # تحديث الحالة قبل الإرجاع
        dynamic_status = self.dynamic_status
        
        return {
            'id': self.id,
            'name': self.name,
            'subject': self.subject.name if self.subject else '',
            'classroom': self.classroom.name if self.classroom else '',
            'teacher': self.teacher.full_name if self.teacher else '',
            'exam_date': self.exam_date.strftime('%Y-%m-%d'),
            'start_time': self.start_time.strftime('%H:%M'),
            'end_time': self.end_time.strftime('%H:%M'),
            'exam_room': self.exam_room,
            'exam_type': self.exam_type,
            'is_test': bool(self.is_test),
            'status': dynamic_status,  # استخدام الحالة الديناميكية
            'status_color': self.status_color,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M'),
            'min_mark': float(self.min_mark) if self.min_mark is not None else None,
            'max_mark': float(self.max_mark) if self.max_mark is not None else None,
            'is_upcoming': self.is_upcoming,
            'is_today': self.is_today
        }


class ExamScheduleHistory(db.Model):
    """سجل تعديلات جداول الامتحانات"""
    __tablename__ = 'exam_schedule_history'
    
    id = db.Column(db.Integer, primary_key=True)
    exam_schedule_id = db.Column(db.Integer, db.ForeignKey('exam_schedules.id'), nullable=False)
    action = db.Column(db.String(50), nullable=False, comment='نوع العملية')
    old_data = db.Column(db.JSON, comment='البيانات القديمة')
    new_data = db.Column(db.JSON, comment='البيانات الجديدة')
    changed_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    changed_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # العلاقات
    exam_schedule = db.relationship('ExamSchedule', backref='history', lazy=True)
    user = db.relationship('User', backref='exam_changes', lazy=True)
    
    def __repr__(self):
        return f'<ExamScheduleHistory {self.action} by {self.user.username}>'
