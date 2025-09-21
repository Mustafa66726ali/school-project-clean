# استيراد النماذج من الملفات المنفصلة
from .user import User
from .student import Student
from .student_result import StudentResult
from .classroom import Classroom
from .subject import Subject
from .teacher import Teacher
from .worker import Worker
from .salary_payment import SalaryPayment
from .teacher_bonus import TeacherBonus
from .teacher_advance import TeacherAdvance
from .timetable import Timetable
from .exam_schedule import ExamSchedule, ExamScheduleHistory
from .test_schedule import TestSchedule
from .financial import StudentFee, Revenue, Expense, FinancialSummary
from .attendance import Attendance
from .grade import Grade
from .teacher_attendance import TeacherAttendance
from .approved_result import ApprovedResult
from .message import Message
from .teacher_notification import TeacherNotification
from .admin_notification import AdminNotification
from .notification_type import NotificationType
from .notification import Notification
from .notification_setting import NotificationSetting
from .school_settings import SchoolSettings
from .archive import ArchiveBatch, ArchiveSnapshot
from .online_registration import OnlineRegistration
from .branch import Branch
from .landing import (
    LandingPage,
    LandingActivity,
    LandingStaff,
    LandingGallery,
    LandingService,
    LandingLevel,
    LandingExamCard,
)
