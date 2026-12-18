import os
import sys
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, abort, jsonify

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SRC_DIR, ".."))
for path in (PROJECT_ROOT, SRC_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from src.database.db import DatabaseConnection
from src.database.seed import init_db
from src.controllers.track1_controller import AuthController, CatalogController
from src.controllers.schedule_controller import schedule_bp
from src.controllers.gpa_controller import gpa_bp
from src.controllers.advisor_controller import advisor_bp


def login_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("login"))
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


def _load_admin_sections():
    """Best-effort fetch of course sections for the Admin Portal."""
    try:
        db = DatabaseConnection()
        conn = db.get_connection()
        try:
            rows = conn.execute("SELECT * FROM sections").fetchall()
            return [dict(row) if hasattr(row, "keys") else row for row in rows]
        finally:
            conn.close()
    except Exception:
        return []


def create_app():
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.secret_key = os.environ.get("SECRET_KEY", "csai203-academic-planner-secret-key")

    app.register_blueprint(schedule_bp)
    app.register_blueprint(gpa_bp)
    app.register_blueprint(advisor_bp)

    @app.route("/")
    def index():
        if session.get("user_id"):
            return AuthController.redirect_by_role()
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        error = None
        email = ""
        if request.method == "POST":
            email = request.form.get("email", "")
            password = request.form.get("password", "")
            two_fa_code = request.form.get("two_fa_code", "")
            ok, message = AuthController.authenticate(email, password, two_fa_code)
            if ok:
                return AuthController.redirect_by_role()
            error = message

        return render_template("login.html", error=error, email=email)

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.route("/catalog")
    def catalog():
        filters = {
            "course_code": request.args.get("course_code", ""),
            "course_name": request.args.get("course_name", ""),
            "department": request.args.get("department", ""),
            "instructor": request.args.get("instructor", ""),
            "no_thursday": request.args.get("no_thursday") == "1",
        }
        courses = CatalogController.search_courses(filters)
        return render_template(
            "catalog.html",
            courses=courses,
            filters=filters,
            user_name=session.get("name"),
            role=session.get("role"),
        )

    @app.route("/admin")
    @roles_required("SystemAdmin")
    def admin_home():
        courses = CatalogController.search_courses({})
        sections = _load_admin_sections()
        return render_template(
            "admin.html",
            courses=courses,
            sections=sections,
            user_name=session.get("name"),
            role=session.get("role"),
        )

    return app


app = create_app()

if __name__ == "__main__":
    db_path = DatabaseConnection().db_path
    if not os.path.exists(db_path):
        init_db()
    app.run(debug=True, port=5000)