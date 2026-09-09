import os

from flask import Flask

from app.config import Config
from app.extensions import db, login_manager, csrf


def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    os.makedirs(os.path.join(app.instance_path), exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    from app.blueprints.auth import auth_bp
    from app.blueprints.dashboard import dashboard_bp
    from app.blueprints.tickets import tickets_bp
    from app.blueprints.admin import admin_bp
    from app.blueprints.notifications import notifications_bp
    from app.blueprints.profile import profile_bp
    from app.blueprints.api import api_bp
    from app.blueprints.locale import locale_bp
    from app.blueprints.reminders import reminders_bp
    from app.blueprints.monitoring import monitoring_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(tickets_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(locale_bp)
    app.register_blueprint(reminders_bp)
    app.register_blueprint(monitoring_bp)

    with app.app_context():
        # Additive only: create_all() only creates tables that don't exist yet
        # (e.g. "reminders", "user_categories") and never touches or alters
        # existing ones, so this is safe to run against an already-seeded
        # database.
        db.create_all()

        # create_all() can't add a column to a table that already exists, so
        # an already-seeded "users" table from before the "position" column
        # existed needs it added explicitly. A brand-new table already gets
        # it from create_all() above, so this is a no-op there.
        from sqlalchemy import inspect, text

        inspector = inspect(db.engine)
        if "users" in inspector.get_table_names():
            existing_columns = {col["name"] for col in inspector.get_columns("users")}
            if "position" not in existing_columns:
                db.session.execute(text("ALTER TABLE users ADD COLUMN position VARCHAR(150)"))
                db.session.commit()

    from app.template_helpers import register_template_helpers

    register_template_helpers(app)

    from app.errors import register_error_handlers

    register_error_handlers(app)

    return app
