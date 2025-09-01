from app import create_app, db
from flask_migrate import upgrade, migrate, init, stamp, revision

app = create_app()

with app.app_context():
    revision(message="add classroom model and update student model for classroom relation and fees_paid as float", autogenerate=True)
