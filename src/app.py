import os
import sys
from functools import wraps
from flask import Flask, request, redirect, url_for, session, abort, jsonify

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SRC_DIR, ".."))
for path in (PROJECT_ROOT, SRC_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from src.database.db import DatabaseConnection
from src.database.seed import init_db
from src.controllers.auth_blueprint import auth_bp
from src.controllers.catalog_blueprint import catalog_bp
from src.controllers.schedule_controller import schedule_bp
from src.controllers.gpa_controller import gpa_bp
from src.controllers.advisor_controller import advisor_bp
from src.controllers.admin_controller import admin_bp
from src.controllers.analytics_controller import analytics_bp
from src.controllers.workflow_blueprint import workflow_bp
from src.controllers.audit_blueprint import audit_bp, register_audit_hooks
from src.controllers.notifications_blueprint import (
    notifications_bp,
    register_notification_hooks,
)


def login_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("auth.login"))
        return view_func(*args, **kwargs)
    return wrapper


def roles_required(*allowed_roles):
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapper(*args, **kwargs):
            if session.get("role") not in allowed_roles:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Forbidden"}), 403
                abort(403)
            return view_func(*args, **kwargs)
        return wrapper
    return decorator


def create_app():
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.secret_key = os.environ.get("SECRET_KEY", "csai203-academic-planner-secret-key")

    # Domain-based Flask Blueprints (Bonus 1A)
    for bp in (
        auth_bp,
        catalog_bp,
        admin_bp,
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

    # Request hooks for Admin Audit Log (FR-26) & In-App Notifications (FR-29)
    register_audit_hooks(app)
    register_notification_hooks(app)

    return app


app = create_app()

if __name__ == "__main__":
    db_path = DatabaseConnection().db_path
    if not os.path.exists(db_path):
        init_db()
    app.run(debug=True, port=5000)