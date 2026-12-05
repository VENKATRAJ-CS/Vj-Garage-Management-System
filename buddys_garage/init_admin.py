import getpass
from app import create_app
from app.extensions import db
from app.models import User

app=create_app()
with app.app_context():
    if User.query.first():
        print("A user already exists. Use the application to manage accounts.")
    else:
        username=input("Admin username: ").strip()
        password=getpass.getpass("Admin password (minimum 10 characters): ")
        if len(username)<3 or len(password)<10:
            raise SystemExit("Username must be at least 3 characters and password at least 10.")
        user=User(username=username,role="Admin")
        user.set_password(password)
        db.session.add(user); db.session.commit()
        print("Administrator created. Start the app with: python run.py")
