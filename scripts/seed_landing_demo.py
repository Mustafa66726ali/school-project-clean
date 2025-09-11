import os, sys
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app import create_app, db
from app.models import (
    LandingPage,
    LandingService,
    LandingLevel,
    LandingActivity,
    LandingExamCard,
    LandingStaff,
    LandingGallery,
)


def upsert_landing_page():
    lp = LandingPage.query.order_by(LandingPage.id.asc()).first()
    if not lp:
        lp = LandingPage()
        db.session.add(lp)
    # Basic hero and theme
    lp.hero_title = lp.hero_title or 'مرحبًا بكم في مدرستنا'
    lp.hero_subtitle = lp.hero_subtitle or 'تعليم متميز، بيئة آمنة، مستقبل مشرق'
    lp.cta_register_text = lp.cta_register_text or 'التسجيل الإلكتروني'
    lp.cta_results_text = lp.cta_results_text or 'الاستعلام عن النتائج'

    # Toggles
    lp.show_quick_ctas = True
    lp.show_gallery = True
    lp.show_bank_footer = True
    lp.show_services = True
    lp.show_levels = True
    lp.show_activities = True
    lp.show_timetables = True
    lp.show_exam_schedules = True
    lp.show_about = True
    lp.show_staff = True

    # Links
    lp.timetable_basic_link = lp.timetable_basic_link or '/timetables/basic'
    lp.timetable_middle_link = lp.timetable_middle_link or '/timetables/middle'
    lp.timetable_high_link = lp.timetable_high_link or '/timetables/high'
    lp.exam_basic_link = lp.exam_basic_link or '/exam/list?stage=basic'
    lp.exam_middle_link = lp.exam_middle_link or '/exam/list?stage=middle'
    lp.exam_high_link = lp.exam_high_link or '/exam/list?stage=high'

    # About + map
    lp.about_text = lp.about_text or 'مدرسة شاملة تقدم برامج تعليمية وأنشطة ومؤتمرات متميزة لجميع المستويات.'
    if not lp.contact_map_embed:
        lp.contact_map_embed = (
            '<iframe src="https://maps.google.com/maps?q=Riyadh&t=&z=13&ie=UTF8&iwloc=&output=embed" '
            'width="100%" height="300" style="border:0;" allowfullscreen="" loading="lazy"></iframe>'
        )
    return lp


def seed_services():
    if LandingService.query.count() == 0:
        items = [
            dict(title='التسجيل الإلكتروني', body_text='سجّل أبناءك إلكترونياً بخطوات سهلة وبسيطة.', icon_class='fas fa-user-plus', link_url='/admin/online-registration', order_index=1),
            dict(title='النتائج والشهادات', body_text='اعرف نتائج الاختبارات فور إصدارها.', icon_class='fas fa-award', link_url='/results', order_index=2),
            dict(title='المكتبة والأنشطة', body_text='أنشطة إثرائية ومكتبة رقمية للطلاب.', icon_class='fas fa-book-open', link_url='#', order_index=3),
        ]
        for it in items:
            db.session.add(LandingService(**it, is_active=True))


def seed_levels():
    if LandingLevel.query.count() == 0:
        items = [
            dict(name='المرحلة الأساسية', body_text='تهيئة قوية في المهارات الأساسية.', link_url='/timetables/basic', order_index=1),
            dict(name='المرحلة المتوسطة', body_text='تنمية القدرات وبناء الشخصية.', link_url='/timetables/middle', order_index=2),
            dict(name='المرحلة الثانوية', body_text='تأهيل للجامعة وسوق العمل.', link_url='/timetables/high', order_index=3),
        ]
        for it in items:
            db.session.add(LandingLevel(**it, is_active=True))


def seed_activities():
    if LandingActivity.query.count() == 0:
        items = [
            dict(title='حفل التفوق', body_text='تكريم المتفوقين في جميع المراحل.', category='activity', order_index=1,
                 youtube_url='https://www.youtube.com/watch?v=dQw4w9WgXcQ'),
            dict(title='نادي الروبوت', body_text='ابتكارات طلابية في الذكاء الاصطناعي.', category='initiative', order_index=2),
            dict(title='مؤتمر العلوم', body_text='جلسات علمية ومحاضرات إثرائية.', category='conference', order_index=3),
        ]
        for it in items:
            db.session.add(LandingActivity(**it, is_active=True))


def seed_exam_cards():
    if LandingExamCard.query.count() == 0:
        items = [
            dict(title='امتحانات منتصف الفصل - أساسي', description='جدول امتحانات منتصف الفصل للمرحلة الأساسية.', stage='basic', card_type='exam', order_index=1),
            dict(title='اختبارات أسبوعية - متوسط', description='اختبارات قصيرة أسبوعية للمرحلة المتوسطة.', stage='middle', card_type='test', order_index=2),
            dict(title='امتحانات نهائية - ثانوي', description='الجدول النهائي للمرحلة الثانوية.', stage='high', card_type='exam', order_index=3),
        ]
        for it in items:
            db.session.add(LandingExamCard(**it, is_active=True))


def seed_staff_and_gallery():
    # اختياري: عناصر بسيطة للعرض
    if LandingStaff.query.count() == 0:
        db.session.add(LandingStaff(name='أ. محمد علي', role_title='مدير المدرسة', bio='خبرة 15 سنة في الإدارة التعليمية', order_index=1, is_active=True))
        db.session.add(LandingStaff(name='أ. سارة حسين', role_title='وكيلة الأنشطة', bio='مهتمة بالأنشطة والإبداع', order_index=2, is_active=True))
    if LandingGallery.query.count() == 0:
        db.session.add(LandingGallery(title='جولة في المدرسة', youtube_url='https://www.youtube.com/watch?v=dQw4w9WgXcQ', order_index=1, is_active=True))


def main():
    app = create_app()
    with app.app_context():
        lp = upsert_landing_page()
        seed_services()
        seed_levels()
        seed_activities()
        seed_exam_cards()
        seed_staff_and_gallery()
        db.session.add(lp)
        db.session.commit()
        print('Seeded landing demo data successfully.')


if __name__ == '__main__':
    main()
