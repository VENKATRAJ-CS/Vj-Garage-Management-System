
import os
from flask import Flask
from flask_login import current_user
from config import Config
from .extensions import db, login_manager, csrf, migrate
from .models import User, GarageSettings


def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)

    # Create the instance folder automatically
    os.makedirs(app.instance_path, exist_ok=True)

    # Load application configuration
    app.config.from_object(config_class)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "warning"
    csrf.init_app(app)
    migrate.init_app(app, db)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    # Register application routes
    from .routes import register_routes
    register_routes(app)

    @app.context_processor
    def inject_settings():
        settings = GarageSettings.query.first()
        return {"garage_settings": settings}

    # Create database tables and default garage settings
    with app.app_context():
        db.create_all()

        if not GarageSettings.query.first():
            db.session.add(GarageSettings())
            db.session.commit()

    return app
