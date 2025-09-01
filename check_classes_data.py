from app.models import Classroom
from app import create_app

app = create_app()
with app.app_context():
    classes = Classroom.query.all()
    print(f'Total classes: {len(classes)}')
    
    primary_classes = [c for c in classes if c.type == 'ابتدائي']
    middle_classes = [c for c in classes if c.type == 'متوسط']
    
    print(f'Primary classes: {len(primary_classes)}')
    print(f'Middle classes: {len(middle_classes)}')
    
    print('\nAll classes:')
    for c in classes:
        print(f'{c.id}: {c.name} - Type: "{c.type}" - Grade: {c.grade}')
