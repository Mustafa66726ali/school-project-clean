from app import create_app
from app import db
import sqlalchemy as sa

app = create_app()

with app.app_context():
    # Add missing columns to students table
    try:
        # Check if columns exist first
        inspector = sa.inspect(db.engine)
        columns = [col['name'] for col in inspector.get_columns('students')]
        
        with db.engine.connect() as conn:
            if 'photo' not in columns:
                conn.execute(sa.text('ALTER TABLE students ADD COLUMN photo VARCHAR(255)'))
                print('Added photo column')
            
            if 'photo_blob' not in columns:
                conn.execute(sa.text('ALTER TABLE students ADD COLUMN photo_blob BYTEA'))
                print('Added photo_blob column')
                
            if 'photo_mime' not in columns:
                conn.execute(sa.text('ALTER TABLE students ADD COLUMN photo_mime VARCHAR(50)'))
                print('Added photo_mime column')
                
            if 'registration_method' not in columns:
                conn.execute(sa.text("ALTER TABLE students ADD COLUMN registration_method VARCHAR(20) DEFAULT 'in_person'"))
                print('Added registration_method column')
                
            # Update existing rows
            conn.execute(sa.text("UPDATE students SET registration_method = 'in_person' WHERE registration_method IS NULL"))
            print('Updated existing rows with default registration_method')
            
            conn.commit()
        
        print('All columns added successfully!')
        
    except Exception as e:
        print(f'Error: {e}')
