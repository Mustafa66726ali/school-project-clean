#!/usr/bin/env python
# -*- coding: utf-8 -*-
from app import create_app
from app.models import ExamSchedule, Classroom, Subject, Teacher, User
from app import db
from datetime import datetime, time

app = create_app()
app.app_context().push()

# Get first classroom, subject, teacher, and user
classroom = Classroom.query.first()
subject = Subject.query.first()
teacher = Teacher.query.first()
user = User.query.first()

if classroom and subject and teacher and user:
    # Create test exam
    exam = ExamSchedule(
        name='امتحان تجريبي',
        classroom_id=classroom.id,
        subject_id=subject.id,
        teacher_id=teacher.id,
        exam_date=datetime(2025, 9, 14),
        start_time=time(8, 0),
        end_time=time(9, 30),
        duration_minutes=90,
        exam_room='قاعة 1',
        status='مجدول',
        notes='اليوم: السبت | الحصة: 1',
        created_by=user.id
    )
    db.session.add(exam)
    db.session.commit()
    print('Test exam added successfully')
else:
    print('Missing required data: classroom, subject, teacher, or user')
