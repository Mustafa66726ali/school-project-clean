from app import create_app, db

app = create_app()

with app.app_context():
    with open('tables_list.txt', 'w', encoding='utf-8') as f:
        f.write('قائمة الجداول في قاعدة البيانات:\n')
        for table in db.metadata.sorted_tables:
            f.write(f'- {table.name}\n')
