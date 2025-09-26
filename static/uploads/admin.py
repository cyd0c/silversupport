from models import db, User
from app import app  
from werkzeug.security import generate_password_hash


with app.app_context():

    admin = User(
        username="adminv1", password=generate_password_hash("admin1234"), role="Admin"
    )


    db.session.add(admin)
    db.session.commit()

    print("Admin user created successfully!")
