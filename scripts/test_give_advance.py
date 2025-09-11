import sys
sys.path.append('.')
from app import create_app
from app.models import User, Teacher
from app.models.teacher_advance import TeacherAdvance

app = create_app()

with app.app_context():
    admin = User.query.filter_by(role='admin').first()
    teacher = Teacher.query.first()
    if not admin or not teacher:
        print('MISSING admin or teacher')
        raise SystemExit(1)

    before = TeacherAdvance.query.filter_by(teacher_id=teacher.id).count()
    print('Before count:', before)

    with app.test_client() as client:
        # simulate admin login session
        with client.session_transaction() as sess:
            sess['user_id'] = admin.id
            sess['_fresh'] = True
        resp = client.post(f'/teachers/give_advance/{teacher.id}', json={
            'amount': 2.0,
            'notes': 'Test add from script'
        })
        print('Status:', resp.status_code)
        try:
            print('JSON:', resp.get_json())
        except Exception as e:
            print('No JSON', e)

    after = TeacherAdvance.query.filter_by(teacher_id=teacher.id).count()
    print('After count:', after)
    print('Delta:', after - before)
