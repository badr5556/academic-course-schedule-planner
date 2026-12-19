import os
import sys
from functools import wraps
from flask import Flask, request, redirect, url_for, session, abort, jsonify

# Add src/ and the project root to Python path so imports always work
SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SRC_DIR, ".."))
for path in (PROJECT_ROOT, SRC_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from config import get_config
from src.database.db import DatabaseConnection
from src.database.seed import init_db
from src.controllers.auth_blueprint import auth_bp
from src.controllers.catalog_blueprint import catalog_bp
from src.controllers.schedule_controller import schedule_bp
from src.controllers.gpa_controller import gpa_bp
from src.controllers.advisor_controller import advisor_bp
from src.controllers.admin_controller import admin_bp
# FR-25: Admin user management (Students & Academic Advisors)
from src.controllers.user_mgmt_blueprint import user_mgmt_bp
from src.controllers.analytics_controller import analytics_bp
from src.controllers.workflow_blueprint import workflow_bp
from src.controllers.audit_blueprint import audit_bp, register_audit_hooks
from src.controllers.notifications_blueprint import (
    notifications_bp,
    register_notification_hooks,
)


def login_required(view_func):
    # Protect routes so only logged-in users can access them
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            # Return JSON 401 for API endpoints, redirect to login for web pages
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("auth.login"))
        return view_func(*args, **kwargs)
    return wrapper


def roles_required(*allowed_roles):
    # Protect routes so only users with specific roles can access them
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapper(*args, **kwargs):
            if session.get("role") not in allowed_roles:
                # Return JSON 403 for API endpoints, HTTP 403 page for web pages
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Forbidden"}), 403
                abort(403)
            return view_func(*args, **kwargs)
        return wrapper
    return decorator


def create_app(config_name=None, test_config=None):
    # Application Factory: builds and configures a fresh Flask app instance
    app = Flask(__name__, template_folder="templates", static_folder="static")

    # Load settings based on argument or FLASK_ENV (defaults to "development")
    env_name = (config_name or os.environ.get("FLASK_ENV", "development")).lower()
    app.config.from_object(get_config(env_name))

    # Allow DB_PATH environment variable to override DB path outside testing
    if env_name != "testing" and os.environ.get("DB_PATH"):
        app.config["DB_PATH"] = os.environ["DB_PATH"]

    # Apply any custom overrides passed in (useful for tests)
    if test_config:
        app.config.update(test_config)

    # Refuse to run in production without a real SECRET_KEY
    if env_name == "production":
        secret_key = (
            test_config["SECRET_KEY"]
            if test_config and "SECRET_KEY" in test_config
            else os.environ.get("SECRET_KEY")
        )
        if not secret_key:
            raise ValueError("SECRET_KEY environment variable must be set in production.")
        app.config["SECRET_KEY"] = secret_key

    app.secret_key = app.config["SECRET_KEY"]

    # Point the database Singleton to the selected environment's database
    if (
        config_name is not None
        or test_config is not None
        or os.environ.get("FLASK_ENV")
        or os.environ.get("DB_PATH")
    ):
        DatabaseConnection.configure(app.config["DB_PATH"])

    # Register all 11 domain-based Flask Blueprints (Bonus 1A + FR-25)
    for bp in (
        auth_bp,
        catalog_bp,
        admin_bp,
        user_mgmt_bp,
        schedule_bp,
        gpa_bp,
        advisor_bp,
        analytics_bp,
        workflow_bp,
        audit_bp,
        notifications_bp,
    ):
        app.register_blueprint(bp)

    # Legacy endpoint aliases so existing controllers/tests using url_for('login'),
    # url_for('catalog'), and url_for('admin_home') continue working seamlessly.
    app.add_url_rule(
        "/login",
        endpoint="login",
        view_func=app.view_functions["auth.login"],
        methods=["GET", "POST"],
    )
    app.add_url_rule(
        "/logout",
        endpoint="logout",
        view_func=app.view_functions["auth.logout"],
    )
    app.add_url_rule(
        "/catalog",
        endpoint="catalog",
        view_func=app.view_functions["catalog.catalog"],
    )
    app.add_url_rule(
        "/admin",
        endpoint="admin_home",
        view_func=app.view_functions["admin.admin_home"],
    )

    # Attach request hooks for Admin Audit Log (FR-26) and Notifications (FR-29)
    register_audit_hooks(app)
    register_notification_hooks(app)

    return app


# Default app instance used by Flask CLI and legacy imports
app = create_app()

if __name__ == "__main__":
    # Create and seed the database only if the file does not exist yet
    db_path = DatabaseConnection().db_path
    if not os.path.exists(db_path):
        init_db()
    # Start the local development server using the config's DEBUG setting
    app.run(debug=app.config.get("DEBUG", False), port=5000)